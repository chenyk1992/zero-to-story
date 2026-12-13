"""GPT-6 适配变更说明：验证校验器的错误检测及边界，不断言提示词措辞。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/ci/validate_ai_config.py"
SPEC = importlib.util.spec_from_file_location("ai_config_validation", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
VALIDATOR = importlib.util.module_from_spec(SPEC)
with pytest.MonkeyPatch.context() as search_path:
    search_path.syspath_prepend(str(SCRIPT.parent))
    SPEC.loader.exec_module(VALIDATOR)


@pytest.mark.parametrize("frontmatter", ["- list", "name: [broken", "name: demo\ndescription: 123", "name: other\ndescription: Useful skill"])
def test_rejects_invalid_skill_identity_and_yaml(tmp_path: Path, frontmatter: str) -> None:
    path = tmp_path / "demo/SKILL.md"
    path.parent.mkdir()
    path.write_text(f"---\n{frontmatter}\n---\nBody", encoding="utf-8")
    assert VALIDATOR.check_skill(path)


def test_requires_frontmatter_at_start_and_accepts_multiline_description(tmp_path: Path) -> None:
    path = tmp_path / "demo/SKILL.md"
    path.parent.mkdir()
    text = "---\nname: demo\ndescription: |\n  First line\n  Second line\n---\nBody"
    path.write_text(text, encoding="utf-8")
    assert VALIDATOR.check_skill(path) == []
    path.write_text("Explanation before YAML\n" + text, encoding="utf-8")
    assert VALIDATOR.check_skill(path)


def test_checks_real_relative_links_and_ignores_examples_and_remote_targets(tmp_path: Path) -> None:
    (tmp_path / "target file.md").write_text("# Heading", encoding="utf-8")
    path = tmp_path / "source.md"
    path.write_text(
        '# Heading\n[ok](<target file.md>) [encoded](target%20file.md#heading)\n'
        '[web](https://example.invalid/missing.md) [anchor](#heading)\n'
        '```markdown\n[sample](not-a-real-file.md)\n```\n'
        '[broken](missing.md)\n', encoding="utf-8",
    )
    count, issues = VALIDATOR.check_links(path)
    assert count == 4
    assert len(issues) == 1
    assert "missing.md" in issues[0]


def test_fails_empty_project_instead_of_reporting_success(tmp_path: Path) -> None:
    counts, issues = VALIDATOR.validate(tmp_path)
    assert counts["skills"] == 0
    assert len(issues) >= 2


def test_capability_paths_require_loader(tmp_path: Path) -> None:
    loader = tmp_path / "contracts/capabilities.py"
    loader.parent.mkdir()
    header = "from __future__ import annotations\n"
    loader.write_text(header + 'FILE = "capability.json"', encoding="utf-8")
    module = tmp_path / "consumer.py"
    module.write_text(header + 'read_skill_capability(root)  # capability.json\nroot / "other_capability.json"',
                      encoding="utf-8")
    assert VALIDATOR.check_modules(tmp_path) == []
    module.write_text(header + 'name = "capability"\nroot / f"{name}.json"', encoding="utf-8")
    assert VALIDATOR.check_modules(tmp_path) == [f"{module}:3: resolve capability.json via lfo.contracts.capabilities"]
    for expression in ('root / "capability.json"', '"capability" + ".json"', 'root.glob("*/capability.json")',
                       'open(f"{root}/capability.json")', '".agents/skills/demo/capability.json"'):
        module.write_text(header + f"item = {expression}", encoding="utf-8")
        assert VALIDATOR.check_modules(tmp_path) == [
            f"{module}:2: resolve capability.json via lfo.contracts.capabilities"
        ]


def test_raw_capability_is_not_stamped(tmp_path: Path) -> None:
    from lfo.contracts.capabilities import read_capability, read_skill_capability

    skill = tmp_path / "demo"
    skill.mkdir()
    path = skill / "capability.json"
    path.write_text('{"id":"demo","execution":"script"}', encoding="utf-8")
    stamped = read_capability(path, tmp_path)
    assert stamped and stamped[1]["installed"] and stamped[1]["_skill_dir"] == str(skill)
    assert read_skill_capability(skill) == {"id": "demo", "execution": "script"}


def test_reference_rule_baseline(tmp_path: Path) -> None:
    import hashlib

    baseline = tmp_path / "scripts/ci/similar_baseline.csv"
    assert "missing similarity baseline" in VALIDATOR.check_reference_rules(tmp_path)[0]
    baseline.parent.mkdir(parents=True)
    name = ".agents/skills/demo/references/a.md"
    ref = tmp_path / name
    guide = tmp_path / "guides/shared.md"
    ref.parent.mkdir(parents=True)
    guide.parent.mkdir()
    text = "shared production rule for all providers and sessions with explicit input checks" * 2
    digest = hashlib.sha256(text.replace(" ", "").encode()).hexdigest()
    baseline.write_text("first,second,first_sha256,second_sha256\n"
                        f"{name},guides/shared.md,{digest},{digest}\n", encoding="utf-8")
    guide.write_text(text, encoding="utf-8")
    ref.write_text("\n\n" + text[:40] + "\n" + text[40:], encoding="utf-8")
    assert not VALIDATOR.check_reference_rules(tmp_path)
    other = ref.with_name("b.md")
    other.write_text(text, encoding="utf-8")
    assert len(VALIDATOR.check_reference_rules(tmp_path)) == 2
    other.write_text("[shared](../../../../guides/shared.md)", encoding="utf-8")
    assert not VALIDATOR.check_reference_rules(tmp_path)
    ref.write_text("\n\n" + text[:40] + "\n" + text[40:] + "changed", encoding="utf-8")
    issues = VALIDATOR.check_reference_rules(tmp_path)
    assert len(issues) == 1 and "a.md:3" in issues[0] and "shared.md:1" in issues[0]


def test_wrapped_rule_after_heading(tmp_path: Path) -> None:
    baseline = tmp_path / "scripts/ci/similar_baseline.csv"
    baseline.parent.mkdir(parents=True)
    baseline.write_text("first,second,first_sha256,second_sha256\n", encoding="utf-8")
    body = "The shared rule covers every provider\nand requires explicit authorization."
    for name, heading in [("guides/g.md", "Shared"), (".agents/skills/demo/references/r.md", "Local")]:
        path = tmp_path / name
        path.parent.mkdir(parents=True)
        path.write_text(f"# {heading}\n{body}", encoding="utf-8")
    issues = VALIDATOR.check_reference_rules(tmp_path)
    assert len(issues) == 1 and "r.md:2" in issues[0] and "g.md:2" in issues[0]


def test_runtime_package_boundaries(tmp_path: Path) -> None:
    module = tmp_path / "nested/example.py"
    module.parent.mkdir()
    module.write_text("from __future__ import annotations\nfrom lfo import canvas\n", encoding="utf-8")
    assert VALIDATOR.check_modules(tmp_path) == []
    module.write_text("from src.lfo import canvas\nimport tests as helpers\n", encoding="utf-8")
    assert len(VALIDATOR.check_modules(tmp_path)) == 3


def test_layering_rejects_upward_and_cyclic_imports(tmp_path: Path) -> None:
    def write(name: str, text: str) -> None:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    write("runtime/__init__.py", "")
    write("io/__init__.py", "")
    write("comfy/__init__.py", "")
    write("canvas/__init__.py", "")
    write("runtime/settings.py", "import lfo.io.ffmpeg\n")
    write("comfy/transport.py", "from lfo.runtime import settings\nfrom .. import admission\n")
    write("canvas/service.py", "from lfo import comfy\nfrom lfo.runtime import settings\n")
    assert VALIDATOR.check_layering(tmp_path) == []

    write("runtime/settings.py", "def load():\n    from lfo.canvas import service\n")
    write("comfy/transport.py", "from lfo.canvas import service\nfrom lfo.media import audio\n")
    write("canvas/service.py", "from lfo.comfy import transport\n")
    issues = VALIDATOR.check_layering(tmp_path)
    assert any("layer runtime must not import layer canvas" in i for i in issues)
    assert any("layer comfy must not import layer canvas" in i for i in issues)
    assert not any("layer comfy must not import layer media" in i for i in issues)
    assert sum("layer cycle" in i for i in issues) == 1
    assert any("layer cycle: canvas <-> comfy" in i for i in issues)

    write("runtime/settings.py", "import lfo.io.ffmpeg\n")
    write("comfy/transport.py", "from lfo.runtime import settings\n")
    assert not any("runtime" in i for i in VALIDATOR.check_layering(tmp_path))


def test_site_pages_follow_navigation_and_repository_links(tmp_path: Path) -> None:
    (tmp_path / "site").mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.py").write_text("", encoding="utf-8")
    (tmp_path / "src/g.md").write_text("# 标题\n", encoding="utf-8")
    (tmp_path / "mkdocs.yml").write_text("docs_dir: site\nnav:\n  - 首页: index.md\n  - 分组:\n      - 其他: other.md\n", encoding="utf-8")
    base = "https://github.com/chenyk1992/zero-to-story/blob/main/"
    (tmp_path / "site/index.md").write_text(
        f"[文件]({base}src/a.py) [标题]({base}src/g.md#标题) [图片](assets/qr.png) [页内](other.md)\n",
        encoding="utf-8",
    )
    (tmp_path / "site/assets").mkdir()
    (tmp_path / "site/assets/qr.png").write_bytes(b"")
    (tmp_path / "site/other.md").write_text("", encoding="utf-8")
    (tmp_path / "site/orphan.md").write_text("", encoding="utf-8")
    assert VALIDATOR.check_site(tmp_path) == [f"{tmp_path / 'site/orphan.md'}: site page not in navigation"]

    (tmp_path / "mkdocs.yml").write_text("docs_dir: site\nnav:\n  - 首页: index.md\n  - 缺失: absent.md\n", encoding="utf-8")
    (tmp_path / "site/index.md").write_text(
        f"[缺文件]({base}src/missing.py) [缺标题]({base}src/g.md#不存在) [外部](https://example.invalid)\n",
        encoding="utf-8",
    )
    issues = VALIDATOR.check_site(tmp_path)
    assert any("navigation target missing: absent.md" in i for i in issues)
    assert any("missing repository target" in i and "missing.py" in i for i in issues)
    assert any("missing heading" in i and "src/g.md" in i for i in issues)
    assert len(issues) == 5

    assert VALIDATOR.check_site(tmp_path / "absent") == [f"{tmp_path / 'absent/mkdocs.yml'}: missing site configuration"]


def test_catalog_checks_real_entrypoints_and_duplicate_ids(tmp_path: Path) -> None:
    home = tmp_path / "demo"
    other = home / "references/capabilities"
    other.mkdir(parents=True)
    (home / "SKILL.md").touch()
    (home / "run.py").touch()
    cap = home / "capability.json"
    cap.write_text('{"id":"a","execution":"script","entrypoint":"run.py"}', encoding="utf-8")
    assert not VALIDATOR.check_catalog(tmp_path)
    (tmp_path / "outside.py").touch()
    cap.write_text('{"id":"a","execution":"script","entrypoint":"../outside.py"}', encoding="utf-8")
    (other / "a.json").write_text('{"id":"a","execution":"agent","requires_tools":[]}', encoding="utf-8")
    issues = VALIDATOR.check_catalog(tmp_path)
    for reason in ("invalid script entrypoint", "duplicate capability", "missing required host tools"):
        assert any(reason in issue for issue in issues)


def test_catalog_requires_executor_manifest(tmp_path: Path) -> None:
    home = tmp_path / "demo-executor"
    home.mkdir()
    (home / "SKILL.md").touch()
    assert any("capability.json" in issue for issue in VALIDATOR.check_catalog(tmp_path))
    home.rename(tmp_path / "demo")
    assert not VALIDATOR.check_catalog(tmp_path)


def test_markdown_anchors_follow_visible_headings(tmp_path: Path) -> None:
    target = tmp_path / "target.md"
    target.write_text("## 项目模板（按体量）\n## `H3` 参考\n## H3 参考\n```\n# Example\n```", encoding="utf-8")
    source = tmp_path / "source.md"
    source.write_text(
        "# 本页\n[目录](#本页) [跨页](target.md#项目模板按体量) [重名](target.md#h3-参考-1)\n"
        "[旧名](target.md#项目模板) [示例](target.md#example) [删除](#已删除)\n"
        "[远程](https://example.invalid/#unknown) [源码](target.md#%68%33-参考)", encoding="utf-8",
    )
    count, issues = VALIDATOR.check_links(source)
    assert count == 7
    assert len(issues) == 3
    assert all(any(fragment in issue for issue in issues) for fragment in ('#项目模板', '#example', '#已删除'))


def test_explicit_heading_ids_resolve_as_anchors(tmp_path: Path) -> None:
    (tmp_path / "target.md").write_text("## 作者与联系 {: #contact }\n", encoding="utf-8")
    source = tmp_path / "source.md"
    source.write_text("[显式](target.md#contact) [文本](target.md#作者与联系) [缺失](target.md#absent)\n", encoding="utf-8")
    count, issues = VALIDATOR.check_links(source)
    assert count == 3
    assert len(issues) == 1
    assert "target.md#absent" in issues[0]


def test_published_links_cannot_depend_on_local_audit_files(tmp_path: Path) -> None:
    (tmp_path / "docs/agents").mkdir(parents=True)
    (tmp_path / "docs/agents/domain.md").touch()
    (tmp_path / "docs/private.md").touch()
    (tmp_path / "AGENTS.md").write_text("[发布](docs/agents/domain.md) [本机](docs/agents/../private.md)", encoding="utf8")
    _, issues = VALIDATOR.validate(tmp_path)
    assert any("private.md" in issue for issue in issues)
    assert not any("domain.md" in issue for issue in issues)
