"""Module I: Intelligent Agent Orchestrator combining Modules I–V."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from ai.intent_nn import IntentClassifier
from ai.rule_engine import RuleEngine
from ai.search_engine import CampusNavigator
from ai.uncertainty import best_fuzzy_intent, decide_with_uncertainty
from data import db


class CampusAgent:
    """
    Goal-Based Intelligent Agent for College Queries.
    Perceives student input -> routes across Search (M2), Rules (M3),
    Neural Net (M4), and Fuzzy Uncertainty (M5) -> logs & responds.
    """

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.intents_path = base_dir / "data" / "intents.json"
        self.graph_path = base_dir / "data" / "campus_graph.json"
        self.rules_path = base_dir / "data" / "rules.json"
        self.artifacts_dir = base_dir / "data" / "model_artifacts"

        self.college_name = "Brainware University"
        self.intents: list[dict[str, Any]] = []
        self.intent_map: dict[str, dict[str, Any]] = {}

        self.navigator = CampusNavigator(self.graph_path)
        self.rule_engine = RuleEngine(self.rules_path)
        self.classifier = IntentClassifier(self.artifacts_dir)

        db.init_db()
        self.reload_knowledge_base(retrain=False)

    def reload_knowledge_base(self, retrain: bool = False) -> dict[str, Any]:
        """Reload intents JSON and load or retrain the TensorFlow MLP."""
        with open(self.intents_path, "r", encoding="utf-8") as f:
            kb = json.load(f)
        self.college_name = kb.get("college_name", "CampusAssist AI")
        self.intents = kb.get("intents", [])
        self.intent_map = {item["tag"]: item for item in self.intents}

        if retrain:
            return self.classifier.train(self.intents)
        return self.classifier.load_or_train(self.intents)

    def save_intents(self, intents: list[dict[str, Any]]) -> None:
        """Persist updated intents JSON from the Professor Admin Portal."""
        with open(self.intents_path, "r", encoding="utf-8") as f:
            kb = json.load(f)
        kb["intents"] = intents
        with open(self.intents_path, "w", encoding="utf-8") as f:
            json.dump(kb, f, indent=2, ensure_ascii=False)
        self.intents = intents
        self.intent_map = {item["tag"]: item for item in intents}

    def respond(self, raw_query: str) -> dict[str, Any]:
        """Execute the full Agent Perceive -> Reason -> Act cycle."""
        query = raw_query.strip()
        if not query:
            return {
                "reply": "Please type a college question—for example, about courses, exam rules, fees, or campus directions.",
                "intent": "empty",
                "confidence": 1.0,
                "decision_tier": "confident",
                "module_used": "Agent Input Guard",
                "trace": {"step": "Empty input received"},
            }

        # 1. Policy Rule Engine: Direct numeric attendance/eligibility query
        parsed_facts = self.rule_engine.parse_eligibility_from_text(query)
        if parsed_facts is not None:
            elig = self.rule_engine.evaluate_exam_eligibility(**parsed_facts)
            reply = (
                f"**{elig['title']}**\n"
                f"{elig['explanation']}\n\n"
                f"**Recommended Next Step:** {elig['next_step']}"
            )
            db.log_query(query, "attendance_eligibility_check", 0.98, "confident", "Policy Rule Engine")
            return {
                "reply": reply,
                "intent": "attendance_eligibility_check",
                "confidence": 0.98,
                "decision_tier": "confident",
                "module_used": "Policy Rule Engine",
                "quick_action": "eligibility_checker",
                "eligibility": elig,
                "trace": {
                    "agent_routing": "Detected numeric attendance facts in query",
                    "rule_fired": elig["rule_id"],
                    "rule_trace": elig["trace"],
                },
            }

        # 2. Campus Pathfinder: Navigation query mentioning campus locations
        nav_keywords = ("where", "reach", "direction", "directions", "route", "go to", "way to", "from", "map", "locate", "located")
        start_node, goal_node = self.navigator.extract_locations(query)
        if goal_node is not None and any(kw in query.lower() for kw in nav_keywords):
            route = self.navigator.astar_path(start_node or "main_gate", goal_node)
            step_lines = "\n".join(f"{idx + 1}. {s}" for idx, s in enumerate(route["steps"]))
            reply = (
                f"**Shortest Route (A* Search): {route['path'][0]['name']} → {route['path'][-1]['name']}**\n"
                f"Distance: ~{route['total_distance_m']} m (~{route['estimated_walk_min']} min walk)\n\n"
                f"{step_lines}"
            )
            db.log_query(query, "campus_directions", 0.96, "confident", "A* Campus Pathfinder")
            return {
                "reply": reply,
                "intent": "campus_directions",
                "confidence": 0.96,
                "decision_tier": "confident",
                "module_used": "A* Campus Pathfinder",
                "quick_action": "campus_pathfinder",
                "route": route,
                "trace": {
                    "agent_routing": "Routed navigation request to CampusNavigator",
                    "search_algorithm": "A* Search (Euclidean heuristic)",
                    "nodes_explored": f"A* explored {route['nodes_explored']} nodes vs BFS {route['bfs_nodes_explored']} nodes",
                    "route_path": [n["id"] for n in route["path"]],
                },
            }

        # 3. Notice board shortcut
        if any(w in query.lower() for w in ("notice", "notices", "announcement", "announcements", "circular")):
            notices = db.list_notices()[:4]
            if notices:
                lines = "\n\n".join(f"• **[{n['category']}] {n['title']}**\n  {n['content']}" for n in notices)
                reply = f"Here are the latest College Notices:\n\n{lines}"
            else:
                reply = "There are no active notices on the board right now."
            db.log_query(query, "notice_board", 0.95, "confident", "Knowledge Base (SQLite)")
            return {
                "reply": reply,
                "intent": "notice_board",
                "confidence": 0.95,
                "decision_tier": "confident",
                "module_used": "Knowledge Base (SQLite)",
                "trace": {"knowledge_base": "Retrieved latest notices directly from SQLite Knowledge Base"},
            }

        # 4. TensorFlow MLP + Fuzzy Logic & Confidence Thresholding
        nn_ranked = self.classifier.predict(query)
        fuzzy_best = best_fuzzy_intent(query, self.intents)
        decision = decide_with_uncertainty(nn_ranked, fuzzy_best)

        chosen_tag = decision["chosen_intent"]
        tier = decision["decision_tier"]
        conf = decision["confidence"]

        if tier == "confident" and chosen_tag in self.intent_map:
            intent_obj = self.intent_map[chosen_tag]
            reply = random.choice(intent_obj["responses"])
            module_used = "TensorFlow MLP + Fuzzy Match"
            db.log_query(query, chosen_tag, conf, tier, module_used)
            return {
                "reply": reply,
                "intent": chosen_tag,
                "confidence": conf,
                "decision_tier": tier,
                "module_used": module_used,
                "quick_action": intent_obj.get("quick_action"),
                "trace": {
                    "neural_network": f"{decision['nn_top_intent']} ({round(decision['nn_confidence'] * 100, 1)}%)",
                    "fuzzy_match": f"{decision['fuzzy_intent']} ({round(decision['fuzzy_score'] * 100, 1)}% match on '{decision['fuzzy_matched_pattern']}')",
                    "confidence_decision": f"CONFIDENT ({round(conf * 100, 1)}% combined belief)",
                },
            }

        if tier == "ambiguous":
            suggestions = []
            for tag, score in decision["top_candidates"]:
                if tag in self.intent_map:
                    sample_q = self.intent_map[tag]["patterns"][0]
                    suggestions.append(
                        {
                            "tag": tag,
                            "label": tag.replace("_", " ").title(),
                            "sample_query": sample_q,
                            "score": round(score * 100, 1),
                        }
                    )
            module_used = "Query Disambiguation"
            db.log_query(query, chosen_tag, conf, tier, module_used)
            return {
                "reply": "I'm not 100% sure which topic you mean. Did you want information on one of these?",
                "intent": chosen_tag,
                "confidence": conf,
                "decision_tier": tier,
                "module_used": module_used,
                "suggestions": suggestions,
                "trace": {
                    "neural_network": f"{decision['nn_top_intent']} ({round(decision['nn_confidence'] * 100, 1)}%)",
                    "fuzzy_match": f"{decision['fuzzy_intent']} ({round(decision['fuzzy_score'] * 100, 1)}%)",
                    "confidence_decision": f"AMBIGUOUS ({round(conf * 100, 1)}%) -> Presenting top clarifying options",
                },
            }

        # Unknown / low confidence -> log to Professor Inbox
        module_used = "Fallback & Faculty Inbox"
        db.log_query(query, chosen_tag, conf, "unknown", module_used)
        return {
            "reply": (
                "I don't have a confident answer for that yet, so I've **saved your question for the CSE Faculty / Admin** "
                "to review and add to my Knowledge Base. Meanwhile, try asking about Sem V syllabus, exam rules, fees, "
                "admissions, hostel, placements, or campus directions!"
            ),
            "intent": "unknown",
            "confidence": conf,
            "decision_tier": "unknown",
            "module_used": module_used,
            "trace": {
                "neural_network": f"{decision['nn_top_intent']} ({round(decision['nn_confidence'] * 100, 1)}%)",
                "fuzzy_match": f"{decision['fuzzy_intent']} ({round(decision['fuzzy_score'] * 100, 1)}%)",
                "confidence_decision": f"UNKNOWN ({round(conf * 100, 1)}%) -> Logged to Professor Unanswered Inbox",
            },
        }
