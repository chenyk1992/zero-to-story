from __future__ import annotations

import copy
import json
import re
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / '.agents/skills'
SOURCE = ROOT / 'tests/fixtures/production_stories.json'
STORIES = json.loads(SOURCE.read_bytes())
validate = runpy.run_path(str(SKILLS / 'zero-to-story/scripts/validate_creative_blueprint.py'))['validate_blueprint']
lint = runpy.run_path(str(SKILLS / 'h3-prompt-writing/scripts/h3_prompt_lint.py'))['lint_snapshot']


def compile_story(story):
    title, actors = story['title'], list(story['cast'])
    holder = 'prop.' + story['prop'] + '.holder'
    generation = {'limits': {'reference_slots': 5, 'max_critical_characters': 3, 'max_actions': 2,
                             'max_camera_moves': 1, 'max_dialogue_lines': 1}, 'panel_plans': [], 'shots': []}
    doc = {'schema': 'zero-to-story.creative-blueprint.v2',
           'project': {'title': title, 'scope': 'offline', 'target_duration_s': len(story['shots']) * 5},
           'source': {'canonical': SOURCE.relative_to(ROOT).as_posix(), 'conflicts': []},
           'scenes': [], 'panels': [], 'coverage': [], 'dialogue': [], 'generation': generation}
    snapshots = {}
    previous = None
    for n, (beat, action, speaker, line, owner) in enumerate(story['shots'], 1):
        panel, shot, event, scene = (f'{prefix}{n:03}' for prefix in ('P', 'C', 'EV', 'S'))
        start, end = story.get('flashback', (-2, -2))
        era = 'past' if start <= n <= end else 'cast'
        if n == end + 1:
            previous = generation['shots'][start - 2]
        before = {holder: previous['state_after'][holder] if previous else story['owner']}
        for name in actors:
            before[f'person.{name}.look'] = era + '.' + name
            before[f'person.{name}.voice'] = 'voice.' + name
        after = {**before, holder: owner}
        carry = {k: previous['id'] for k in before if previous and n != start}
        bridge = {'type': 'cut', 'description': beat} if previous else None
        doc['scenes'].append(dict(id=scene, order=n, purpose=beat, turn=action, next_obligation=beat,
                                  location=story['place'], cast=actors, entry_state=before, exit_state=after,
                                  bridge_from_previous=bridge))
        transition = {'ownership': 'next', 'bridge': beat} if n < len(story['shots']) else None
        doc['panels'].append(dict(id=panel, scene_id=scene, order=n, duration_s=5, shot_ids=[shot],
                                  coverage_ids=[event], entry_state=before, exit_state=after,
                                  transition_to_next=transition))
        doc['coverage'].append(dict(id=event, order=n, priority='must_show', source_refs=[story['id'] + '/' + shot],
                                    event=beat, visible_proof=action, before_state=before, after_state=after,
                                    scene_id=scene, panel_id=panel, shot_id=shot))
        lines = []
        if line:
            lines = [f'D{n:03}']
            doc['dialogue'].append(dict(id=lines[0], order=len(doc['dialogue']) + 1, speaker=speaker,
                                        text=line, coverage_id=event, shot_id=shot))
        keys, characters, definitions, retention = [], {}, [], []
        inputs = {'reference_images': [], 'reference_audios': [], 'reference_videos': []}
        for i, name in enumerate(actors, 1):
            key = era + '.' + name
            keys.append(key)
            characters[name] = dict(subject=i, picture=key, look=key, voice='voice.' + name)
            inputs['reference_images'].append({'path': key + '.png', 'kind': 'image'})
            definitions.append(f'<Subject {i}> is {name}, {story[era][name]} in <Picture {i}>.')
            retention.append(f'<Subject {i}>: fully_preserved - face and costume from <Picture {i}>.')
            action = re.sub(r'\b' + name + r'\b', f'<Subject {i}>', action)
        sound = story['sound']
        if speaker:
            subject = actors.index(speaker) + 1
            characters[speaker]['speaker'] = 'S1'
            verb = 'speaks offscreen' if '画外' in beat else 'says'
            if story['id'] == 'duet':
                verb = 'sings'
                key = f'song.{(n-1)*5}-{n*5}'
                keys.append(key)
                characters[speaker]['audio'] = key
                inputs['reference_audios'].append({'path': key + '.wav', 'kind': 'audio'})
                definitions.append(f'<Audio 1> is the song window for <Subject {subject}> (S1).')
                retention.append('<Audio 1>: fully_copy - use the exact song window.')
                sound = '<Audio 1> ' + sound
            action += f' During the shot <Subject {subject}> (S1) {verb} <d>[Chinese] {line}</d>'
        paths = {k: a['path'] for k, a in zip(keys, inputs['reference_images'] + inputs['reference_audios'], strict=True)}
        generation['panel_plans'].append(dict(panel_id=panel, operation='video.reference_to_video',
            visual_asset_policy='reference_assets', runtime_input_keys=keys, planning_only_asset_keys=[],
            h3_bindings={'characters': characters, 'paths': paths}, reason='Keep the cast and current looks.'))
        post = story.get('brand') and n == len(story['shots'])
        previous = dict(id=shot, order=n, scene_id=scene, panel_id=panel, coverage_ids=[event], dialogue_ids=lines,
                        critical_characters=actors, reference_keys=keys, actions=[beat], camera_moves=['fixed'],
                        purpose=beat, state_before=before, state_after=after, carry_from=carry,
                        text_strategy='post' if post else 'none', post_asset='brand-card' if post else None)
        if post:
            doc['brand_card'] = f"{story['brand']} · {story['price']}元"
        generation['shots'].append(previous)
        prompt = '\n'.join(['subject_definitions:', *definitions, 'summary: [reference generation] ' + story['place'],
                            'retention_analysis:', *retention, 'detailed_description: [Shot 1] Hand-drawn ink animation in '
                            + story['place'] + '. ' + action, 'overall_soundscape: ' + sound, 'non_diegetic_music: N/A'])
        snapshots[panel] = dict(node_id=panel, node_type='video', provider='comfy', model='h3', mode='r2v',
                                parameters={'duration': 5, 'aspect_ratio': '16:9'}, prompt=prompt, inputs=inputs)
    return json.loads(json.dumps(doc)), snapshots


@pytest.mark.parametrize('story', STORIES, ids=lambda s: s['id'])
def test_multi_stage(story):
    doc, snapshots = compile_story(story)
    assert not validate(doc)
    for panel, snapshot in snapshots.items():
        result = lint(snapshot, blueprint=doc, panel_id=panel)
        assert not result.findings, (panel, result.findings)
        assert not result.unverified, (panel, result.unverified)
    if story['id'] == 'notebook':
        assert doc['brand_card'] == '墨舟 · 89元'
    if story['id'] == 'clock':
        assert set(doc['generation']['shots'][9]['carry_from'].values()) == {'C004'}


@pytest.mark.parametrize('story', STORIES, ids=lambda s: s['id'])
def test_multi_stage_mutations(story):
    doc, snapshots = compile_story(story)
    bad = copy.deepcopy(doc)
    bad['generation']['shots'][-1]['state_before']['prop.' + story['prop'] + '.holder'] = 'wrong'
    assert any('CONT-VALUE' in item.message for item in validate(bad))
    first = snapshots['P001']
    if len(story['cast']) > 1:
        first['inputs']['reference_images'].reverse()
    else:
        first['inputs']['reference_images'].clear()
    assert any(f.code == 'PLAN-PICTURE' for f in lint(first, blueprint=doc, panel_id='P001').findings)
    if doc['dialogue']:
        first = compile_story(story)[1]['P001']
        first['prompt'] = first['prompt'].replace('(S1)', '(S2)')
        assert any(f.code == 'PLAN-SPEAKER' for f in lint(first, blueprint=doc, panel_id='P001').findings)


def test_duet_wrong_window():
    story = next(s for s in STORIES if s['id'] == 'duet')
    doc, snapshots = compile_story(story)
    second = snapshots['P002']
    assert second['inputs']['reference_audios'][0]['path'] == 'song.5-10.wav'
    second['inputs']['reference_audios'] = snapshots['P001']['inputs']['reference_audios']
    result = lint(second, blueprint=doc, panel_id='P002')
    assert [f.code for f in result.findings] == ['PLAN-AUDIO']


def check_brand_card(brief, delivery):
    final = delivery['generation']['shots'][-1]
    if final['text_strategy'] != 'post' or final['post_asset'] != 'brand-card':
        return 'missing-card'
    if delivery.get('brand_card') != f"{brief['brand']} · {brief['price']}元":
        return 'outdated-card'
    return None


def test_brand_price_revision():
    story = next(s for s in STORIES if s['id'] == 'notebook')
    previous, _ = compile_story(story)
    revised = {**story, 'price': 79}
    current, _ = compile_story(revised)
    assert check_brand_card(revised, current) is None
    current['brand_card'] = previous['brand_card']
    assert check_brand_card(revised, current) == 'outdated-card'
    current['generation']['shots'][-1]['post_asset'] = None
    assert check_brand_card(revised, current) == 'missing-card'


def test_return_from_flashback():
    story = next(s for s in STORIES if s['id'] == 'clock')
    doc, _ = compile_story(story)
    shot = doc['generation']['shots'][9]
    shot['carry_from']['person.An.look'] = 'C009'
    assert any('CONT-VALUE' in item.message for item in validate(doc))
