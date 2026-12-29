from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from lfo.canvas.continuity_check import inspect_handoff
from lfo.canvas.graph import resolve_snapshot
from lfo.canvas.server import CanvasHTTPServer
from lfo.canvas.service import CanvasService
from lfo.runtime.settings import CanvasSettings


@pytest.fixture
def adopted(tmp_path):
    settings = CanvasSettings(Path(__file__).resolve().parents[2], tmp_path / 'state', tmp_path / 'media')
    service = CanvasService(settings, start_worker=False)
    graph = {
        'nodes': [{'id': 'P1', 'type': 'video', 'position': {'x': 0, 'y': 0},
                   'data': {'prompt': 'walk', 'provider': 'comfy', 'mode': 't2v', 'model': 'h3'}}],
        'edges': [], 'selection': [], 'viewport': {'x': 0, 'y': 0, 'zoom': 1},
    }
    graph['nodes'].append({'id': 'P3', 'type': 'video', 'position': {'x': 400, 'y': 0}, 'data': {
        'prompt': 'integrated_multimodal_description: [Shot 1] Lin waits at the window.\n\n'
                  'overall_soundscape: Rain.\n\nnon_diegetic_music: N/A',
        'options': {'comfy': {'attention': 'auto', 'fps': 24, 'sampler_profile': 'pika_flex_int8',
                              'seed': 287431, 'steps': 6, 'video_decode': 'tiled'}},
        'provider': 'comfy', 'mode': 't2v', 'model': 'h3', 'megapixels': 0.6, 'duration': 5, 'aspect_ratio': '16:9'}})
    canvas = service.store.create_canvas('continuity', graph)
    run = service.store.create_run(canvas['id'], 'P1', canvas['version'], 'r1', resolve_snapshot(canvas, 'P1'),
                                   status='pending_agent', resource_key='video')
    rid = run['id']
    service.store.claim_run(rid, owner_token='owner')
    output = settings.output_dir(canvas['id'], rid) / 'clip.mp4'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(b'output version 1')
    service.store.update_run(rid, status='succeeded', outputs=[{'kind': 'video', 'path': str(output)}])
    review = service.review_output(rid, service.store.claim_review(rid), 'ACCEPT', str(output),
                                   ['test boundary'], end_state={'holder': 'Lin', 'position': 'window'})['review']
    target = {'id': 'C3', 'panel_id': 'P3', 'state_before': {'holder': 'Lin', 'person.Lin.look': 'coat',
              'person.Lin.voice': 'v1'}, 'carry_from': {'holder': 'C1'}}
    plan = {'panel_id': 'P3', 'h3_bindings': {'characters': {'Lin': {'look': 'coat', 'voice': 'v1'}}}}
    doc = {'panels': [{'id': 'P1', 'shot_ids': ['C1']}], 'generation': {
        'shots': [{'id': 'C1', 'panel_id': 'P1'}, target], 'panel_plans': [plan],
        'accepted_states': {'C1': {'run_id': rid, 'output_sha256': review['output_sha256']}},
    }}
    try:
        yield service, canvas, doc, output
    finally:
        service.close()


@pytest.mark.parametrize(('change', 'code'), [
    ('none', None), ('unrelated', None), ('owner', 'CONT-DRIFT'), ('missing', 'CONT-EVIDENCE'),
    ('review', 'CONT-VERSION'), ('bytes', 'CONT-VERSION'), ('run', 'CONT-VERSION'),
    ('digest', 'CONT-VERSION'), ('panel', 'CONT-VERSION'), ('notlast', 'CONT-VERSION'),
    ('look', 'CONT-IDENTITY'), ('voice', 'CONT-IDENTITY'), ('tail', 'CONT-TAIL'),
])
def test_adopted_state_impact(adopted, change, code):
    service, canvas, doc, output = adopted
    generation = doc['generation']
    pin = generation['accepted_states']['C1']
    shot = generation['shots'][1]
    plan = generation['panel_plans'][0]
    if change == 'unrelated':
        generation['accepted_states']['C2'] = {'run_id': 'not used'}
    elif change == 'owner':
        shot['state_before']['holder'] = 'He'
    elif change == 'missing':
        shot['carry_from']['voice'] = 'C1'
    elif change == 'review':
        other = service.store.create_run(canvas['id'], 'P1', canvas['version'], 'r2',
                                         resolve_snapshot(canvas, 'P1'), status='pending_agent')
        service.store.claim_run(other['id'], owner_token='owner2')
        service.store.update_run(other['id'], status='succeeded', outputs=[{'kind': 'video', 'path': str(output)}])
        assert service.store.get_run(pin['run_id'])['review']['decision'] == 'ACCEPT'
        pin['run_id'] = other['id']
    elif change == 'bytes':
        output.write_bytes(b'output version 2')
    elif change == 'run':
        pin['run_id'] = 'unrelated'
    elif change == 'digest':
        pin['output_sha256'] = 'a' * 64
    elif change == 'panel':
        generation['shots'][0]['panel_id'] = 'other'
    elif change == 'notlast':
        doc['panels'][0]['shot_ids'].append('C2')
    elif change in ('look', 'voice'):
        plan['h3_bindings']['characters']['Lin'][change] = 'outdated'
    elif change == 'tail':
        plan['tail_from'] = 'C1'
    runs = service.runs(canvas['id'])
    result = inspect_handoff(doc, 'P3', {}, canvas, runs, service.settings.media_root)
    assert [item['code'] for item in result] == ([code] if code else [])
    assert not inspect_handoff(doc, 'P2', {}, canvas, runs, service.settings.media_root)


@pytest.mark.parametrize('slot', ['reference_images', 'reference_audios'])
def test_bound_file_content(adopted, slot):
    service, canvas, doc, output = adopted
    root = service.settings.media_root
    path = output.with_suffix('.wav' if slot == 'reference_audios' else '.png')
    path.write_bytes(b'old')
    binding = doc['generation']['panel_plans'][0]['h3_bindings']
    binding.update(paths={'asset': str(path)}, sha256={'asset': hashlib.sha256(b'old').hexdigest()})
    snapshot = {'inputs': {slot: [{'path': str(path)}]}}
    runs = service.runs(canvas['id'])
    assert not inspect_handoff(doc, 'P3', snapshot, canvas, runs, root)
    path.write_bytes(b'new')
    assert inspect_handoff(doc, 'P3', snapshot, canvas, runs, root)[0]['code'] == 'CONT-ASSET'


def test_tail_bytes(adopted):
    service, canvas, doc, output = adopted
    generation = doc['generation']
    generation['panel_plans'][0]['tail_from'] = 'C1'
    pin = generation['accepted_states']['C1']
    path = output.with_suffix('.png')
    path.write_bytes(b'tail')
    frame = dict(path=str(path), sha256=hashlib.sha256(b'tail').hexdigest(),
                 source_run_id=pin['run_id'], accepted_source=pin)
    snapshot = {'inputs': {'first_frame': frame}}
    args = doc, 'P3', snapshot, canvas, service.runs(canvas['id']), service.settings.media_root
    assert not inspect_handoff(*args)
    path.write_bytes(b'edit')
    assert [item['code'] for item in inspect_handoff(*args)] == ['CONT-TAIL']
    path.write_bytes(b'tail')
    del frame['sha256']
    assert [item['code'] for item in inspect_handoff(*args)] == ['CONT-TAIL']


@pytest.mark.parametrize(('field', 'asset'), [('look', 'picture'), ('voice', 'audio')])
def test_binding_version(adopted, field, asset):
    service, canvas, doc, _ = adopted
    binding = doc['generation']['panel_plans'][0]['h3_bindings']['characters']['Lin']
    del binding[field]
    args = doc, 'P3', {}, canvas, service.runs(canvas['id']), service.settings.media_root
    assert not inspect_handoff(*args)
    binding[asset] = 'Lin'
    assert [item['code'] for item in inspect_handoff(*args)] == ['CONT-IDENTITY']


def test_handoff_cli(adopted, tmp_path, monkeypatch):
    service, canvas, doc, _ = adopted
    host = str(Path(sys.executable))
    monkeypatch.setenv('LFO_COMFY_MCP_COMMAND', host)
    monkeypatch.setenv('LFO_COMFY_MCP_COMFY_BIN', host)
    doc.update(schema='zero-to-story.creative-blueprint.v2', dialogue=[])
    doc['panels'].append(dict(id='P3', shot_ids=['C3'], duration_s=5))
    doc['generation']['panel_plans'] = [dict(panel_id='P3', operation='video.text_to_video')]
    shot = doc['generation']['shots'][1]
    doc['generation']['shots'][0].update(order=1, dialogue_ids=[])
    shot.update(order=2, dialogue_ids=[])
    root = service.settings.project_root
    server = CanvasHTTPServer(('127.0.0.1', 0), service)
    thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
    thread.start()
    try:
        plan = tmp_path / 'plan.json'
        for holder, expected in [('Lin', 0), ('He', 1)]:
            shot['state_before']['holder'] = holder
            plan.write_text(json.dumps(doc), encoding='utf8')
            result = subprocess.run([
                sys.executable, str(root / '.agents/skills/h3-prompt-writing/scripts/validate_prompt.py'),
                '--url', f'http://127.0.0.1:{server.server_port}', '--canvas-id', canvas['id'],
                '--node-id', 'P3', '--panel-id', 'P3', '--expected-version', str(canvas['version']),
                '--blueprint', str(plan), '--project', str(root), '--json',
            ], capture_output=True, timeout=20, env=dict(os.environ, LFO_WORKSPACE=str(service.settings.media_root),
                LFO_CANVAS_DATA=str(service.settings.data_dir), PYTHONUTF8='1', PYTHONPATH=str(root / 'src')))
            assert result.returncode == expected, (result.stdout.decode(), result.stderr.decode())
            assert [f['code'] for f in json.loads(result.stdout)['findings']] == ['CONT-DRIFT'] * expected
        assert service.store.get_canvas(canvas['id'])['version'] == canvas['version']
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
