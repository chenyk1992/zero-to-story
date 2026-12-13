"""GPT-6 适配变更说明：校验真实 YAML 与项目指令链接，不模拟模型行为。"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

if __package__:
    from . import audit_instructions as audit
else:
    import audit_instructions as audit

LINK = re.compile(r"!?\[[^\]\n]*\]\((?:<([^>\n]+)>|([^\s)]+))(?:\s+\"[^\"\n]*\")?\)")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
ALLOWED_FIELDS = {"name", "description", "license", "allowed-tools", "metadata"}


def prose_lines(text: str) -> list[tuple[int, str]]:
    """Exclude fenced examples, whose sample paths are not live file references."""
    result: list[tuple[int, str]] = []
    marker = ""
    for number, line in enumerate(text.splitlines(), 1):
        fence = FENCE.match(line)
        if fence:
            candidate = fence.group(1)
            if not marker:
                marker = candidate
            elif candidate[0] == marker[0] and len(candidate) >= len(marker) and not fence.group(2).strip():
                marker = ""
            continue
        if not marker:
            result.append((number, line))
    return result


def check_skill(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", text, re.DOTALL)
    if not match:
        return [f"{path}: SKILL.md must start with YAML frontmatter"]
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as error:
        return [f"{path}: invalid YAML: {error}"]
    if not isinstance(data, dict):
        return [f"{path}: frontmatter must be a mapping"]
    issues = []
    if set(data) - ALLOWED_FIELDS:
        issues.append(f"{path}: unsupported frontmatter fields: {set(data) - ALLOWED_FIELDS}")
    name = data.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
        issues.append(f"{path}: invalid or missing skill name")
    elif name != path.parent.name:
        issues.append(f"{path}: name must match its directory")
    description = data.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        issues.append(f"{path}: description must be a nonempty string of at most 1024 characters")
    return issues


def markdown_anchors(path: Path) -> set[str]:
    anchors: set[str] = set()
    for _, line in prose_lines(path.read_text(encoding="utf-8-sig")):
        heading = re.match(r"^ {0,3}#{1,6}\s+(.+)", line)
        if not heading:
            continue
        title = re.sub(r"\s+#+$", "", heading[1].strip())
        explicit = re.search(r"\{:\s*#([\w-]+)\s*\}", title)
        if explicit:
            anchors.add(explicit[1])
            title = (title[: explicit.start()] + title[explicit.end():]).strip()
        title = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", title)
        slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        key = slug
        suffix = 0
        while key in anchors:
            suffix += 1
            key = f"{slug}-{suffix}"
        anchors.add(key)
    return anchors


def check_links(path: Path, *, root: Path | None = None) -> tuple[int, list[str]]:
    headings: dict[Path, set[str]] = {}
    checked = 0
    issues = []
    for number, line in prose_lines(path.read_text(encoding="utf-8")):
        for match in LINK.finditer(line):
            target = match.group(1) or match.group(2)
            repo_link = REPO_LINK.fullmatch(target)
            if repo_link:
                checked += 1
                dest = root / unquote(repo_link.group(1)) if root else None
                if dest is None or not dest.exists():
                    issues.append(f"{path}:{number}: missing repository target: {target}")
                elif repo_link.group(2) and dest.suffix.lower() == ".md":
                    headings.setdefault(dest, markdown_anchors(dest))
                    if unquote(repo_link.group(2)) not in headings[dest]:
                        issues.append(f"{path}:{number}: missing heading: {target}")
                continue
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not (parsed.path or parsed.fragment):
                continue
            checked += 1
            dest = (path.parent / unquote(parsed.path)).resolve() if parsed.path else path.resolve()
            if root and dest.is_relative_to(root / "docs") and not dest.is_relative_to(root / "docs/agents"):
                issues.append(f"{path}:{number}: local-only documentation: {target}")
            elif not dest.exists():
                issues.append(f"{path}:{number}: missing local target: {target}")
            elif parsed.fragment and dest.is_file() and dest.suffix.lower() in {".md", ".mdc"}:
                if dest not in headings:
                    headings[dest] = markdown_anchors(dest)
                if unquote(parsed.fragment) not in headings[dest]:
                    issues.append(f"{path}:{number}: missing heading: {target}")
    return checked, issues


REPO_LINK = re.compile(r"https://github\.com/chenyk1992/zero-to-story/(?:blob|tree)/main/([^#]+)(?:#(.+))?")


def check_site(root: Path) -> list[str]:
    config = root / "mkdocs.yml"
    if not config.is_file():
        return [f"{config}: missing site configuration"]
    data = yaml.safe_load(config.read_text(encoding="utf-8"))
    docs = root / data["docs_dir"]
    pages = {p.relative_to(docs).as_posix() for p in docs.rglob("*.md")}

    def listed(node: object) -> set[str]:
        if isinstance(node, dict):
            return set().union(*(listed(v) for v in node.values()))
        if isinstance(node, list):
            return set().union(*(listed(v) for v in node)) if node else set()
        return {str(node)}

    entries = listed(data.get("nav", []))
    issues = [f"{config}: navigation target missing: {e}" for e in sorted(entries - pages)]
    issues += [f"{docs / p}: site page not in navigation" for p in sorted(pages - entries)]
    for page in sorted(pages):
        _, errors = check_links(docs / page, root=root)
        issues.extend(errors)
    return issues


LAYER_ORDER = {
    "contracts": 0,
    "runtime": 0,
    "io": 0,
    "comfy": 1,
    "media": 1,
    "aistudio": 1,
    "codex_cli": 1,
    "canvas": 2,
}


def package_imports(tree: ast.Module, package: str) -> set[str]:
    """Resolve absolute and relative imports to lfo subpackage names."""
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            parts = (node.module or "").split(".")
            if node.level:
                base = package.split(".")
                parts = base[: len(base) - node.level + 1] + parts
        elif isinstance(node, ast.Import):
            parts = []
            for alias in node.names:
                found.update(alias.name.split(".")[:2])
            continue
        else:
            continue
        if len(parts) >= 2 and parts[0] == "lfo":
            found.add(parts[1])
    return found


def check_layering(directory: Path, layers: dict[str, int] | None = None) -> list[str]:
    layers = LAYER_ORDER if layers is None else layers
    issues: list[str] = []
    edges: dict[str, set[tuple[Path, int]]] = {}
    for path in sorted(directory.rglob("*.py")):
        parts = path.relative_to(directory).parts
        if len(parts) < 2:
            continue
        package = parts[0]
        if package not in layers:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        relative = ".".join(("lfo",) + parts[:-1])
        for target in package_imports(tree, relative):
            if target not in layers:
                continue
            if target == package:
                continue
            edges.setdefault(f"{package}->{target}", set()).add(
                (path, 0)
            )
            if layers[target] > layers[package]:
                issues.append(f"{path}: layer {package} must not import layer {target}")
    for edge in sorted(edges):
        left, right = edge.split("->")
        if f"{right}->{left}" in edges and left < right:
            issues.append(f"layer cycle: {left} <-> {right}")
    return sorted(set(issues))


def capability_path_lines(tree: ast.Module) -> list[int]:
    constants = {
        target.id: node.value.value
        for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.AnnAssign))
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Name)
    }

    def literal(node: ast.AST) -> str:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            return constants.get(node.id, "?")
        if isinstance(node, ast.JoinedStr):
            return "".join(literal(part) for part in node.values)
        if isinstance(node, ast.FormattedValue):
            return literal(node.value)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return literal(node.left) + literal(node.right)
        return "?"

    return sorted({
        node.lineno for node in ast.walk(tree)
        if isinstance(node, (ast.Constant, ast.BinOp, ast.JoinedStr))
        and re.search(r"(?:^|[/\\*])capability\.json$", literal(node), re.I)
    })


def check_modules(directory: Path) -> list[str]:
    issues = []
    for path in directory.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        if not any(
            isinstance(node, ast.ImportFrom) and node.module == "__future__"
            and any(alias.name == "annotations" for alias in node.names)
            for node in tree.body
        ):
            issues.append(f"{path}: missing future annotations")
        if path != directory / "contracts/capabilities.py":
            for line in capability_path_lines(tree):
                issues.append(f"{path}:{line}: resolve capability.json via lfo.contracts.capabilities")
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                continue
            if any(name.split(".")[0] in {"src", "tests"} for name in names):
                issues.append(f"{path}:{node.lineno}: import via lfo")
    return issues


def check_catalog(skills: Path) -> list[str]:
    issues = []
    seen: dict[str, Path] = {}
    for home in sorted(skills.glob("*-executor")):
        if home.is_dir() and not (home / "capability.json").is_file():
            issues.append(f"{home}: missing capability.json")
    paths = sorted(skills.glob("*/capability.json")) + sorted(skills.glob("*/references/capabilities/*.json"))
    for path in paths:
        home = skills / path.relative_to(skills).parts[0]
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            issues.append(f"{path}: {exc}")
            continue
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
            issues.append(f"{path}: missing capability id")
            continue
        key = item["id"]
        if key in seen:
            issues.append(f"{path}: duplicate capability {key} in {seen[key]}")
        seen[key] = path
        if not (home / "SKILL.md").is_file():
            issues.append(f"{home}: missing SKILL.md")
        if item.get("execution") == "script":
            entry = item.get("entrypoint")
            if not isinstance(entry, str) or Path(entry).is_absolute() or not (
                (home / entry).resolve().is_relative_to(home.resolve()) and (home / entry).is_file()
            ):
                issues.append(f"{path}: invalid script entrypoint")
        elif item.get("execution") == "agent":
            tools = item.get("requires_tools")
            if not isinstance(tools, list) or not tools or not all(isinstance(t, str) and t.strip() for t in tools):
                issues.append(f"{path}: missing required host tools")
        else:
            issues.append(f"{path}: invalid execution mode")
    return issues


def rule_passages(path: Path) -> list[tuple[int, str]]:
    lines = prose_lines(path.read_text(encoding="utf-8-sig"))
    passages = []
    paragraph: list[str] = []
    previous = 0
    for number, line in [*lines, (0, "")]:
        text = audit.normalized_text(line)
        if not text or number != previous + 1 or re.match(r"^\s*(?:[#|>]|[-*+]\s|\d+[.)]\s)", line):
            if len(paragraph) > 1:
                passages.append((previous - len(paragraph) + 1, "".join(paragraph)))
            paragraph = []
        if text and not re.match(r"^\s*#{1,6}\s", line):
            paragraph.append(text)
            passages.append((number, text))
        previous = number
    return [(n, text) for n, text in passages if len(text) >= audit.MIN_LENGTH]


def check_reference_rules(root: Path) -> list[str]:
    baseline = root / "scripts/ci/similar_baseline.csv"
    if not baseline.is_file():
        return [f"{baseline}: missing similarity baseline"]
    with baseline.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        fields = ("first", "second", "first_sha256", "second_sha256")
        if not set(fields).issubset(rows.fieldnames or []):
            return [f"{baseline}: invalid similarity baseline"]
        allowed = {tuple(row[key] for key in fields) for row in rows}
    paths = [*root.glob("guides/**/*.md"), *root.glob(".agents/skills/*/references/**/*.md")]
    buckets: dict[str, list[tuple[str, int, str, str]]] = {}
    issues = []
    for path in sorted(paths, key=lambda p: p.relative_to(root).as_posix()):
        name = path.relative_to(root).as_posix()
        for number, text in rule_passages(path):
            digest = hashlib.sha256(text.encode()).hexdigest()
            bucket = buckets.setdefault(text[:12], [])
            for first, line, other, fingerprint in bucket:
                if first == name or first.startswith("guides/"):
                    continue
                ratio = audit.similarity(text, other)
                if ratio < audit.MIN_SIMILARITY or (first, name, fingerprint, digest) in allowed:
                    continue
                issues.append(f"{first}:{line} and {name}:{number}: similar rules ({ratio:.3f}), "
                              "link to the shared guide instead of copying its text")
            bucket.append((name, number, text, digest))
    return issues


def validate(root: Path) -> tuple[dict[str, int], list[str]]:
    skills_root = root / ".agents/skills"
    entries = sorted(skills_root.glob("*/SKILL.md"))
    issues = []
    if not entries:
        issues.append(f"{skills_root}: no project skills discovered")
    for path in entries:
        issues.extend(check_skill(path))
    issues.extend(check_modules(root / "src/lfo"))
    issues.extend(check_layering(root / "src/lfo"))
    issues.extend(check_catalog(skills_root))
    issues.extend(check_site(root))
    issues.extend(check_reference_rules(root))
    for path in skills_root.rglob("SKILL.md"):
        if path not in entries:
            issues.append(f"{path}: nested skill is not discoverable")
    markdown = [root / "AGENTS.md", root / "README.md", root / "CONTRIBUTING.md",
                root / "guides/ai-system-prompt.md"]
    markdown.extend(p for p in sorted(root.glob("*.md")) if p not in markdown)
    markdown.extend(sorted((root / "web").glob("*/README.md")))
    for directory in (root / "guides", root / "docs/agents", root / "site", skills_root, root / ".cursor/rules"):
        markdown.extend(sorted(p for p in directory.rglob("*") if p.suffix in {".md", ".mdc"} and p not in markdown))
    links = 0
    for path in markdown:
        if not path.is_file():
            issues.append(f"{path}: required instruction file is missing")
            continue
        count, errors = check_links(path, root=root)
        links += count
        issues.extend(errors)
    metadata_files = sorted(skills_root.glob("*/agents/openai.yaml")) + sorted(skills_root.glob("*/meta.yaml"))
    metadata_files.extend(sorted(skills_root.rglob("style.yaml")))
    for path in metadata_files:
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                issues.append(f"{path}: metadata must be a mapping")
        except yaml.YAMLError as error:
            issues.append(f"{path}: invalid YAML: {error}")
    return {"skills": len(entries), "metadata": len(metadata_files), "markdown": len(markdown), "local_links": links}, issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    counts, issues = validate(args.root.resolve())
    print(", ".join(f"{key}={value}" for key, value in counts.items()))
    for issue in issues:
        print(issue)
    print(f"{'FAIL' if issues else 'PASS'}: {len(issues)} issue(s). Checked inline local links and ATX headings.")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
