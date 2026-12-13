from __future__ import annotations

import csv
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('instruction_audit', ROOT / 'scripts/ci/audit_instructions.py')
assert SPEC and SPEC.loader
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def test_registered_evidence_resolves_in_repository() -> None:
    rows = AUDIT.registry(ROOT)
    assert rows and not AUDIT.validate(ROOT, rows)


@pytest.mark.parametrize('field,bad', [
    ('implementation', 'src/app.py::deleted'), ('test', 'tests/test_app.py::test_deleted'),
    ('test', 'src/app.py::run'), ('test', 'tests/test_app.py::test_nested'),
    ('test', ''), ('source', '../missing.md'), ('action', 'ignore'), ('category', 'guess'),
])
def test_invalid_evidence_is_reported(tmp_path: Path, field: str, bad: str) -> None:
    (tmp_path / 'tests').mkdir()
    (tmp_path / 'src').mkdir()
    (tmp_path / 'guide.md').write_text('Guide')
    (tmp_path / 'src/app.py').write_text('class App:\n    def run(self): pass\n')
    (tmp_path / 'tests/test_app.py').write_text('def test_run():\n    def test_nested(): pass\n')
    row = dict(claim_id='app.run', category='M', source='guide.md', action='enforce',
               implementation='src/app.py::App.run', test='tests/test_app.py::test_run',
               enforcement='runtime', exceptions='')
    assert not AUDIT.validate(tmp_path, [row])
    assert AUDIT.validate(tmp_path, [{**row, field: bad}])
    assert AUDIT.validate(tmp_path, [row, row])
    assert AUDIT.validate(tmp_path, [{**row, 'action': 'retain', 'category': 'J'}])


def test_context_counts_exclude_bodies_and_preserve_nested_instructions(tmp_path: Path) -> None:
    skill = tmp_path / '.agents/skills/demo/SKILL.md'
    skill.parent.mkdir(parents=True)
    skill.write_text('---\nname: demo\ndescription: |\n  Useful\n  skill\n---\nBody', encoding='utf8')
    paths = [skill.relative_to(tmp_path).as_posix()]
    before = AUDIT.metrics(tmp_path, paths)
    skill.write_text(skill.read_text() + ' longer body')
    after = AUDIT.metrics(tmp_path, paths)
    assert before['index_bytes'] == after['index_bytes'] > 0
    assert before['prose_bytes'] < after['prose_bytes']
    payload = tmp_path / 'agent.json'
    payload.write_text('{"tools":[{"handoff":"fix"}],"prompt":"","value":"ignored"}')
    code = tmp_path / 'agent.py'
    code.write_text('def request(name):\n    return dict(instructions=f"Name {name}")\n')
    AUDIT.export(tmp_path, [*paths, 'agent.json', 'agent.py'], tmp_path / 'out')
    with (tmp_path / 'out/embedded.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    assert {r['key'] for r in rows} == {'tools.0.handoff', 'instructions'}
    assert any(r['dynamic'] == 'True' for r in rows)


def test_skipped_parameter_invalidates_registered_case(tmp_path: Path) -> None:
    report = tmp_path / 'results.xml'
    report.write_text('<testsuite><testcase classname="tests.app" name="test_run[a]"/>'
                      '<testcase classname="tests.app" name="test_run[b]"><skipped/></testcase>'
                      '<testcase classname="tests.app" name="test_ok"/></testsuite>')
    assert AUDIT.passed_tests(report) == {'tests.app.test_ok'}
    assert any('unsuccessful' in issue for issue in AUDIT.validate(ROOT, AUDIT.registry(ROOT), set()))
