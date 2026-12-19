from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('checks', ROOT / 'scripts/ci/check.py')
assert SPEC and SPEC.loader
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


@pytest.mark.parametrize('change', ['delete', 'enforcement', 'test', 'action'])
def test_change_decision_is_bound_to_exact_transition(change):
    base = CHECK.snapshot(None)
    key = 'claim_id/canvas.continuation'
    current = {**base, key: dict(base[key])}
    if change == 'delete':
        del current[key]
    else:
        current[key][change] = 'other'
    token, = CHECK.compare(base, current, {})
    assert CHECK.compare(base, current, {token: {'reason': ' '}}) == [token]
    decisions = {token: {'reason': 'superseded by explicit behavior'}}
    assert not CHECK.compare(base, current, decisions)
    assert CHECK.compare(base, {**base, key: {**base[key], 'test': 'another'}}, decisions)
    assert not CHECK.compare(base, {**base, key: {**base[key], 'implementation': 'new'}}, {})


def test_scenario_change_requires_review():
    base = CHECK.snapshot(None)
    key = 'case_id/story.cause'
    assert CHECK.compare(base, {**base, key: {**base[key], 'required': 'different'}}, {})
    with pytest.raises(ValueError):
        CHECK.table('id,x\na,1\na,2', 'id')


def review(folder, *args, root=ROOT):
    return subprocess.run([sys.executable, str(root / 'scripts/ci/review.py'), str(folder), *args],
                          cwd=folder.parent, capture_output=True, text=True, check=False)


def test_blind_review_keeps_regression_visible(tmp_path):
    first, second = tmp_path / 'old.json', tmp_path / 'new.json'
    folder = tmp_path / 'batch'
    ids = ['story.cause', 'mv.offset', 'story.axis']
    first.write_text(json.dumps(dict.fromkeys(ids, 'before')))
    second.write_text('{}')
    assert review(folder, '--prepare', first, second).returncode == 2
    second.write_text(json.dumps(dict.fromkeys(ids, 'after')))
    assert review(folder, '--prepare', first, second).returncode == 2
    prepared = review(folder, '--prepare', first, second, '--subset')
    assert prepared.returncode == 0
    seal = prepared.stdout.strip()
    assert review(folder, '--prepare', first, second, '--subset').returncode == 2
    assert review(folder, '--seal', seal).returncode == 2
    sheet = folder / 'review.json'
    data = json.loads(sheet.read_text())
    key = tmp_path / 'batch.key.json'
    labels = json.loads(key.read_text())['candidate']
    pairs = json.loads((folder / 'pairs.json').read_bytes())
    for name, pair in pairs.items():
        assert list(pair)[-2:] == ['A', 'B']
        assert pair[labels[name]] == 'after'
    assert sorted(p.name for p in folder.iterdir()) == ['pairs.json', 'review.json']
    for name, row in data['reviews'].items():
        row.update(A='pass', B='pass', preference='tie', evidence='actions checked')
    sheet.write_text(json.dumps(data))
    assert review(folder).returncode == 2
    assert review(folder, '--seal', seal).returncode == 0
    data['reviews'][ids[0]]['preference'] = labels[ids[0]]
    data['reviews'][ids[1]][labels[ids[1]]] = 'fail'
    data['reviews'][ids[2]]['preference'] = 'unknown'
    sheet.write_text(json.dumps(data))
    result = review(folder, '--seal', seal)
    assert result.returncode == 1
    report = json.loads(result.stdout)
    assert report['improved'] == ids[:1]
    assert report['regressed'] == ids[1:2]
    assert report['uncertain'] == ids[2:]
    cases = CHECK.table((ROOT / CHECK.CASES).read_text('utf-8-sig'), 'case_id')
    assert report['scope'] == 'subset' and report['missing'] == sorted(cases.keys() - set(ids))
    original = key.read_bytes()
    changed = json.loads(original)
    changed['candidate'][ids[0]] = 'B' if labels[ids[0]] == 'A' else 'A'
    key.write_text(json.dumps(changed))
    assert review(folder, '--seal', seal).returncode == 2
    key.write_bytes(original)
    (folder / 'pairs.json').write_text('{}')
    assert review(folder, '--seal', seal).returncode == 2


def test_fixed_history_replay(tmp_path):
    history = ROOT / 'docs/agents/skill-entry-2026-12-18/evidence.json'
    archive = json.loads(history.read_bytes())
    rows = archive['rows']
    suite = tmp_path / CHECK.CASES
    suite.parent.mkdir(parents=True)
    for script in ('check.py', 'review.py'):
        shutil.copyfile(ROOT / 'scripts/ci' / script, suite.parent / script)
    fields = ('prompt', 'required', 'forbidden', 'flexible')
    with suite.open('w', encoding='utf8', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(('case_id', *fields))
        for row in rows:
            writer.writerow((row['id'], *(row[k] for k in fields)))
    for side in ('old', 'new'):
        (tmp_path / side).write_text(json.dumps({r['id']: r[side] for r in rows}))
    folder = tmp_path / 'blind'
    prepared = review(folder, '--prepare', tmp_path / 'old', tmp_path / 'new', root=tmp_path)
    assert prepared.returncode == 0, prepared.stderr
    labels = json.loads((tmp_path / 'blind.key.json').read_bytes())['candidate']
    pairs = json.loads((folder / 'pairs.json').read_bytes())
    assert all(list(pair)[-2:] == ['A', 'B'] for pair in pairs.values())
    sheet = folder / 'review.json'
    data = json.loads(sheet.read_bytes())
    for row in rows:
        verdict = row['review'].copy()
        if labels[row['id']] != row['candidate']:
            pair = pairs[row['id']]
            pair['A'], pair['B'] = pair['B'], pair['A']
            verdict['A'], verdict['B'] = verdict['B'], verdict['A']
            pref = verdict['preference']
            verdict['preference'] = {'A': 'B', 'B': 'A'}.get(pref, pref)
        data['reviews'][row['id']] = verdict
    sheet.write_text(json.dumps(data))
    assert hashlib.sha256(json.dumps(pairs, sort_keys=True).encode()).hexdigest() == archive['batchDigest']
    result = review(folder, '--seal', prepared.stdout.strip(), root=tmp_path)
    assert result.returncode == 0, (result.stdout, result.stderr)
    report = json.loads(result.stdout)
    assert report['scope'] == 'full' and not report['missing']
    assert report['passed'] == {'baseline': 19, 'candidate': 20}
    assert len(report['improved']) == 1 and len(report['unchanged']) == 19


@pytest.mark.parametrize('key', ['case_id/story.cause', 'claim_id/canvas.review'])
def test_criteria_approval_is_external_and_specific(key):
    base = CHECK.snapshot(None)
    CHECK.protect_criteria(base, base, None)
    current = {**base, key: dict(base[key])}
    field = 'required' if key.startswith('case_id/') else 'test'
    current[key][field] = 'changed'
    with pytest.raises(ValueError) as rejection:
        CHECK.protect_criteria(base, current, None)
    approval = str(rejection.value).split()[-1]
    CHECK.protect_criteria(base, current, approval)
    current[key][field] = 'different'
    with pytest.raises(ValueError):
        CHECK.protect_criteria(base, current, approval)
    del current[key]
    with pytest.raises(ValueError):
        CHECK.protect_criteria(base, current, approval)
