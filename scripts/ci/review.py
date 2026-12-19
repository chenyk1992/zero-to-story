from __future__ import annotations

import argparse
import hashlib
import json
import secrets
from pathlib import Path

from check import CASES, ROOT, table


def read(path):
    def unique(items):
        data = dict(items)
        if len(data) != len(items):
            raise ValueError(f'duplicate key in {path}')
        return data
    return json.loads(path.read_text('utf-8-sig'), object_pairs_hook=unique)


def write(path, data):
    with path.open('x', encoding='utf-8') as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def receipt(folder):
    return folder.with_name(folder.name + '.key.json')


def prepare(old, new, folder, subset):
    cases = table((ROOT / CASES).read_text('utf-8-sig'), 'case_id')
    if not old or old.keys() != new.keys() or not old.keys() <= cases.keys():
        raise ValueError('expected matching nonempty case IDs from creative_cases.csv')
    if not subset and old.keys() != cases.keys():
        raise ValueError('full review requires every fixed case; use --subset for diagnostics')
    pairs, labels, review = {}, {}, {}
    for name in sorted(old):
        if not all(isinstance(s, str) and s.strip() for s in (old[name], new[name])):
            raise ValueError(f'{name}: missing text')
        labels[name] = secrets.choice('AB')
        first, second = (new, old) if labels[name] == 'A' else (old, new)
        pairs[name] = {**cases[name], 'A': first[name], 'B': second[name]}
        review[name] = {'A': '', 'B': '', 'preference': '', 'evidence': ''}
    folder.mkdir(parents=True, exist_ok=False)
    digest = fingerprint(pairs)
    key = {'candidate': labels, 'digest': digest, 'suite': fingerprint(cases), 'subset': subset,
           'baseline': fingerprint(old), 'candidate_digest': fingerprint(new)}
    write(receipt(folder), key)
    write(folder / 'pairs.json', pairs)
    write(folder / 'review.json', {'digest': digest, 'reviews': review})
    return fingerprint(key)


def evaluate(folder, seal):
    key = read(receipt(folder))
    cases = table((ROOT / CASES).read_text('utf-8-sig'), 'case_id')
    if fingerprint(key) != seal or fingerprint(cases) != key['suite']:
        raise ValueError('review receipt or fixed criteria changed')
    pairs, sheet = (read(folder / name) for name in ('pairs.json', 'review.json'))
    if not pairs or fingerprint(pairs) != key['digest'] or key['digest'] != sheet['digest']:
        raise ValueError('mismatched review batch')
    if pairs.keys() != key['candidate'].keys() or pairs.keys() != sheet['reviews'].keys():
        raise ValueError('incomplete review')
    results = {k: [] for k in ('improved', 'unchanged', 'regressed', 'both_failed', 'uncertain')}
    counts = {'baseline': 0, 'candidate': 0}
    for name in sorted(pairs):
        row = sheet['reviews'][name]
        candidate = key['candidate'][name]
        previous = {'A': 'B', 'B': 'A'}[candidate]
        scores = row[previous], row[candidate]
        counts['baseline'] += scores[0] == 'pass'
        counts['candidate'] += scores[1] == 'pass'
        if not set(scores) <= {'pass', 'fail', 'unknown'} or not row['evidence'].strip():
            raise ValueError(f'{name}: missing judgment or evidence')
        pref = row['preference']
        if pref not in ('A', 'B', 'tie', 'unknown'):
            raise ValueError(f'{name}: missing preference')
        if pairs[name]['A'] == pairs[name]['B'] and (scores[0] != scores[1] or pref in ('A', 'B')):
            raise ValueError(f'{name}: inconsistent review of identical outputs')
        if 'unknown' in scores:
            result = 'uncertain'
        elif scores == ('fail', 'fail'):
            result = 'both_failed'
        elif scores[0] != scores[1]:
            result = 'improved' if scores[1] == 'pass' else 'regressed'
        else:
            result = {previous: 'regressed', candidate: 'improved', 'tie': 'unchanged', 'unknown': 'uncertain'}[pref]
        results[result].append(name)
    return {**results, 'passed': counts, 'scope': 'subset' if key['subset'] else 'full',
            'missing': sorted(cases.keys() - pairs.keys()), 'total': len(pairs), 'seal': seal}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('--prepare', nargs=2, type=Path, metavar=('BASELINE', 'CANDIDATE'))
    parser.add_argument('--subset', action='store_true')
    parser.add_argument('--seal')
    args = parser.parse_args()
    try:
        if args.prepare:
            if args.seal:
                parser.error('--seal is only for scoring')
            print(prepare(read(args.prepare[0]), read(args.prepare[1]), args.folder, args.subset))
            return 0
        if not args.seal or args.subset:
            parser.error('scoring requires the original --seal and no --subset')
        results = evaluate(args.folder, args.seal)
        print(json.dumps(results, indent=2))
        return int(any(results[k] for k in ('regressed', 'both_failed', 'uncertain')))
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
