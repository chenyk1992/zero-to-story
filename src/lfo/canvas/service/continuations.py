"""Continuation plan configuration, dispatch and hook events."""
from __future__ import annotations

import json
import time
from collections.abc import Mapping, Sequence
from typing import Any

from ..continuation import (
    CONTINUATION_EVENTS,
    build_continuation_summary,
    build_continuation_support,
    continuation_fingerprint,
    public_continuation,
)
from ..store import ContinuationRevisionError
from .base import _ServiceBase


class _Continuations(_ServiceBase):
    # Opt-in continuation hand-off


    def _continuation_summary(self, plan: Mapping[str, Any], *,
                              canvas: dict[str, Any] | None = None) -> dict[str, Any]:
        """Build a bounded, read-only summary for one persisted plan."""

        canvas = canvas if canvas is not None else self.store.get_canvas(str(plan["canvas_id"]))
        runs = self.store.list_runs(str(plan["canvas_id"]))
        summary = build_continuation_summary(
            plan,
            canvas,
            runs,
            lambda node_id: self._readiness(canvas, node_id, runs),
        )
        by_id = {run["id"]: run for run in runs}
        for action in summary["actions"]:
            if action.get("type") == "review" and action.get("run_id") in by_id:
                action["run"] = self._summary(by_id[action["run_id"]])
        return summary

    def _continuation_payload(self, plan: Mapping[str, Any]) -> dict[str, Any]:
        """Return the shared public plan plus its current read-only check."""

        public = public_continuation(plan)
        summary = self._continuation_summary(plan)
        fingerprint = continuation_fingerprint(summary)
        attempts = (
            int(plan.get("stop_count") or 0) if plan.get("stop_fingerprint") == fingerprint else 0
        )
        summary["stop_attempts"] = attempts
        summary["stalled"] = bool(
            attempts >= 3
            and plan.get("stop_warning")
            and plan.get("stop_fingerprint") == fingerprint
        )
        if summary["stalled"]:
            summary["warning"] = "接续摘要连续 3 次无进展，需要人工接手；计划未标记完成"
        public["summary"] = summary
        session_id = str(plan.get("session_id") or "")
        observed = self.store.get_session_hook_events(session_id) if session_id else []
        public["continuation_support"] = build_continuation_support(observed)
        return public

    def configure_continuation(
        self,
        canvas_id: str,
        session_id: str,
        node_ids: Sequence[str],
        authorization: str,
        canvas_version: int,
        revision: int | None = None,
    ) -> dict[str, Any]:
        """Opt in one host session to a bounded canvas production scope."""

        existing = self.store.get_continuation_for_scope(canvas_id, session_id)
        plan = self.store.configure_continuation(
            canvas_id,
            session_id,
            node_ids,
            authorization,
            canvas_version,
            revision=revision,
        )
        payload = self._continuation_payload(plan)
        payload["created"] = existing is None
        self._notify()
        return payload

    def read_continuations(
        self,
        session_id: str | None = None,
        canvas_id: str | None = None,
    ) -> dict[str, Any]:
        """Read plans and checks without changing stop counters or units."""

        result: dict[str, Any] = {
            "plans": [
                self._continuation_payload(plan)
                for plan in self.store.list_continuations(
                    session_id=session_id, canvas_id=canvas_id
                )
            ]
        }
        if isinstance(session_id, str) and session_id.strip():
            result["continuation_support"] = build_continuation_support(
                self.store.get_session_hook_events(session_id.strip())
            )
        return result

    def next_work(self, canvas_id: str, session_id: str, *, limit: int = 6, wait_seconds: float = 0) -> dict[str, Any]:
        """Return a bounded result-first packet for only this registered scope.

        Snapshot outside the condition: readiness takes the confirmation lock,
        while confirmation notifies this condition. The sequence prevents lost
        notifications without reversing that lock order.
        """
        if type(limit) is not int or not 1 <= limit <= 20 or not 0 <= wait_seconds <= 25:
            raise ValueError("limit 需要在 1–20 之间，等待时间需要在 0–25 秒之间")
        deadline = time.monotonic() + wait_seconds
        while True:
            with self._changes:
                observed = self._change_sequence
            canvas = self.store.get_canvas(canvas_id)
            plans = self.store.list_continuations(session_id=session_id, canvas_id=canvas_id, limit=1)
            packet: dict[str, Any] = {
                "canvas_id": canvas_id, "canvas_version": canvas["version"],
                "session_id": session_id, "status": "unregistered", "actions": [],
                "actions_total": 0, "remaining_actions": 0, "scope_count": 0,
                "blocked_items": [], "blocked_total": 0,
            }
            if plans:
                plan = plans[0]
                summary = self._continuation_summary(plan, canvas=canvas)
                counts: dict[str, int] = {}
                for record in summary["nodes"]:
                    state = record["state"]
                    counts[state] = counts.get(state, 0) + 1
                total = summary.get("actions_total", len(summary["actions"]))
                packet.update({
                    "continuation_id": plan["id"], "revision": plan["revision"],
                    "status": summary["status"], "reason": summary["reason"],
                    "scope_count": len(plan["node_ids"]), "counts": counts,
                    "actions": summary["actions"][:limit], "actions_total": total,
                    "remaining_actions": max(0, total - limit),
                    "blocked_items": summary["blocked_items"][:limit],
                    "blocked_total": summary.get("blocked_total", len(summary["blocked_items"])),
                })
            if packet["status"] != "waiting" or self._stop.is_set() or time.monotonic() >= deadline:
                return packet
            with self._changes:
                if observed != self._change_sequence:
                    continue
                self._changes.wait(max(0, deadline - time.monotonic()))

    def update_continuation_state(
        self, continuation_id: str, revision: int, state: str, reason: str | None = None
    ) -> dict[str, Any]:
        plan = self.store.update_continuation_state(continuation_id, revision, state, reason)
        self._notify()
        return self._continuation_payload(plan)

    def update_continuation_unit(
        self,
        continuation_id: str,
        revision: int,
        unit_id: str,
        state: str,
        *,
        agent_id: str | None = None,
        node_id: str | None = None,
        run_id: str | None = None,
        turn_id: str | None = None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        plan = self.store.update_continuation_unit(
            continuation_id,
            revision,
            unit_id,
            state,
            agent_id=agent_id,
            node_id=node_id,
            run_id=run_id,
            turn_id=turn_id,
            reason=reason,
        )
        self._notify()
        return self._continuation_payload(plan)

    def continuation_hook(
        self,
        session_id: str,
        event: str,
        agent_id: str | None = None,
        turn_id: str | None = None,
    ) -> dict[str, Any]:
        """Handle a host lifecycle signal without scheduling or generating.

        Stop reads a summary and records only its bounded repeat counter.
        SubagentStop and Interrupt mutate the durable hand-off ledger through
        explicit CAS updates; neither event starts a model call.
        """

        if not isinstance(event, str) or event not in CONTINUATION_EVENTS:
            raise ValueError(
                "continuation hook event must be Stop, SessionStart, SubagentStop or Interrupt"
            )
        self.store.record_session_hook_event(session_id, event)
        if event == "SessionStart":
            plans = self.store.list_continuations(session_id=session_id)
            # SessionStart only carries a small routing hint.  Detailed plan
            # data (including authorization and unit notes) stays behind the
            # explicit read endpoint and is never injected as hook context.
            context = {
                "kind": "canvas_continuation_state",
                "session_id": session_id,
                "plans": [{"id": plan["id"], "state": plan["state"]} for plan in plans[:16]],
                "message": ("按需读取当前会话的画布接续计划；没有计划时无需生产"),
            }
            return {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": json.dumps(
                        context, ensure_ascii=False, separators=(",", ":")
                    ),
                }
            }
        if event == "SubagentStop":
            self.store.mark_subagent_result_ready(session_id, agent_id, turn_id)
            self._notify()
            return {}
        if event == "Interrupt":
            changed = self.store.pause_continuations_for_session(
                session_id, "宿主中断，已暂停画布接续计划"
            )
            if not changed:
                return {}
            self._notify()
            return {"systemMessage": "已暂停当前会话的画布接续计划；恢复前不会领取或提交新单元"}
        return self._continuation_stop_hook(session_id)

    def _continuation_stop_hook(self, session_id: str) -> dict[str, Any]:
        plans = self.store.list_continuations(session_id=session_id)
        if not plans:
            return {}
        exhausted = False
        for plan in plans:
            current = plan
            for _attempt in range(3):
                summary = self._continuation_summary(current)
                if summary.get("allow_stop"):
                    break
                fingerprint = continuation_fingerprint(summary)
                try:
                    updated = self.store.record_continuation_stop(
                        current["id"], int(current["revision"]), fingerprint
                    )
                except ContinuationRevisionError:
                    current = self.store.get_continuation(current["id"])
                    continue
                attempts = int(updated.get("stop_count") or 0)
                if attempts >= 3:
                    exhausted = True
                    break
                return {
                    "decision": "block",
                    "reason": self._continuation_hook_reason(summary),
                }
            else:
                # Concurrent progress is not the same as three unchanged
                # checks. Re-read pause/completion before asking for handoff.
                latest = self._continuation_summary(self.store.get_continuation(current["id"]))
                if not latest.get("allow_stop"):
                    return {
                        "decision": "block",
                        "reason": "接续记录正在更新，请重读当前任务的接续计划后处理已授权工作。",
                    }
        if exhausted:
            return {"systemMessage": "接续摘要连续 3 次无进展，需要人工接手；计划未标记完成"}
        return {}

    @staticmethod
    def _continuation_hook_reason(summary: Mapping[str, Any]) -> str:
        """Make a short fixed hook instruction from structured state only."""

        actions = summary.get("actions")
        action = actions[0] if isinstance(actions, Sequence) and actions else {}
        action_type = action.get("type") if isinstance(action, Mapping) else None
        if action_type == "handle_unit":
            return "请先处理已返回执行单元的结果，只在已有授权范围内继续"
        if action_type == "claim_agent":
            return "请先领取 pending_agent 单元，只在已有授权范围内继续"
        if action_type == "review":
            return "请先审查当前实际产物并记录结论，只在已有授权范围内继续"
        if action_type == "prepare":
            return "请先准备当前节点的输入，只在已有授权范围内继续"
        if action_type == "execute_after_authorization_check":
            return "请先核对已有授权后处理已就绪节点"
        return "请先处理画布接续的下一步，只在已有授权范围内继续"
