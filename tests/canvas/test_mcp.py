from __future__ import annotations

import os
import re
import sys
import threading
from pathlib import Path

import pytest

from lfo.canvas.server import CanvasHTTPServer
from lfo.canvas.service import CanvasService
from lfo.runtime.settings import CanvasSettings


def test_review_handoff_mcp_requires_strict_true_before_http(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    import anyio
    from mcp.server.fastmcp.exceptions import ToolError

    from lfo.canvas.mcp_server import create_mcp

    calls = []

    def request(self, method, path, body):
        calls.append((method, path, body))
        return {"run_id": "run", "owner_token": "new-token"}

    monkeypatch.setattr("lfo.canvas.mcp_server.CanvasClient.request", request)
    mcp = create_mcp(CanvasSettings(Path(__file__).resolve().parents[2], tmp_path / "state", tmp_path / "media"))
    args = {"run_id": "run", "reason": "owner lost", "expected_updated_at": "version"}

    async def exercise():
        tools = await mcp.list_tools()
        tool = next(item for item in tools if item.name == "canvas_handoff_review_claim")
        assert tool.inputSchema["properties"]["owner_lost_confirmed"]["type"] == "boolean"
        for invalid in ("true", "false", 1, 0, None, False):
            with pytest.raises(ToolError):
                await mcp.call_tool("canvas_handoff_review_claim", {**args, "owner_lost_confirmed": invalid})
            assert calls == []
        with pytest.raises(ToolError):
            await mcp.call_tool("canvas_handoff_review_claim", args)
        assert calls == []
        await mcp.call_tool("canvas_handoff_review_claim", {**args, "owner_lost_confirmed": True})
        assert len(calls) == 1
        assert calls[0] == ("POST", "/api/runs/run/handoff-review-claim", {
            "reason": "owner lost", "expected_updated_at": "version", "owner_lost_confirmed": True,
        })

    anyio.run(exercise)


def test_stdio_mcp_reads_and_edits_the_same_http_canvas(tmp_path):
    pytest.importorskip("mcp")
    import json

    import anyio
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    project = Path(__file__).resolve().parents[2]
    settings = CanvasSettings(project, tmp_path / "state", tmp_path / "media", 0)
    service = CanvasService(settings, start_worker=False)
    server = CanvasHTTPServer(("127.0.0.1", 0), service)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    settings.discovery.write_text(
        json.dumps(
            {"url": f"http://127.0.0.1:{server.server_address[1]}", "project_root": str(project)}
        ),
        encoding="utf-8",
    )

    async def exercise():
        params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "lfo.canvas",
                "--project",
                str(project),
                "--data-dir",
                str(settings.data_dir),
                "--media-root",
                str(settings.media_root),
                "mcp",
            ],
            env={**os.environ, "PYTHONPATH": str(project / "src")},
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listing = await session.list_tools()
                guide = project / ".agents/skills/canvas-workspace/references/operations.md"
                references = set(re.findall(r"`(canvas_\w+)`", guide.read_text(encoding="utf-8")))
                assert references <= {tool.name for tool in listing.tools}
                assert {"canvas_read", "canvas_edit", "canvas_claim", "canvas_complete", "canvas_production_summary", "canvas_next"}.issubset(
                    {tool.name for tool in listing.tools}
                )
                created = await session.call_tool("canvas_create", {"name": "MCP 画布"})
                assert not created.isError
                canvas = created.structuredContent
                assert canvas is not None
                statistics = await session.call_tool("canvas_production_summary", {"canvas_id": canvas["id"]})
                assert not statistics.isError
                assert statistics.structuredContent["canvas_id"] == canvas["id"]
                assert statistics.structuredContent["run_counts"]["total"]["value"] == 0
                edited = await session.call_tool(
                    "canvas_edit",
                    {
                        "canvas_id": canvas["id"],
                        "version": canvas["version"],
                        "operations": [
                            {
                                "op": "add_node",
                                "node": {
                                    "id": "image-one",
                                    "type": "image",
                                    "position": {"x": 20, "y": 30},
                                    "data": {
                                        "prompt": "对话写入的提示词",
                                        "provider": "pi-imagegen",
                                        "model": "default",
                                        "mode": "create",
                                    },
                                },
                            }
                        ],
                    },
                )
                assert not edited.isError
                assert "graph" not in edited.structuredContent
                assert edited.structuredContent["changed_node_ids"] == ["image-one"]
                actual = service.store.get_canvas(canvas["id"])
                assert actual["graph"]["nodes"][0]["data"]["prompt"] == "对话写入的提示词"
                workspace_edit = await session.call_tool(
                    "canvas_edit",
                    {
                        "canvas_id": canvas["id"],
                        "version": actual["version"],
                        "operations": [
                            {
                                "op": "workspace",
                                "patch": {
                                    "story": "夜行者的故事",
                                    "chapter": "第一章",
                                    "summary": "从门口开始",
                                },
                            }
                        ],
                    },
                )
                assert not workspace_edit.isError
                updated = service.store.get_canvas(canvas["id"])
                assert updated["graph"]["workspace"] == {
                    "story": "夜行者的故事",
                    "chapter": "第一章",
                    "summary": "从门口开始",
                }
                assert updated["graph"]["nodes"] == actual["graph"]["nodes"]
                assert updated["graph"]["edges"] == actual["graph"]["edges"]
                assert updated["graph"]["viewport"] == actual["graph"]["viewport"]
                assert service.store.list_runs() == []
                overview = await session.call_tool("canvas_read", {"canvas_id": canvas["id"]})
                assert overview.structuredContent["view"] == "overview"
                assert "prompt" not in overview.structuredContent["nodes"][0]["data"]
                exact = await session.call_tool("canvas_read", {"canvas_id": canvas["id"], "node_ids": ["image-one"]})
                assert exact.structuredContent["nodes"][0]["data"]["prompt"] == "对话写入的提示词"
                full = await session.call_tool("canvas_read", {"canvas_id": canvas["id"], "view": "full"})
                assert full.structuredContent == updated
                stale_page = await session.call_tool("canvas_read", {"canvas_id": canvas["id"], "offset": 1, "expected_version": canvas["version"]})
                assert stale_page.isError
                next_packet = await session.call_tool("canvas_next", {"canvas_id": canvas["id"], "session_id": "other-session"})
                assert next_packet.structuredContent["status"] == "unregistered"
                item = {"node_id": "image-one", "request_id": "review-mcp"}
                target = {"canvas_id": updated["id"], "version": updated["version"]}
                run = (await session.call_tool("canvas_execute", {**target, **item})).structuredContent
                assert run == service.run_summary(run["id"])
                assert "snapshot" not in run and run["status"] == "pending_agent"
                batch = await session.call_tool("canvas_execute_batch", {**target, "items": [item]})
                assert batch.structuredContent["runs"] == [run]
                for scope in ({}, {"canvas_id": updated["id"]}):
                    assert (await session.call_tool("canvas_runs", scope)).structuredContent == {"runs": [run]}
                frozen = await session.call_tool("canvas_run", {"run_id": run["id"], "full": True})
                assert frozen.structuredContent["snapshot"]["prompt"] == "对话写入的提示词"
                claimed = service.claim_agent(run["id"], ["GenerateImages"])
                output = tmp_path / "original.png"
                output.write_bytes(b"image")
                done = service.complete_agent(
                    run["id"],
                    claimed["owner_token"],
                    outputs=[{"path": str(output), "kind": "image"}],
                )
                old_token = service.store.claim_review(run["id"])
                handoff_args = {
                    "run_id": run["id"], "reason": "Prior reviewer lost token",
                    "expected_updated_at": service.store.get_run(run["id"])["updated_at"],
                    "owner_lost_confirmed": True,
                }
                handoff = await session.call_tool("canvas_handoff_review_claim", handoff_args)
                assert not handoff.isError
                assert handoff.structuredContent["owner_token"] != old_token
                assert (await session.call_tool("canvas_handoff_review_claim", handoff_args)).isError
                old_token = handoff.structuredContent["owner_token"]
                reviewed = service.review_output(
                    run["id"],
                    old_token,
                    "INCONCLUSIVE",
                    done["outputs"][0]["path"],
                    ["needs closer inspection"],
                )
                reopened = await session.call_tool(
                    "canvas_reopen_review",
                    {
                        "run_id": run["id"],
                        "reason": "Local inspection completed",
                        "expected_updated_at": reviewed["updated_at"],
                    },
                )
                assert not reopened.isError
                assert reopened.structuredContent["owner_token"] != old_token
                duplicate = await session.call_tool(
                    "canvas_reopen_review",
                    {
                        "run_id": run["id"],
                        "reason": "Local inspection completed",
                        "expected_updated_at": reviewed["updated_at"],
                    },
                )
                assert duplicate.isError
                actual_run = await session.call_tool(
                    "canvas_run", {"run_id": run["id"], "full": True}
                )
                assert (
                    actual_run.structuredContent["review_history"][0]["review"]
                    == reviewed["review"]
                )
                assert "review_owner_token" not in actual_run.structuredContent

                recovery_run = service.confirm(
                    updated["id"], "image-one", updated["version"], "recovery-mcp"
                )
                execution_owner = service.claim_agent(recovery_run["id"], ["GenerateImages"])[
                    "owner_token"
                ]
                service.complete_agent(
                    recovery_run["id"],
                    execution_owner,
                    status="unknown",
                    error="pre-submit failure",
                )
                previous_recovery = service.store.claim_recovery(
                    recovery_run["id"], "Inspect failure"
                )
                recovery_state = service.store.get_run(recovery_run["id"])
                args = {
                    "run_id": recovery_run["id"],
                    "reason": "Prior claimant lost its token",
                    "expected_updated_at": recovery_state["updated_at"],
                }
                handoff = await session.call_tool("canvas_handoff_recovery", args)
                assert not handoff.isError
                assert handoff.structuredContent["owner_token"] != previous_recovery
                repeated = await session.call_tool("canvas_handoff_recovery", args)
                assert repeated.isError
                recovered = await session.call_tool(
                    "canvas_reconcile",
                    {
                        "run_id": recovery_run["id"],
                        "owner_token": handoff.structuredContent["owner_token"],
                        "status": "failed",
                        "evidence": {
                            "request_id": recovery_run["request_id"],
                            "remote_status": "failed",
                            "source": "operator_confirmation",
                            "reason": "Failure happened before submission",
                        },
                    },
                )
                assert not recovered.isError
                assert recovered.structuredContent["status"] == "failed"

    try:
        anyio.run(exercise)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        service.close()
