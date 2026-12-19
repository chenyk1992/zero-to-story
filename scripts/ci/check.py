from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = sys.executable
RULES = 'scripts/ci/instruction_rules.csv'
CASES = 'scripts/ci/creative_cases.csv'
DECISIONS = 'scripts/ci/changes.csv'


def git(*args: str) -> str:
    return subprocess.check_output(['git', *args], cwd=ROOT).decode('utf-8-sig')


def table(text: str, key: str) -> dict[str, dict[str, str]]:
    rows = {}
    for row in csv.DictReader(io.StringIO(text), strict=True):
        name = row[key]
        if not name or name in rows or None in row or None in row.values():
            raise ValueError(f'invalid or duplicate {key}: {name}')
        rows[name] = row
    return rows


def snapshot(revision: str | None) -> dict[str, dict[str, str]]:
    result = {}
    for path, key in [(RULES, 'claim_id'), (CASES, 'case_id')]:
        if revision and not git('ls-tree', revision, '--', path):
            continue
        text = git('show', f'{revision}:{path}') if revision else (ROOT / path).read_text('utf-8-sig')
        rows = table(text, key)
        if not rows:
            raise ValueError(f'empty {path}')
        for name, row in rows.items():
            if path == CASES and not all(row[k].strip() for k in ('prompt', 'required', 'forbidden', 'flexible')):
                raise ValueError(f'incomplete case {name}')
            result[f'{key}/{name}'] = row
    return result


def criteria_changes(before, after):
    for key, old in before.items():
        new = after.get(key)
        fields = ('category', 'action', 'test', 'enforcement', 'exceptions') if 'claim_id' in old else tuple(old)
        diff = {k: [old[k], new.get(k)] for k in fields if old[k] != new.get(k)} if new else {'removed': old}
        if diff:
            yield key, old, new, diff


def compare(before, after, decisions) -> list[str]:
    missing = []
    for key, old, new, diff in criteria_changes(before, after):
        data = json.dumps([key, old, new], sort_keys=True).encode()
        token = hashlib.sha256(data).hexdigest()[:16]
        reason = decisions.get(token, {}).get('reason', '').strip()
        print(json.dumps({'change': token, 'id': key, 'diff': diff, 'reason': reason}, ensure_ascii=False))
        if not reason:
            missing.append(token)
    return missing


def protect_criteria(before, after, approval):
    changes = {key: [old, new] for key, old, new, _ in criteria_changes(before, after)}
    if changes:
        digest = hashlib.sha256(json.dumps(changes, sort_keys=True).encode()).hexdigest()
        if approval != digest:
            raise ValueError(f'Existing acceptance criteria changed. Required independent approval: {digest}')


def run(*cmd: str, cwd=ROOT) -> None:
    print('+', *cmd, flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def check(mode: str, base: str | None, temp: Path) -> None:
    if mode == 'site':
        run(PY, '-m', 'mkdocs', 'build', '--strict', '--site-dir', str(temp / 'site'))
        return
    if mode in ('quick', 'full'):
        forbidden = git('ls-files', '--', 'workspace', '.short-drama', 'db')
        skills = git('ls-files', '--', 'SKILL.md', '*/SKILL.md').splitlines()
        misplaced = [p for p in skills if not re.fullmatch(r'\.agents/skills/[^/]+/SKILL\.md', p)]
        if forbidden or misplaced:
            raise ValueError(f'tracked outputs: {forbidden}, misplaced skills: {misplaced}')
        current = snapshot(None)
        previous = snapshot(base) if base else {}
        decisions = table((ROOT / DECISIONS).read_text('utf-8-sig'), 'change')
        print(f'baseline={base} added={len(current.keys() - previous.keys())} total={len(current)}')
        if compare(previous, current, decisions):
            raise ValueError(f'Unexplained changes. Record change,reason in {DECISIONS}')
        protect_criteria(previous, current, os.getenv('APPROVED_CRITERIA_SHA256'))
        run(PY, '-m', 'ruff', 'check', 'src', 'tests', 'scripts/ci', 'scripts/tools/build_tts_snapshot.py',
            'scripts/tools/list_h3_models.py', '.agents/skills/zero-to-story/scripts/validate_creative_blueprint.py')
        run(PY, '-m', 'ruff', 'check', 'src', '--select', 'DTZ003,DTZ005,DTZ006')
        run(PY, 'scripts/ci/validate_ai_config.py')
        if mode == 'full':
            run(PY, '-m', 'pyright')
            for tool in ('ffmpeg', 'ffprobe'):
                if not shutil.which(tool):
                    raise ValueError(f'missing {tool}')
    if mode in ('frontend', 'full'):
        npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
        if not npm:
            raise ValueError('missing npm')
        run(npm, 'test', '--', '--run', cwd=ROOT / 'web/canvas')
        run(npm, 'run', 'build', cwd=ROOT / 'web/canvas')
        if mode == 'frontend':
            return
    report = temp / 'tests.xml'
    if mode == 'quick':
        run(PY, 'scripts/ci/audit_instructions.py')
        suites = {'tests/canvas/test_continuity_check.py', 'tests/skills/test_production_stories.py',
                  'tests/ci/test_instruction_audit.py', 'tests/ci/test_regression.py'}
        registered = {row['test'] for row in current.values() if row.get('test')}
        targets = sorted(suites | {test for test in registered if test.split('::')[0] not in suites})
    else:
        targets = ['tests' if mode == 'full' else f'tests/{mode}']
    run(PY, '-m', 'pytest', *targets, '-q', '--tb=short', '--junitxml', str(report))
    if mode in ('quick', 'full'):
        run(PY, 'scripts/ci/audit_instructions.py', '--junit', str(report), *(['--base', base] if base else []))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['quick', 'full', 'canvas', 'skills', 'frontend', 'site'])
    parser.add_argument('--base', default='HEAD')
    args = parser.parse_args()
    try:
        base = args.base
        if base == '0' * 40:
            base = git('merge-base', 'HEAD', f'origin/{os.environ["DEFAULT_BRANCH"]}').strip()
        base = git('rev-parse', '--verify', '--end-of-options', f'{base}^{{commit}}').strip()
        with tempfile.TemporaryDirectory(dir=os.getenv('PI_SCRATCH_DIR')) as folder:
            check(args.mode, base, Path(folder))
    except subprocess.CalledProcessError as exc:
        return exc.returncode
    except (ValueError, OSError, KeyError, csv.Error) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
