"""Agent run claim, progress, completion, hand-off and reconciliation."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from ..graph import CanvasError
from .base import _ServiceBase


class _AgentRuns(_ServiceBase):

    def claim_agent(self, run_id: str, host_tools: list[str] | None = None) -> dict[str, Any]:
        run = self.store.get_run(run_id)
        capability = self.catalog.validate(run["snapshot"], host_tools, for_claim=True)
        if capability["execution"] != "agent" or not capability["available"]:
            raise ValueError("当前会话不能接手这个生成任务")
        effective = self.media.execution_snapshot(run["snapshot"])
        token = uuid.uuid4().hex
        claimed = self.store.claim_run(run_id, owner_token=token)
        self._notify()
        return {
            **self._public_run(claimed),
            "owner_token": token,
            "execution_snapshot": effective,
            "skill": capability["skill"],
            "output_dir": str(self.settings.output_dir(run["canvas_id"], run_id)),
            "instructions": capability.get(
                "handoff", "消费确认后的输入，通过完成接口回填实际产物。"
            ),
        }

    def complete_agent(
        self,
        run_id: str,
        owner_token: str,
        *,
        outputs: list[dict[str, Any]] | None = None,
        status: str = "succeeded",
        error: str | None = None,
        provider_task_id: str | None = None,
        stage: str | None = None,
        evidence: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._confirm_lock:
            run = self.store.get_run(run_id)
            if not owner_token or run.get("owner_token") != owner_token:
                raise CanvasError("此执行请求不属于当前接手方", code="owner_conflict", status=409)
            if run["status"] != "running":
                raise CanvasError(
                    "此任务已结束或状态已改变，不能重复完成", code="run_conflict", status=409
                )
            if status not in {"succeeded", "failed", "unknown"}:
                raise ValueError("只能回填成功、失败或状态未知")
            provider_task_id = self._provider_task_id(run, provider_task_id)
        # Media preparation may decode a full clip. Do not hold the global
        # confirmation lock while unrelated nodes need to submit or finish.
        checked_outputs = (
            self._validate_output_payload(outputs, run["snapshot"]["node_type"])
            if status == "succeeded" else None
        )
        collected = (
            self._collect_outputs(checked_outputs, run["canvas_id"], run_id)
            if checked_outputs is not None else []
        )
        with self._confirm_lock:
            current = self.store.get_run(run_id)
            if current["status"] != "running" or current.get("owner_token") != owner_token:
                raise CanvasError("媒体准备期间任务状态或接手方已改变", code="run_conflict", status=409)
            provider_task_id = self._provider_task_id(current, provider_task_id)
            updated = self.store.update_run(
                run_id,
                status=status,
                outputs=collected,
                error=error,
                provider_task_id=provider_task_id,
                stage=stage
                or ("media_validation" if status == "succeeded" else run.get("stage", "submit")),
                evidence=evidence,
            )
            self._notify()
            return self._public_run(updated)

    def handoff_recovery(
        self, run_id: str, reason: str, expected_updated_at: str
    ) -> dict[str, Any]:
        with self._confirm_lock:
            token = self.store.handoff_recovery(run_id, reason, expected_updated_at)
        self._notify()
        return {"run_id": run_id, "owner_token": token}

    def handoff_agent_claim(
        self, run_id: str, reason: str, expected_updated_at: str
    ) -> dict[str, Any]:
        with self._confirm_lock:
            token = self.store.handoff_agent_claim(run_id, reason, expected_updated_at)
        self._notify()
        return {"run_id": run_id, "owner_token": token}

    def reconcile_run(
        self,
        run_id: str,
        owner_token: str,
        status: str,
        evidence: dict[str, Any],
        outputs: list[dict[str, Any]] | None = None,
        provider_task_id: str | None = None,
    ) -> dict[str, Any]:
        with self._confirm_lock:
            return self._reconcile_run(
                run_id, owner_token, status, evidence, outputs, provider_task_id
            )

    def _reconcile_run(
        self,
        run_id: str,
        owner_token: str,
        status: str,
        evidence: dict[str, Any],
        outputs: list[dict[str, Any]] | None,
        provider_task_id: str | None,
    ) -> dict[str, Any]:
        run = self.store.get_run(run_id)
        if not owner_token or owner_token not in {
            run.get("owner_token"),
            run.get("recovery_token"),
        }:
            raise CanvasError("核实需要原任务的接手令牌", code="owner_conflict", status=409)
        if run["status"] != "unknown" and not (
            run["status"] == "failed" and run.get("stage") in {"collection", "media_validation"}
        ):
            raise CanvasError("这个任务当前不需要结果核实", code="run_conflict", status=409)
        if status not in {"succeeded", "failed", "cancelled"}:
            raise ValueError("核实结果需要 succeeded、failed 或 cancelled")
        is_owner = run.get("owner_token") == owner_token
        is_recovery = run.get("recovery_token") == owner_token
        candidate_outputs = outputs if status == "succeeded" else None
        # Validate proof, task identity and ownership while no files have yet
        # been copied.  reconcile_run repeats this atomically at commit time.
        self.store.preflight_reconcile(
            run_id,
            status=status,
            evidence=evidence,
            outputs=candidate_outputs,
            provider_task_id=provider_task_id,
            owner_token=owner_token if is_owner else None,
            recovery_token=owner_token if is_recovery else None,
        )
        checked_outputs = (
            self._validate_output_payload(outputs, run["snapshot"]["node_type"])
            if status == "succeeded"
            else None
        )
        collected = (
            self._collect_outputs(checked_outputs, run["canvas_id"], run_id)
            if checked_outputs is not None
            else None
        )
        result = self.store.reconcile_run(
            run_id,
            status=status,
            evidence=evidence,
            outputs=collected,
            provider_task_id=provider_task_id,
            owner_token=owner_token if run.get("owner_token") == owner_token else None,
            recovery_token=owner_token if run.get("recovery_token") == owner_token else None,
        )
        self._notify()
        return self._public_run(result)

    def release_verified_local_resource(self, run_id: str, audit_path: str) -> dict[str, Any]:
        """Release a recovered producer's capacity without asserting job success."""
        from lfo.comfy.admission import (
            _verified_windows_listener,
            inspect_submission,
            state_directory,
        )
        from lfo.comfy.local_video_recovery import verify_recovered_video

        run = self.store.get_run(run_id)
        audit_root = (state_directory() / "reconciliations").resolve(strict=True)
        audit_file = Path(audit_path).resolve(strict=True)
        if not os.path.samefile(audit_file.parent, audit_root) or audit_file.suffix != ".json":
            raise ValueError("audit must be an original guard reconciliation record")
        audit = json.loads(audit_file.read_text(encoding="utf-8"))
        if audit.get("kind") != "verified_local_video_resource_release":
            raise ValueError("audit does not prove a local video resource release")
        proof, receipt = audit.get("proof", {}), audit.get("receipt", {})
        if inspect_submission() is not None:
            raise ValueError("a submission receipt still occupies the machine")
        if not audit.get("restart_evidence") or _verified_windows_listener(receipt["base_url"]) != audit.get("listener"):
            raise ValueError("replacement server identity changed since the audit")
        checked = verify_recovered_video(
            run=run,
            receipt=receipt,
            output_root=Path(audit["workspace"]) / "output",
            video=Path(proof["output_path"]),
            expected_sha256=proof["sha256"],
            server_restarted_at=datetime.fromisoformat(proof["server_restarted_at"]),
        )
        if checked != proof or proof.get("provider_terminal_status") != "unknown":
            raise ValueError("stored audit and reverified original evidence differ")
        if inspect_submission() is not None:
            raise ValueError("another submission occupied the machine during verification")
        result = self.store.release_unknown_resource(
            run_id,
            request_id=proof["request_id"],
            provider_task_id=proof["provider_task_id"],
            audit_path=str(audit_file),
            output_sha256=proof["sha256"],
        )
        self._notify()
        return self._public_run(result)

    def cancel_pending(self, run_id: str) -> dict[str, Any]:
        result = self._public_run(self.store.cancel_pending(run_id))
        self._notify()
        return result

    def set_attention(self, run_id: str, state: str, reason: str) -> dict[str, Any]:
        result = self.store.set_attention(run_id, state, reason)
        self._notify()
        return self._public_run(result)

    def progress_agent(
        self,
        run_id: str,
        owner_token: str,
        stage: str,
        provider_task_id: str | None = None,
        evidence: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        run = self.store.get_run(run_id)
        if not owner_token or run.get("owner_token") != owner_token or run["status"] != "running":
            raise CanvasError("进度不属于当前接手任务", code="owner_conflict", status=409)
        result = self.store.update_run(
            run_id,
            stage=stage,
            provider_task_id=self._provider_task_id(run, provider_task_id),
            evidence=evidence,
        )
        self._notify()
        return self._public_run(result)
