"""Module I: Multi-Turn Conversational Intelligent Agent Orchestrator (Modules I–V + Local RAG + Self-Learning)."""

from __future__ import annotations

import copy
import json
import random
import re
import threading
from pathlib import Path
from typing import Any

from ai.intent_nn import IntentClassifier
from ai.rag_engine import LocalRAGEngine
from ai.rule_engine import RuleEngine
from ai.search_engine import CampusNavigator
from ai.uncertainty import best_fuzzy_intent, decide_with_uncertainty
from data import db

AUTO_RETRAIN_THRESHOLD = 5

FOLLOW_UP_MAP: dict[str, list[str]] = {
    "sem1_2_first_year": ["What about Sem 3 and Sem 4 subjects?", "How is SGPA and CGPA calculated?", "How to connect to campus WiFi?"],
    "sem3_4_second_year": ["What are the Sem 5 and Sem 6 subjects?", "How to get NOC for summer internship?", "What happens if I have a backlog?"],
    "sem5_6_third_year": ["What are the Sem 7 and Sem 8 final year project rules?", "How to get NOC for summer internship?", "Check my exam eligibility at 72%"],
    "sem7_8_final_year": ["How is CGPA and SGPA calculated?", "Tell me about campus placements", "What are the exam rules and minimum attendance?"],
    "campus_directions": ["And from there to the canteen?", "From there to the central library", "From there to CSE HOD office"],
    "attendance_eligibility_check": ["What if I have a medical certificate?", "What if my semester fees are due?", "Show latest exam notices"],
    "grading_cgpa_sgpa": ["What happens if I have a backlog?", "What are the exam rules and minimum attendance?", "What scholarships are available?"],
    "notice_board": ["What are the exam rules and minimum attendance?", "How to reach the Examination Cell?", "Tell me about fee structure and payment"],
    "leave_medical_application": [
        "My attendance is 68% with medical certificate",
        "Where is the Medical Room / Admin Block?",
        "How to contact my department HOD or mentor?",
    ],
    "study_exam_stress_support": [
        "Show my semester syllabus",
        "How is SGPA and CGPA calculated?",
        "What happens if I have a backlog?",
    ],
    "canteen_medical_sports": [
        "How to reach the cafeteria from main gate?",
        "How to apply for medical leave?",
        "Show latest college notices",
    ],
    "conversational_smalltalk": [
        "Show Sem 5 subjects",
        "How to reach AI Lab from Main Gate?",
        "Check eligibility for 72% attendance",
    ],
    "local_document_rag": ["Summarize the key points from the document", "What rules or dates are mentioned?", "Show latest college notices"],
}

DEFAULT_FOLLOW_UPS = [
    "Show Sem 5 subjects",
    "How to reach AI Lab from Main Gate?",
    "Check eligibility for 72% attendance",
]


class CampusAgent:
    """
    Stateful Multi-Turn Agent for College Queries.
    Perceives input + session memory -> routes across Rules (M3), A* Search (M2),
    Neural Net (M4), Fuzzy Uncertainty (M5), and Local Document RAG -> logs & self-learns.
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

        self._kb_lock = threading.RLock()
        self._retrain_lock = threading.Lock()
        self.is_retraining = False

        self.navigator = CampusNavigator(self.graph_path)
        self.rule_engine = RuleEngine(self.rules_path)
        self.classifier = IntentClassifier(self.artifacts_dir)
        self.rag = LocalRAGEngine()

        db.init_db()
        metrics = self.reload_knowledge_base(retrain=False)
        self._ensure_initial_version_logged(metrics)

    def _ensure_initial_version_logged(self, metrics: dict[str, Any]) -> None:
        versions = db.list_model_versions(limit=1)
        if not versions and metrics:
            db.log_model_version(
                version_label="v1.0",
                num_intents=int(metrics.get("num_intents", len(self.intents))),
                num_samples=int(metrics.get("num_samples", 0)),
                train_accuracy=float(metrics.get("train_accuracy", 100.0)),
                val_accuracy=float(metrics.get("val_accuracy", metrics.get("train_accuracy", 100.0))),
                previous_val_accuracy=0.0,
                new_samples_added=0,
                status="active",
                notes="Initial baseline TensorFlow MLP model.",
            )

    def reload_knowledge_base(self, retrain: bool = False) -> dict[str, Any]:
        """Reload intents JSON and load or retrain the TensorFlow MLP."""
        with self._kb_lock:
            with open(self.intents_path, "r", encoding="utf-8") as f:
                kb = json.load(f)
            self.college_name = kb.get("college_name", "CampusAssist AI")
            self.intents = kb.get("intents", [])
            self.intent_map = {item["tag"]: item for item in self.intents}

        if retrain:
            return self.classifier.train(self.intents)
        return self.classifier.load_or_train(self.intents)

    def save_intents(self, intents: list[dict[str, Any]]) -> None:
        """Persist updated intents JSON safely."""
        with self._kb_lock:
            with open(self.intents_path, "r", encoding="utf-8") as f:
                kb = json.load(f)
            kb["intents"] = intents
            with open(self.intents_path, "w", encoding="utf-8") as f:
                json.dump(kb, f, indent=2, ensure_ascii=False)
            self.intents = intents
            self.intent_map = {item["tag"]: item for item in intents}

    def _learning_snapshot(self) -> dict[str, Any]:
        summary = db.get_learning_summary(threshold=AUTO_RETRAIN_THRESHOLD)
        return {
            "active_version": summary["active_version"],
            "pending_count": summary["pending_count"],
            "threshold": AUTO_RETRAIN_THRESHOLD,
            "is_retraining": self.is_retraining,
            "total_promoted_samples": summary["total_promoted_samples"],
        }

    def record_feedback_and_maybe_retrain(
        self,
        session_id: str,
        query: str,
        predicted_intent: str | None,
        feedback_type: str,
        corrected_intent: str | None = None,
    ) -> dict[str, Any]:
        """Log student feedback and schedule accuracy-guarded retraining every 5 verified samples."""
        db.record_feedback(session_id, query, predicted_intent, feedback_type, corrected_intent)

        added_signal = False
        target_intent = corrected_intent or predicted_intent
        if (
            feedback_type in ("up", "disambiguation", "correction")
            and target_intent
            and target_intent in self.intent_map
        ):
            source_map = {
                "up": "thumbs_up",
                "disambiguation": "disambiguation_click",
                "correction": "user_correction",
            }
            added_signal = db.record_learning_signal(query, target_intent, source_map[feedback_type])

        retrain_triggered = self.maybe_trigger_auto_retrain()
        return {
            "ok": True,
            "signal_recorded": added_signal,
            "retrain_triggered": retrain_triggered,
            "learning_status": self._learning_snapshot(),
        }

    def maybe_trigger_auto_retrain(self) -> bool:
        """Start background TensorFlow retraining if >= 5 verified samples are queued."""
        if db.count_pending_learning_samples() < AUTO_RETRAIN_THRESHOLD:
            return False
        if self.is_retraining:
            return False

        with self._retrain_lock:
            if self.is_retraining or db.count_pending_learning_samples() < AUTO_RETRAIN_THRESHOLD:
                return False
            self.is_retraining = True

        worker = threading.Thread(target=self._run_guarded_background_retrain, daemon=True)
        worker.start()
        return True

    def _run_guarded_background_retrain(self) -> None:
        """Evaluate candidate model on holdout split and promote only if accuracy guard passes."""
        try:
            pending = db.list_pending_learning_samples()
            if not pending:
                return
            sample_ids = [s["id"] for s in pending]

            with self._kb_lock:
                candidate_intents = copy.deepcopy(self.intents)
                candidate_map = {item["tag"]: item for item in candidate_intents}

            added_count = 0
            for s in pending:
                tag = s["confirmed_intent"]
                q = s["query"].strip()
                if tag in candidate_map:
                    existing_lower = {p.lower() for p in candidate_map[tag].get("patterns", [])}
                    if q.lower() not in existing_lower:
                        candidate_map[tag]["patterns"].append(q)
                        added_count += 1

            result = self.classifier.train_with_guard(candidate_intents, epochs=85, max_drop_pct=2.0)
            metrics = result.get("metrics") or self.classifier.last_metrics

            if result["promoted"]:
                self.save_intents(candidate_intents)
                version_label = db.get_next_version_label()
                batch_id = db.log_model_version(
                    version_label=version_label,
                    num_intents=int(metrics.get("num_intents", len(candidate_intents))),
                    num_samples=int(metrics.get("num_samples", 0)),
                    train_accuracy=float(result["train_accuracy"]),
                    val_accuracy=float(result["val_accuracy"]),
                    previous_val_accuracy=float(result["previous_val_accuracy"]),
                    new_samples_added=added_count,
                    status="promoted",
                    notes=result["reason"],
                )
                db.mark_learning_samples(sample_ids, "promoted", batch_id)
            else:
                active_ver = self._learning_snapshot()["active_version"]
                batch_id = db.log_model_version(
                    version_label=f"{active_ver}-rejected",
                    num_intents=int(metrics.get("num_intents", len(self.intents))),
                    num_samples=int(metrics.get("num_samples", 0)),
                    train_accuracy=float(result["train_accuracy"]),
                    val_accuracy=float(result["val_accuracy"]),
                    previous_val_accuracy=float(result["previous_val_accuracy"]),
                    new_samples_added=0,
                    status="rejected",
                    notes=result["reason"],
                )
                db.mark_learning_samples(sample_ids, "rejected", batch_id)
        except Exception as exc:
            db.log_model_version(
                version_label="error",
                num_intents=len(self.intents),
                num_samples=0,
                train_accuracy=float(self.classifier.last_metrics.get("train_accuracy", 0.0)),
                val_accuracy=float(self.classifier.last_metrics.get("val_accuracy", 0.0)),
                previous_val_accuracy=float(self.classifier.last_metrics.get("val_accuracy", 0.0)),
                new_samples_added=0,
                status="rejected",
                notes=f"Background retrain error: {exc}",
            )
        finally:
            with self._retrain_lock:
                self.is_retraining = False

    @staticmethod
    def _rewrite_with_context(query: str, session: dict[str, Any], semester_override: str | None) -> tuple[str, str | None, bool]:
        """Resolve multi-turn follow-up references using session memory."""
        q_lower = query.lower().strip()
        active_sem = semester_override or session.get("semester")
        used_context = False

        # Detect explicit semester mention in query to update session
        sem_match = re.search(r"\bsem(?:ester)?\s*(1|2|3|4|5|6|7|8|i{1,3}|iv|v|vi{1,3})\b", q_lower)
        if sem_match:
            active_sem = f"Sem {sem_match.group(1).upper()}"
        elif "first year" in q_lower or "1st year" in q_lower:
            active_sem = "Sem 1"
        elif "second year" in q_lower or "2nd year" in q_lower:
            active_sem = "Sem 3"
        elif "third year" in q_lower or "3rd year" in q_lower:
            active_sem = "Sem 5"
        elif "final year" in q_lower or "4th year" in q_lower:
            active_sem = "Sem 7"

        effective_query = query
        # Multi-turn short follow-ups like "what about sem 6?" or "my syllabus"
        if re.match(r"^(?:what about|how about|and)\s+(?:sem|semester|1st|2nd|3rd|4th|final)", q_lower):
            effective_query = f"{query} subjects syllabus"
            used_context = True
        elif active_sem and re.search(r"\b(?:my syllabus|my subjects|syllabus|subjects)\b", q_lower) and not sem_match:
            effective_query = f"{active_sem} {query}"
            used_context = True
        elif session.get("last_intent") and len(q_lower.split()) <= 5 and any(
            phrase in q_lower for phrase in ("tell me more", "more details", "explain more", "what about that")
        ):
            last_label = session["last_intent"].replace("_", " ")
            effective_query = f"{last_label} details"
            used_context = True

        return effective_query, active_sem, used_context

    @staticmethod
    def _parse_rule_followup(query: str, pending_rule: dict[str, Any] | None) -> dict[str, Any] | None:
        """Merge incremental rule facts like 'yes with medical' or 'fees due' into pending attendance state."""
        if not pending_rule:
            return None
        q = query.lower()
        rule_markers = (
            "medical", "no medical", "without medical", "doctor", "condonation",
            "fee due", "fees due", "unpaid", "not paid", "fees paid", "fee cleared", "cleared",
        )
        if not any(m in q for m in rule_markers):
            return None

        updated = dict(pending_rule)
        if any(k in q for k in ("no medical", "without medical", "dont have medical", "don't have medical")):
            updated["medical_certificate"] = False
        elif any(k in q for k in ("medical", "doctor", "condonation")):
            updated["medical_certificate"] = True

        if any(k in q for k in ("fee due", "fees due", "unpaid", "not paid", "pending fee")):
            updated["fee_cleared"] = False
        elif any(k in q for k in ("fees paid", "fee paid", "fee cleared", "fees cleared", "cleared")):
            updated["fee_cleared"] = True

        return updated

    def _build_follow_ups(self, intent_tag: str) -> list[str]:
        return FOLLOW_UP_MAP.get(intent_tag, DEFAULT_FOLLOW_UPS)[:3]

    @staticmethod
    def _compose_dynamic_reply(
        base_reply: str,
        chosen_tag: str,
        active_sem: str | None,
        context_used: bool,
    ) -> str:
        """Add natural, context-aware offline conversational polish without external APIs."""
        out = base_reply.strip()
        if active_sem and chosen_tag in (
            "exam_rules",
            "grading_cgpa_sgpa",
            "backlog_supplementary",
            "study_exam_stress_support",
        ):
            out += f"\n\n*Context Note ({active_sem}):* Ask **\"show {active_sem} syllabus\"** anytime if you want your semester subjects right here."
        elif context_used and active_sem and chosen_tag.startswith("sem"):
            out = f"*Continuing for **{active_sem}**:*\n\n{out}"
        return out

    @staticmethod
    def _compose_unknown_reply(query: str, suggestions_hint: list[tuple[str, float]]) -> str:
        """Generate a helpful, non-repetitive offline response when confidence is low."""
        words = [
            w for w in re.findall(r"[a-zA-Z]{3,}", query.lower())
            if w not in {"the", "and", "for", "with", "that", "this", "from", "not", "are", "you", "can", "how", "what"}
        ]
        topic_hint = ", ".join(f"**{w}**" for w in words[:4]) if words else "that question"
        near_topics = [
            t.replace("_", " ").title()
            for t, s in suggestions_hint[:2]
            if t not in ("greeting", "goodbye") and s > 0.12
        ]
        near_line = (
            f"\n• Closest topics I know: **{', '.join(near_topics)}** (or use **👎 Improve** below to teach me!)."
            if near_topics
            else "\n• Use **👎 Improve → Teach AI** below to map this to a college topic so I learn it automatically!"
        )
        return (
            f"I picked up {topic_hint}, which goes slightly beyond my verified Brainware training phrases right now.\n\n"
            f"• I've logged this question for **CSE Faculty** review.{near_line}\n"
            f"• Tip: If you have a syllabus, circular, or note PDF, click **📎 PDF** to upload it and I'll read and answer directly from it offline!"
        )

    def respond(
        self,
        raw_query: str,
        session_id: str = "default",
        semester: str | None = None,
    ) -> dict[str, Any]:
        """Execute the full Stateful Agent Perceive -> Reason -> Act cycle."""
        query = raw_query.strip()
        if not query:
            return {
                "reply": "Please type a college question—for example, about courses, exam rules, fees, uploaded PDFs, or campus directions.",
                "intent": "empty",
                "confidence": 1.0,
                "decision_tier": "confident",
                "module_used": "Agent Input Guard",
                "follow_ups": DEFAULT_FOLLOW_UPS,
                "learning_status": self._learning_snapshot(),
                "trace": {"step": "Empty input received"},
            }

        session = db.get_chat_session(session_id)
        effective_query, active_sem, context_used = self._rewrite_with_context(query, session, semester)

        # 1. Policy Rule Engine: Direct numeric attendance/eligibility OR multi-turn rule follow-up
        parsed_facts = self.rule_engine.parse_eligibility_from_text(query)
        is_rule_followup = False
        if parsed_facts is None:
            parsed_facts = self._parse_rule_followup(query, session.get("pending_rule"))
            is_rule_followup = parsed_facts is not None

        if parsed_facts is not None:
            elig = self.rule_engine.evaluate_exam_eligibility(**parsed_facts)
            needs_followup_hint = (
                not is_rule_followup
                and 65 <= parsed_facts["attendance"] < 75
                and not parsed_facts["medical_certificate"]
                and "medical" not in query.lower()
            )
            extra_hint = (
                "\n\n*Discussion Tip: If you have a medical certificate or unpaid fees, reply with **\"with medical certificate\"** or **\"fees due\"** to test how the rule changes.*"
                if needs_followup_hint
                else ""
            )
            reply = (
                f"**{elig['title']}**\n"
                f"{elig['explanation']}\n\n"
                f"**Recommended Next Step:** {elig['next_step']}{extra_hint}"
            )
            updated_ctx = db.update_chat_session(
                session_id,
                semester=active_sem,
                last_intent="attendance_eligibility_check",
                pending_rule=parsed_facts,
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
                "follow_ups": self._build_follow_ups("attendance_eligibility_check"),
                "context_state": updated_ctx,
                "learning_status": self._learning_snapshot(),
                "trace": {
                    "agent_routing": "Merged follow-up rule facts" if is_rule_followup else "Detected numeric attendance facts in query",
                    "rule_fired": elig["rule_id"],
                    "rule_trace": elig["trace"],
                },
            }

        # 2. Campus Pathfinder: Navigation query (with multi-turn "from there" location memory)
        q_lower = query.lower()
        nav_keywords = (
            "where", "reach", "direction", "directions", "route", "go to",
            "way to", "from", "map", "locate", "located", "from there", "from here", "next to",
        )
        default_start = session.get("last_location") if any(
            p in q_lower for p in ("from there", "from here", "and to", "next to", "then to")
        ) else None
        start_node, goal_node = self.navigator.extract_locations(query, default_start=default_start)
        if goal_node is not None and any(kw in q_lower for kw in nav_keywords):
            route = self.navigator.astar_path(start_node or default_start or "main_gate", goal_node)
            step_lines = "\n".join(f"{idx + 1}. {s}" for idx, s in enumerate(route["steps"]))
            reply = (
                f"**Shortest Route (A* Search): {route['path'][0]['name']} → {route['path'][-1]['name']}**\n"
                f"Distance: ~{route['total_distance_m']} m (~{route['estimated_walk_min']} min walk)\n\n"
                f"{step_lines}"
            )
            updated_ctx = db.update_chat_session(
                session_id,
                semester=active_sem,
                last_intent="campus_directions",
                last_location=goal_node,
                clear_pending_rule=True,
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
                "map_snapshot": self.navigator.get_map_snapshot(),
                "follow_ups": self._build_follow_ups("campus_directions"),
                "context_state": updated_ctx,
                "learning_status": self._learning_snapshot(),
                "trace": {
                    "agent_routing": "Routed navigation request to CampusNavigator"
                    + (f" (continued from {default_start})" if default_start else ""),
                    "search_algorithm": "A* Search (Euclidean heuristic)",
                    "nodes_explored": f"A* explored {route['nodes_explored']} nodes vs BFS {route['bfs_nodes_explored']} nodes",
                    "route_path": [n["id"] for n in route["path"]],
                },
            }

        # 3. Notice board shortcut
        if any(w in q_lower for w in ("notice", "notices", "announcement", "announcements", "circular")):
            notices = db.list_notices()[:4]
            if notices:
                lines = "\n\n".join(f"• **[{n['category']}] {n['title']}**\n  {n['content']}" for n in notices)
                reply = f"Here are the latest College Notices:\n\n{lines}"
            else:
                reply = "There are no active notices on the board right now."
            updated_ctx = db.update_chat_session(
                session_id,
                semester=active_sem,
                last_intent="notice_board",
                clear_pending_rule=True,
            )
            db.log_query(query, "notice_board", 0.95, "confident", "Knowledge Base (SQLite)")
            return {
                "reply": reply,
                "intent": "notice_board",
                "confidence": 0.95,
                "decision_tier": "confident",
                "module_used": "Knowledge Base (SQLite)",
                "follow_ups": self._build_follow_ups("notice_board"),
                "context_state": updated_ctx,
                "learning_status": self._learning_snapshot(),
                "trace": {"knowledge_base": "Retrieved latest notices directly from SQLite Knowledge Base"},
            }

        # 4. Local Document RAG check + TensorFlow MLP + Fuzzy Logic
        rag_matches = self.rag.search(effective_query, session_id=session_id, top_k=3)
        explicit_doc_query = any(
            w in q_lower for w in ("uploaded", "document", "pdf", "file", "attached", "page ", "summarize")
        )

        with self._kb_lock:
            intents_snapshot = list(self.intents)
            intent_map_snapshot = dict(self.intent_map)

        nn_ranked = self.classifier.predict(effective_query)
        fuzzy_best = best_fuzzy_intent(effective_query, intents_snapshot)
        top_patterns = intent_map_snapshot.get(nn_ranked[0][0], {}).get("patterns", []) if nn_ranked else []
        decision = decide_with_uncertainty(
            nn_ranked,
            fuzzy_best,
            raw_query=effective_query,
            intent_patterns=top_patterns,
        )

        chosen_tag = decision["chosen_intent"]
        tier = decision["decision_tier"]
        conf = decision["confidence"]
        top_nn_bars = [
            {"intent": tag, "label": tag.replace("_", " ").title(), "prob": round(prob * 100, 1)}
            for tag, prob in nn_ranked[:3]
        ]

        # Prefer Local Document RAG if user explicitly asks about uploaded docs OR MLP is uncertain
        if rag_matches and (
            (explicit_doc_query and rag_matches[0]["score"] >= 0.20)
            or (tier != "confident" and rag_matches[0]["score"] >= 0.26)
        ):
            rag_score = float(rag_matches[0]["score"])
            rag_reply = self.rag.format_grounded_answer(effective_query, rag_matches)
            updated_ctx = db.update_chat_session(
                session_id,
                semester=active_sem,
                last_intent="local_document_rag",
                clear_pending_rule=True,
            )
            db.log_query(query, "local_document_rag", rag_score, "confident", "Local Document RAG")
            return {
                "reply": rag_reply,
                "intent": "local_document_rag",
                "confidence": round(min(0.95, max(0.62, rag_score)), 4),
                "decision_tier": "confident",
                "module_used": "Local Document RAG (BM25 + TF-IDF)",
                "citations": rag_matches,
                "top_nn": top_nn_bars,
                "follow_ups": self._build_follow_ups("local_document_rag"),
                "context_state": updated_ctx,
                "learning_status": self._learning_snapshot(),
                "trace": {
                    "document_retrieval": f"Matched {len(rag_matches)} chunk(s) from {rag_matches[0]['filename']} (p.{rag_matches[0]['page_num']})",
                    "rag_score": f"{round(rag_score * 100, 1)}% hybrid BM25 + cosine match",
                    "neural_network": f"{decision['nn_top_intent']} ({round(decision['nn_confidence'] * 100, 1)}%)",
                },
            }

        if tier == "confident" and chosen_tag in intent_map_snapshot:
            intent_obj = intent_map_snapshot[chosen_tag]
            raw_choice = random.choice(intent_obj["responses"])
            reply = self._compose_dynamic_reply(raw_choice, chosen_tag, active_sem, context_used)
            module_used = "TensorFlow MLP + Fuzzy Match"
            strong_citations = [m for m in rag_matches if m["score"] >= 0.34]
            updated_ctx = db.update_chat_session(
                session_id,
                semester=active_sem,
                last_intent=chosen_tag,
                clear_pending_rule=True,
            )
            db.log_query(query, chosen_tag, conf, tier, module_used)
            return {
                "reply": reply,
                "intent": chosen_tag,
                "confidence": conf,
                "decision_tier": tier,
                "module_used": module_used,
                "quick_action": intent_obj.get("quick_action"),
                "citations": strong_citations,
                "top_nn": top_nn_bars,
                "follow_ups": self._build_follow_ups(chosen_tag),
                "context_state": updated_ctx,
                "learning_status": self._learning_snapshot(),
                "trace": {
                    "context_memory": f"Rewrote query with {active_sem}" if context_used else "Direct intent classification",
                    "neural_network": f"{decision['nn_top_intent']} ({round(decision['nn_confidence'] * 100, 1)}%)",
                    "fuzzy_match": f"{decision['fuzzy_intent']} ({round(decision['fuzzy_score'] * 100, 1)}% match on '{decision['fuzzy_matched_pattern']}')",
                    "confidence_decision": f"CONFIDENT ({round(conf * 100, 1)}% combined belief)",
                },
            }

        if tier == "ambiguous":
            suggestions = []
            for tag, score in decision["top_candidates"]:
                if tag in intent_map_snapshot:
                    sample_q = intent_map_snapshot[tag]["patterns"][0]
                    suggestions.append(
                        {
                            "tag": tag,
                            "label": tag.replace("_", " ").title(),
                            "sample_query": sample_q,
                            "score": round(score * 100, 1),
                        }
                    )
            module_used = "Query Disambiguation"
            updated_ctx = db.update_chat_session(session_id, semester=active_sem)
            db.log_query(query, chosen_tag, conf, tier, module_used)
            return {
                "reply": "I'm not 100% sure which topic you mean. Click the closest match below—your click also teaches my AI:",
                "intent": chosen_tag,
                "original_query": query,
                "confidence": conf,
                "decision_tier": tier,
                "module_used": module_used,
                "suggestions": suggestions,
                "top_nn": top_nn_bars,
                "follow_ups": [s["sample_query"] for s in suggestions[:2]] or DEFAULT_FOLLOW_UPS,
                "context_state": updated_ctx,
                "learning_status": self._learning_snapshot(),
                "trace": {
                    "neural_network": f"{decision['nn_top_intent']} ({round(decision['nn_confidence'] * 100, 1)}%)",
                    "fuzzy_match": f"{decision['fuzzy_intent']} ({round(decision['fuzzy_score'] * 100, 1)}%)",
                    "confidence_decision": f"AMBIGUOUS ({round(conf * 100, 1)}%) -> Presenting clarifying options",
                },
            }

        # Unknown / low confidence -> log to Professor Inbox
        module_used = "Fallback & Faculty Inbox"
        updated_ctx = db.update_chat_session(session_id, semester=active_sem)
        db.log_query(query, chosen_tag, conf, "unknown", module_used)
        return {
            "reply": self._compose_unknown_reply(query, decision["top_candidates"]),
            "intent": "unknown",
            "original_query": query,
            "confidence": conf,
            "decision_tier": "unknown",
            "module_used": module_used,
            "top_nn": top_nn_bars,
            "follow_ups": DEFAULT_FOLLOW_UPS,
            "context_state": updated_ctx,
            "learning_status": self._learning_snapshot(),
            "trace": {
                "neural_network": f"{decision['nn_top_intent']} ({round(decision['nn_confidence'] * 100, 1)}%)",
                "fuzzy_match": f"{decision['fuzzy_intent']} ({round(decision['fuzzy_score'] * 100, 1)}%)",
                "confidence_decision": f"UNKNOWN ({round(conf * 100, 1)}%) -> Logged to Professor Unanswered Inbox",
            },
        }
