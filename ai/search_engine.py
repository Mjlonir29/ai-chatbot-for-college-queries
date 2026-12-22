"""Module II: Uninformed (BFS) & Informed (A*) Search for Campus Navigation."""

from __future__ import annotations

import heapq
import json
import math
import re
from collections import deque
from pathlib import Path
from typing import Any


class CampusNavigator:
    """Finds shortest campus routes using A* Search and BFS for comparison."""

    def __init__(self, graph_path: Path) -> None:
        with open(graph_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.nodes: dict[str, dict[str, Any]] = data["nodes"]
        self.raw_edges: list[dict[str, Any]] = data["edges"]
        self.adj: dict[str, list[dict[str, Any]]] = {nid: [] for nid in self.nodes}
        for edge in data["edges"]:
            u, v, d, note = edge["from"], edge["to"], edge["distance"], edge["instruction"]
            # Bidirectional campus walkways
            self.adj[u].append({"to": v, "distance": d, "instruction": note})
            self.adj[v].append({"to": u, "distance": d, "instruction": f"Walk back from {self.nodes[v]['name']} toward {self.nodes[u]['name']}."})

    def heuristic(self, node_a: str, node_b: str) -> float:
        """Admissible Euclidean distance heuristic h(n) between two campus buildings."""
        ax, ay = self.nodes[node_a]["x"], self.nodes[node_a]["y"]
        bx, by = self.nodes[node_b]["x"], self.nodes[node_b]["y"]
        return math.hypot(bx - ax, by - ay)

    def astar_path(self, start: str, goal: str) -> dict[str, Any]:
        """Run A* Search: f(n) = g(n) + h(n) to find the optimal campus route."""
        if start not in self.nodes or goal not in self.nodes:
            raise ValueError(f"Unknown campus node: {start} or {goal}")

        if start == goal:
            node = self.nodes[start]
            return {
                "algorithm": "A* Search",
                "start": start,
                "goal": goal,
                "path": [{"id": start, "name": node["name"], "floor": node["floor"], "x": node["x"], "y": node["y"]}],
                "steps": [f"You are already at {node['name']} ({node['floor']})."],
                "total_distance_m": 0,
                "estimated_walk_min": 0,
                "nodes_explored": 1,
                "bfs_nodes_explored": 1,
            }

        open_heap: list[tuple[float, float, str]] = [(self.heuristic(start, goal), 0.0, start)]
        came_from: dict[str, tuple[str, str]] = {}
        g_score: dict[str, float] = {start: 0.0}
        explored = 0
        closed: set[str] = set()

        while open_heap:
            _, current_g, current = heapq.heappop(open_heap)
            if current in closed:
                continue
            closed.add(current)
            explored += 1

            if current == goal:
                break

            for edge in self.adj[current]:
                nxt = edge["to"]
                tentative_g = current_g + edge["distance"]
                if tentative_g < g_score.get(nxt, float("inf")):
                    g_score[nxt] = tentative_g
                    came_from[nxt] = (current, edge["instruction"])
                    f_score = tentative_g + self.heuristic(nxt, goal)
                    heapq.heappush(open_heap, (f_score, tentative_g, nxt))

        # Reconstruct path
        path_ids: list[str] = []
        steps: list[str] = []
        curr = goal
        while curr in came_from:
            prev, instruction = came_from[curr]
            path_ids.append(curr)
            steps.append(f"{instruction} -> Arrive at {self.nodes[curr]['name']} ({self.nodes[curr]['floor']})")
            curr = prev
        path_ids.append(start)
        path_ids.reverse()
        steps.reverse()

        total_dist = int(round(g_score.get(goal, 0)))
        walk_min = max(1, round(total_dist / 75))  # ~75 m/min casual campus walk
        bfs_explored = self._bfs_explored_count(start, goal)

        return {
            "algorithm": "A* Search",
            "start": start,
            "goal": goal,
            "path": [
                {
                    "id": nid,
                    "name": self.nodes[nid]["name"],
                    "floor": self.nodes[nid]["floor"],
                    "x": self.nodes[nid]["x"],
                    "y": self.nodes[nid]["y"],
                }
                for nid in path_ids
            ],
            "steps": steps,
            "total_distance_m": total_dist,
            "estimated_walk_min": walk_min,
            "nodes_explored": explored,
            "bfs_nodes_explored": bfs_explored,
        }

    def _bfs_explored_count(self, start: str, goal: str) -> int:
        """Uninformed BFS exploration count for Module II algorithm comparison."""
        queue = deque([start])
        visited = {start}
        explored = 0
        while queue:
            curr = queue.popleft()
            explored += 1
            if curr == goal:
                break
            for edge in self.adj[curr]:
                nxt = edge["to"]
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        return explored

    def extract_locations(self, query: str, default_start: str | None = None) -> tuple[str | None, str | None]:
        """Detect (start, goal) campus nodes mentioned in a natural-language query."""
        q = query.lower()
        # Sort aliases longest-first so 'main gate' matches before 'gate'
        alias_pairs: list[tuple[str, str]] = []
        for nid, info in self.nodes.items():
            for alias in info["aliases"]:
                alias_pairs.append((alias.lower(), nid))
        alias_pairs.sort(key=lambda item: len(item[0]), reverse=True)

        found: list[tuple[int, str]] = []
        used_spans: list[tuple[int, int]] = []
        for alias, nid in alias_pairs:
            pattern = rf"\b{re.escape(alias)}\b"
            match = re.search(pattern, q)
            if not match:
                continue
            span = match.span()
            # Skip overlapping shorter matches
            if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in used_spans):
                continue
            if nid not in [x[1] for x in found]:
                found.append((span[0], nid))
                used_spans.append(span)

        found.sort(key=lambda x: x[0])

        if len(found) >= 2:
            # Check phrasing like "reach X from Y" -> start=Y, goal=X
            from_idx = q.find("from ")
            to_idx = q.find(" to ")
            if from_idx != -1 and to_idx != -1 and to_idx < from_idx:
                return found[1][1], found[0][1]
            if "reach " in q and " from " in q and q.find("reach ") < q.find(" from "):
                return found[1][1], found[0][1]
            return found[0][1], found[1][1]

        if len(found) == 1:
            return (default_start or "main_gate"), found[0][1]

        return None, None

    def get_map_snapshot(self) -> dict[str, Any]:
        return {
            "nodes": [
                {"id": nid, "name": info["name"], "floor": info["floor"], "x": info["x"], "y": info["y"]}
                for nid, info in self.nodes.items()
            ],
            "edges": [
                {"from": e["from"], "to": e["to"], "distance": e["distance"]}
                for e in self.raw_edges
            ],
        }

    def list_locations(self) -> list[dict[str, str]]:
        return [
            {"id": nid, "name": info["name"], "floor": info["floor"]}
            for nid, info in self.nodes.items()
        ]
