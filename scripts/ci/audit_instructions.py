from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
KEY = re.compile(r'(?:^|_)(?:prompt|instructions?|system_message|system|rubric|handoff|brief)$', re.I)


def registry(root: Path) -> list[dict[str, str]]:
    with (root / 'scripts/ci/instruction_rules.csv').open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def symbols(path: Path) -> set[str]:
    funcs = (ast.FunctionDef, ast.AsyncFunctionDef)
    tree = ast.parse(path.read_bytes())
    names = {node.name for node in tree.body if isinstance(node, funcs)}
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef):
            names.update(f'{cls.name}.{node.name}' for node in cls.body if isinstance(node, funcs))
    return names


def passed_tests(report: Path) -> set[str]:
    outcomes = defaultdict(list)
    for case in ET.parse(report).iter('testcase'):
        name = case.attrib['name'].split('[', 1)[0]
        key = f"{case.attrib['classname']}.{name}"
        outcomes[key].append(not any(item.tag in {'skipped', 'failure', 'error'} for item in case))
    return {key for key, results in outcomes.items() if all(results)}


def validate(root: Path, rows: list[dict[str, str]], passed: set[str] | None = None) -> list[str]:
    issues = [] if rows else ['empty registry']
    seen = set()
    cache = {}
    for row in rows:
        key = row['claim_id']
        if not key or key in seen:
            issues.append(f'{key}: missing or duplicate id')
        seen.add(key)
        source = (root / row['source']).resolve()
        if not source.is_relative_to(root) or not source.is_file():
            issues.append(f'{key}: invalid source')
        category = row['category']
        if (category, row['action']) not in {('M', 'enforce'), ('R', 'deduplicate'), ('J', 'retain')}:
            issues.append(f'{key}: invalid decision')
        if category == 'J':
            if not row['exceptions'].strip() or row['enforcement'] != 'human':
                issues.append(f'{key}: missing judgment rationale')
            continue
        if row['enforcement'] not in {'runtime', 'ci', 'lint'}:
            issues.append(f'{key}: invalid enforcement')
        for field in ('implementation', 'test'):
            file, _, symbol = row[field].partition('::')
            path = (root / file).resolve()
            if not path.is_relative_to(root) or not path.is_file() or path.suffix != '.py':
                issues.append(f'{key}: invalid {field} path')
                continue
            if path not in cache:
                cache[path] = symbols(path)
            if symbol not in cache[path]:
                issues.append(f'{key}: missing {field} {symbol}')
            if field == 'test':
                if not path.is_relative_to(root / 'tests') or not symbol.split('.')[-1].startswith('test_'):
                    issues.append(f'{key}: invalid test')
                target = '.'.join((*path.relative_to(root).with_suffix('').parts, symbol))
                if passed is not None and target not in passed:
                    issues.append(f'{key}: missing or unsuccessful test {target}')
    return issues


def prose(name: str) -> bool:
    return name.endswith(('.md', '.mdc', '.cursorrules', '/meta.yaml', '/openai.yaml', '/style.yaml')) or (
        name.endswith('.txt') and 'licenses/' not in name and 'requirements' not in name
    )


def metrics(root: Path, paths: list[str], revision: str | None = None) -> dict[str, int]:
    result = dict(root_bytes=0, shared_bytes=0, index_bytes=0, prose_bytes=0)
    for name in paths:
        if not prose(name) or name == 'THIRD_PARTY_NOTICES.md':
            continue
        if revision:
            raw = subprocess.check_output(['git', 'show', f'{revision}:{name}'], cwd=root)
        else:
            raw = (root / name).read_bytes()
        raw = raw.replace(b'\r\n', b'\n')
        result['prose_bytes'] += len(raw)
        if name == 'AGENTS.md':
            result['root_bytes'] = len(raw)
        if name == 'guides/ai-system-prompt.md':
            result['shared_bytes'] = len(raw)
        if re.fullmatch(r'\.agents/skills/[^/]+/SKILL.md', name):
            header = yaml.safe_load(raw.decode('utf-8-sig').split('---', 2)[1])
            result['index_bytes'] += len((header['name'] + header['description']).encode())
    return result


def embedded(name: str, raw: bytes):
    if name.endswith('.json'):
        stack = [('', json.loads(raw))]
        while stack:
            key, value = stack.pop()
            if isinstance(value, dict | list):
                items = value.items() if isinstance(value, dict) else enumerate(value)
                stack.extend((f'{key}.{k}'.lstrip('.'), v) for k, v in items)
            elif isinstance(value, str) and value.strip() and KEY.search(key.split('.')[-1]):
                yield name, '', key, False, len(value.encode())
    if not name.endswith('.py'):
        return
    for node in ast.walk(ast.parse(raw)):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and any(
            isinstance(d, ast.Call) and ast.unparse(d.func) == 'mcp.tool' for d in node.decorator_list
        ):
            yield name, node.lineno, node.name, False, len((ast.get_docstring(node) or '').encode())
        pairs = []
        if isinstance(node, ast.keyword):
            pairs = [(node.arg, node.value)]
        elif isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            pairs = [(t.id, node.value) for t in targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.Dict):
            pairs = [(k.value, v) for k, v in zip(node.keys, node.values, strict=True) if isinstance(k, ast.Constant)]
        for key, value in pairs:
            if not isinstance(key, str) or not KEY.search(key) or value is None:
                continue
            literal = isinstance(value, ast.Constant) and isinstance(value.value, str)
            text = value.value if literal else ast.unparse(value)
            if text.strip():
                yield name, value.lineno, key, not literal, len(text.encode())


def normalized_text(line: str) -> str:
    return re.sub(r'\s+', '', line).casefold()


def similarity(text: str, other: str) -> float:
    if abs(len(text) - len(other)) > len(text) // 4:
        return 0.0
    return SequenceMatcher(None, text, other, autojunk=False).ratio()


MIN_LENGTH = 60
MIN_SIMILARITY = 0.86


def export(root: Path, paths: list[str], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    inventory, sources, similar = [], [], []
    buckets = defaultdict(list)
    for name in sorted(paths):
        if name.startswith('tests/'):
            continue
        if not (prose(name) or name.startswith(('.agents/', '.cursor/', '.codex/')) or name in {'NOTICE', 'LICENSE'}
                or name.endswith(('.py', '.json'))):
            continue
        raw = (root / name).read_bytes()
        if name.endswith(('.py', '.json')):
            sources.extend(embedded(name, raw))
        if prose(name) or name.startswith(('.agents/', '.cursor/', '.codex/')) or name in {'NOTICE', 'LICENSE'}:
            inventory.append((name, len(raw), hashlib.sha256(raw).hexdigest()))
        if not name.endswith(('.md', '.mdc')):
            continue
        for n, line in enumerate(raw.decode('utf-8-sig').splitlines(), 1):
            text = normalized_text(line)
            if len(text) < MIN_LENGTH:
                continue
            location = f'{name}:{n}'
            for other, previous in buckets[text[:12]]:
                ratio = similarity(text, other)
                if ratio >= MIN_SIMILARITY:
                    similar.append((previous, location, round(ratio, 3)))
                    break
            buckets[text[:12]].append((text, location))
    for file, header, data in [('inventory', 'path bytes sha256', inventory),
                               ('embedded', 'path line key dynamic bytes', sources),
                               ('similar', 'first second similarity', similar)]:
        with (output / f'{file}.csv').open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(header.split())
            writer.writerows(data)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path)
    parser.add_argument('--junit', type=Path)
    parser.add_argument('--base')
    args = parser.parse_args()
    rows = registry(ROOT)
    issues = validate(ROOT, rows, passed_tests(args.junit) if args.junit else None)
    paths = subprocess.check_output(['git', 'ls-files', '-coz', '--exclude-standard'], cwd=ROOT).decode().split('\0')
    paths = [p for p in paths if (ROOT / p).is_file()]
    current = metrics(ROOT, paths)
    print(json.dumps({'rules': len(rows), **current}))
    if args.base:
        revision = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options', f'{args.base}^{{commit}}'], cwd=ROOT).decode().strip()
        previous = subprocess.check_output(['git', 'ls-tree', '-rz', '--name-only', revision], cwd=ROOT).decode().split('\0')
        changed = set(subprocess.check_output(['git', 'diff', '--name-only', '-z', revision], cwd=ROOT).decode().split('\0'))
        changed.update(set(previous) ^ set(paths))
        before = metrics(ROOT, sorted(changed.intersection(previous)), revision)
        after = metrics(ROOT, sorted(changed.intersection(paths)))
        print('delta', json.dumps({k: after[k] - before[k] for k in after}))
    if args.output:
        export(ROOT, paths, args.output)
    for issue in issues:
        print(issue)
    return int(bool(issues))


if __name__ == '__main__':
    raise SystemExit(main())
