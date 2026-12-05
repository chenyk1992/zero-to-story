# Comfy adapter 输入与执行协议

仅在维护、诊断 adapter 或需要核对内部字段时读取。生产入口见 [SKILL.md](../SKILL.md)，能力来源见 [capability.json](../capability.json)。

## Confirmed snapshot

The entry script accepts a JSON object with this shape:

```json
{
  "request_id": "the Canvas run.request_id injected by the service",
  "node_id": "video-1",
  "node_type": "video",
  "provider": "comfy",
  "model": "h3",
  "mode": "fl2v",
  "prompt": "The already approved H3 prompt",
  "parameters": {
    "duration": 5,
    "aspect_ratio": "9:16",
    "megapixels": 0.4,
    "sampler_profile": "pika_flex_int8",
    "steps": 6,
    "seed": 123
  },
  "inputs": {
    "first_frame": {"path": "C:/media/first.png", "kind": "image"},
    "last_frame": {"path": "C:/media/last.png", "kind": "image"},
    "reference_images": [],
    "reference_videos": [],
    "reference_audios": []
  }
}
```

`parameters.options.comfy` and `parameters.comfy` are also accepted for the provider-specific fields. The adapter does not merge conflicting copies silently. The four modes have explicit input rules:

- `t2v` accepts no media inputs.
- `i2v` requires exactly one `first_frame` image.
- `fl2v` requires exactly one `first_frame` image and one `last_frame` image.
- `r2v` requires at least one typed reference in `reference_images`, `reference_videos`, or `reference_audios`; its fixed reference slots are preserved and are never inferred from prompt text. It optionally accepts `first_frame`, encoded through `MiniMaxH3AddGuide` at `frame_idx=0` after reference conditioning. This is a temporal image anchor, separate from ordinary references; it does not renumber their slots. Ordinary R2V leaves `parameters.options.comfy.frame_zero_video_guide` false or unset. When explicitly selected and verified as a special route, this option consumes the first `reference_video` as a short multi-frame guide at `frame_idx=0`, together with its extracted soundtrack, instead of as a semantic `<Video N>` reference. The guide must contain a valid H3 clip length such as 22 frames and the generated result includes that overlap. Voice references remain on the R2V audio-reference route, never on AddGuide's soundtrack input. `last_frame` is not supported in this combined route. VAE resizing/encoding means the decoded first frame is not promised to be pixel-identical to the source; inspect the actual opening and transition.

Overlap removal that determines the adopted Panel must happen before its first review, or follow the existing legal derived/reopened-review path in [post-production adoption](../../zero-to-story/references/video-qc.md#后期与采用状态). Cropping an already ACCEPTed source only in final assembly preserves its original review and tail-frame binding; it does not replace the adopted Panel. This option does not create a duration-padding exception, an ACCEPT replacement API, or permission to resubmit. Verify compatibility with the planned duration, reference labels and continuation before confirmation.

The first three parameters are required for H3 execution. `sampler_profile` and `steps` are also required because the canvas must record the chosen Comfy sampling route instead of inheriting example values embedded in a template. `pika_flex_int8` (default recommended) and `pika_flex_nvfp4` (backup) accept exactly 6 steps; `native` accepts steps of at least 8. `seed`, `fps`, and `reference_image_size` are optional when supported by the selected mode.

### Pika Flex and execution options

The following optional field is accepted in the same provider-option locations, including `parameters.options.comfy`. Conflicting duplicate values are rejected before upload.

| Field | Unset behavior | Explicit values |
| --- | --- | --- |
| `video_decode` | `full` | `full`, `tiled` |

- `pika_flex_int8` loads `minimax_h3_*_pruned_int8_convrot.safetensors`, `minimax_h3_video_vae_int8_convrot.safetensors`, and `LoraLoaderModelOnly` (`pika_h3_flex_*_v1_bf16.safetensors`, 6 steps, `lcm` + 7-point `ManualSigmas`, `BasicGuider`).
- `pika_flex_nvfp4` loads `MiniMax_H3_*_pruned_nvfp4.safetensors`, `minimax_h3_video_vae_int8_convrot.safetensors`, and `LoraLoaderBypassModelOnly` (`pika_h3_flex_*_v1_bf16.safetensors`, 6 steps, `lcm` + 7-point `ManualSigmas`, `BasicGuider`).
- `native` loads `minimax_h3_*_pruned_int8_convrot.safetensors` and `minimax_h3_video_vae_fp16.safetensors` without LoRA acceleration (`>= 8` steps).

`video_decode` supports all three profiles and all four modes. Empty optional fields behave as unset. Full decode preserves the existing graph; tiled decode replaces only `VAEDecode` with `VAEDecodeTiled`, with Comfy defaults `tile_size=512`, `overlap=64`, `temporal_size=64`, and `temporal_overlap=8`. Audio decoding and video/audio wiring stay on their original routes. Tiled decode is an explicit choice, not a speed guarantee or an automatic fallback after OOM.

### Execution measurements

After successful media validation, the adapter saves `execution-report.json` beside the actual run video (schema `comfy-video-execution.v1`). It records the original request/task IDs, UTC timestamp, model filenames, LoRA config (if Pika Flex is used), sampling parameters, decode mode and observed wall-clock timings. It is a diagnostic sidecar, not an extra media output or a new database.

`timings_seconds` includes input validation, resource/startup wait, preparation/upload, preflight, submission, provider wait, fetching, collection/validation and total adapter time. Provider wait includes Comfy queueing, model loading, text/reference encoding, sampling, VAE decode, encoding the final video and polling latency (up to the existing five-second interval). These measurements do not separate GPU stages. `provider_stage_timings_seconds` and `peak_vram_bytes` remain `null` until a provider supplies actual evidence. The report does not include content acceptance or speed claims. Failed or unknown runs do not produce a new success report and never trigger a second submission.

## Canvas service invocation

For an unknown submission with no provider ID, an operator who actually observed the old instance stop and a new instance start may use the audited `--operator-reconcile` / `--server-restarted-at` route described in [local recovery](../../../../guides/local-windows.md#诊断与恢复). It verifies timestamp ordering, matching request and missing provider ID, and readiness of the original endpoint. Empty queues and missing history are not restart evidence. Reconcile the original Canvas run separately with the same evidence before an authorized new Canvas request; never fabricate a provider ID or manually remove the receipt.

The Canvas service is the production caller. After confirmation freezes a run, the service writes the snapshot, injects that run's `request_id`, and invokes the entrypoint with the run's existing output directory:

```text
python scripts/execute.py --input confirmed-snapshot.json --output-dir <existing-run-output>
```

This command documents the service's internal invocation and may be used only for scoped adapter debugging against an already frozen run. Running it manually does not create authorization, does not register a Canvas result, and must never be used to bypass the Canvas production route.

The Canvas service reads project-local `.lfo/comfy-mcp.json`, or the `LFO_COMFY_MCP_URL`, `LFO_COMFY_MCP_COMMAND`, `LFO_COMFY_MCP_COMFY_BIN`, `LFO_COMFY_MCP_TIMEOUT`, and `LFO_COMFY_MCP_MODEL_VENV` environment settings. The project does not read `.codex/config.toml`. `LFO_FFPROBE` selects the media-probe executable. The configured CLI binary is passed to the official MCP server as `COMFY_BIN`; project code never invokes it directly.

The default endpoint is `http://127.0.0.1:8188` and must remain a local loopback target. Before submission, normal runs call `validate_workflow` once for the full graph. Node schemas are enumerated only for explicit diagnostics; missing nodes or invalid choices still fail full-graph validation. Dynamic `LoadImage`, `LoadVideo`, and `LoadAudio` file-list choices are excluded from the supplemental diagnostic check because the frozen media is uploaded immediately before validation. Each MCP `upload_file(overwrite=False)` call uses a UUID-prefixed source copy; the workflow token comes from its `cloud_name`, `subfolder`, and `type` receipt. The guard writes submission intent before one `run_workflow(wait=False)` call, then persists the returned `prompt_id`. The same session polls `job(action="status")` and calls `fetch_outputs` after a proven completed state. A successful run emits progress JSON events and ends with exactly one result line:

```json
{"status":"succeeded","outputs":[{"path":"C:/.../video.mp4","kind":"video","name":"video.mp4"}],"provider_task_id":"..."}
```

The copied result is checked with the project's low-level ffprobe media helper. A non-empty MP4 extension alone is insufficient: the file must have a readable video stream, positive dimensions, a codec, and positive duration. Timeout, malformed output, unavailable assets, validation errors, corrupted output, and non-terminal Comfy failures exit non-zero. If the provider has explicitly reported a generation failure, the final event has `status: "failed"`; if submission or remote completion cannot be proven, it has `status: "unknown"` and preserves any early `provider_task_id`. The caller owns retry policy, QC, database recording, and any subsequent provider choice.

Before submission, the adapter uses the Canvas Comfy `lfo.comfy.admission.VideoSubmissionGuard`. Its machine-wide OS lock covers submission and the wait for a proven terminal state, so another local run cannot enter while this one is active. A persistent submission receipt is stored under the configured application data directory (or `LFO_VIDEO_STATE`) for uncertainty reconciliation; it is not a second request database. The Canvas run's injected `request_id` is used for that receipt. If a submission is uncertain, inspect it with `python -m lfo.comfy.admission`; `--reconcile REQUEST_ID` calls MCP `job` for the original task and never resubmits. Do not bypass or reimplement this guard.

Technical success does not by itself mean content acceptance. For story production or an explicitly required content review, the caller checks the actual file against the agreed criteria and records `ACCEPT`, `REJECT`, or `INCONCLUSIVE` with observable visual and audio evidence. Ordinary canvas components require technical completion only. The script does not perform semantic review. A real tail frame is extracted from the adopted version only after `ACCEPT` when the next shot needs it. Follow the shared production rules for review and handoff.

The `templates/` files are this Skill's bundled H3 API resources. They provide the supported graph shapes that this Canvas adapter fills from the frozen run snapshot.
