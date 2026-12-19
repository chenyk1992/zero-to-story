"""Read-only checks across a creative blueprint, resolved inputs and accepted runs."""
from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

Record = Mapping[str, Any]


def _digest(value: Any, root: Path | None) -> str | None:
    if root is None or not isinstance(value, str) or not value:
        return None
    try:
        path = Path(value).resolve(strict=True)
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            return None
        with path.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest()
    except (ValueError, OSError, RuntimeError):
        return None


def _object(value: Any) -> Record:
    if not isinstance(value, Mapping):
        raise ValueError('Expected an object in the continuity declaration')
    return value


def inspect_handoff(
    blueprint: Record, panel_id: str, snapshot: Record, canvas: Record,
    runs: Sequence[Record], media_root: Path | None,
) -> list[dict[str, Any]]:
    generation = _object(blueprint.get('generation', {}))
    adopted = _object(generation.get('accepted_states', {}))
    shots = [_object(item) for item in generation.get('shots', [])]
    targets = [shot for shot in shots if shot.get('panel_id') == panel_id]
    plans = [_object(item) for item in generation.get('panel_plans', [])]
    plan = next((item for item in plans if item.get('panel_id') == panel_id), {})
    bindings = _object(plan.get('h3_bindings', {}))
    inputs = _object(snapshot.get('inputs', {}))
    findings: list[dict[str, Any]] = []
    nodes = {n['id']: n for n in canvas['graph']['nodes']}
    by_run = {r['id']: r for r in runs if r.get('canvas_id') == canvas.get('id')}
    verified: dict[str, Record | None] = {}

    def issue(code: str, message: str) -> None:
        findings.append({'code': code, 'severity': 'error', 'message': f'{panel_id}: {message}'})

    def accepted(source: str, pin: Record) -> Record | None:
        if source in verified:
            return verified[source]
        verified[source] = None
        origin = next((s for s in shots if s.get('id') == source), None)
        if not origin or not isinstance(pin.get('run_id'), str):
            return None
        group = [_object(p) for p in blueprint.get('panels', []) if _object(p).get('id') == origin.get('panel_id')]
        shot_ids = group[0].get('shot_ids') if len(group) == 1 else None
        if not isinstance(shot_ids, list) or not shot_ids or shot_ids[-1] != source:
            return None
        run = by_run.get(pin['run_id'], {})
        node = nodes.get(run.get('node_id'), {})
        data = node.get('data', {})
        review = run.get('review') or {}
        digest = pin.get('output_sha256')
        if (node.get('type') != 'video' or data.get('panel_id', node.get('id')) != origin.get('panel_id')
                or run.get('status') != 'succeeded' or run.get('matches_current') is not True
                or review.get('decision') != 'ACCEPT' or not isinstance(digest, str)
                or digest != review.get('output_sha256') or _digest(review.get('output_path'), media_root) != digest):
            return None
        verified[source] = _object(review.get('end_state', {}))
        return verified[source]

    for shot in targets:
        before = _object(shot.get('state_before', {}))
        for key, source in _object(shot.get('carry_from', {})).items():
            if not isinstance(source, str):
                raise ValueError('Invalid carry_from source')
            if source not in adopted:
                continue
            pin = _object(adopted[source])
            actual = accepted(source, pin)
            label = f"{source} / {pin.get('run_id')} → {shot['id']} / {key}"
            if actual is None:
                issue('CONT-VERSION', f'{label} 采用版本、节点、末镜或文件摘要不匹配')
            elif key not in actual or actual[key] is None:
                issue('CONT-EVIDENCE', f'{label} 采用记录缺少末态依据')
            elif key not in before or actual[key] != before[key] or type(actual[key]) is not type(before[key]):
                issue('CONT-DRIFT', f'{label} 采用值 {actual[key]!r} 与当前进入值 {before.get(key)!r} 不符')
            if plan.get('tail_from') == source:
                frame = inputs.get('first_frame') or {}
                parent = frame.get('accepted_source') or {}
                if (frame.get('source_run_id') != pin.get('run_id')
                        or parent.get('output_sha256') != pin.get('output_sha256')
                        or not isinstance(frame.get('sha256'), str)
                        or _digest(frame.get('path'), media_root) != frame['sha256']):
                    issue('CONT-TAIL', f'{label} 首帧未绑定该采用版本')
        for character, raw in _object(bindings.get('characters', {})).items():
            binding = _object(raw)
            for field, asset in [('look', 'picture'), ('voice', 'audio')]:
                key = f'person.{character}.{field}'
                if key in before and (field in binding or asset in binding) and (
                    not binding.get(field) or binding[field] != before[key]
                ):
                    issue('CONT-IDENTITY', f"{shot['id']} / {key} 与 {binding.get(asset)} 的绑定版本不符")

    if 'tail_from' in plan:
        tail = plan['tail_from']
        if (not isinstance(tail, str) or tail not in adopted
                or not any(tail in _object(s.get('carry_from', {})).values() for s in targets)):
            issue('CONT-TAIL', 'tail_from 必须指向已声明继承的采用末镜')
    paths = _object(bindings.get('paths', {}))
    for key, expected in _object(bindings.get('sha256', {})).items():
        path = paths.get(key)
        present = any(isinstance(item, Mapping) and item.get('path') == path
                      for value in inputs.values() for item in (value if isinstance(value, list) else [value]))
        if (not present or not isinstance(expected, str) or not re.fullmatch('[a-f0-9]{64}', expected)
                or _digest(path, media_root) != expected):
            issue('CONT-ASSET', f'{key} 未接入、不可读或内容已改变')
    return findings
