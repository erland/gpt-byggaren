"""Claude personal plugin: platform layout, portable behavior and real ZIP checks."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import jsonschema
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_distributions import build_claude_plugin, stable_write_zip, claude_plugin_manifest
from validate_distributions import validate_claude_plugin


def sample(root):
    (root / "scripts/lib").mkdir(parents=True)
    (root / "scripts/task.py").write_text("from lib.helper import answer\nprint(answer())\n")
    (root / "scripts/lib/helper.py").write_text("def answer(): return 42\n")
    (root / "instructions.md").write_text("Canonical sample assistant.")
    (root / "guide.md").write_text("Specific reference.")
    (root / "templates").mkdir()
    shutil.copyfile(ROOT / "templates/README.claude-plugin.md.tpl", root / "templates/README.claude-plugin.md.tpl")
    return {
        "project": {"id": "sample-assistant", "name": "Sample", "description": "Personal plugin."},
        "instructions": {"canonical": "instructions.md"},
        "skills": {"resource_policy": "explicit", "definitions": [
            {"id": "work", "description": "Test: preserve YAML's punctuation",
             "references": ["guide.md"], "assets": [], "scripts": ["scripts/task.py"]},
        ]},
        "runtime": {"claude_plugin": {"enabled": True, "role": "peer_distribution", "mode": "claude_plugin"}},
    }


def package(root, cfg, version="1.2.3"):
    out = build_claude_plugin(root, cfg, root / "build", version)
    archive = root / "dist" / f"{cfg['project']['id']}-claude-plugin-{version}.zip"
    stable_write_zip(archive, out, [p for p in out.rglob("*") if p.is_file()])
    return out, archive


def test_builder_packaged_engine_runs_original_selftest(tmp_path):
    cfg = yaml.safe_load((ROOT / "gpt-project.yaml").read_text())
    out = build_claude_plugin(ROOT, cfg, tmp_path, "1.2.3")
    schema = json.loads((ROOT / "schemas/claude-plugin-runtime.schema.json").read_text())
    jsonschema.Draft202012Validator(schema).validate(cfg["runtime"]["claude_plugin"])
    manifest = json.loads((out / ".claude-plugin/plugin.json").read_text())
    assert manifest["name"] == "gpt-byggaren"
    assert "$schema" not in manifest
    assert not (out / ".claude-plugin/marketplace.json").exists()
    assert not (out / "plugin.json").exists()
    workflow = (out / "skills/gpt-project-workflow/SKILL.md").read_text()
    assert "distribution-and-parity Skill" in workflow
    assert "## Plugin engine preflight and handoff" not in workflow
    skill = out / "skills/distribution-and-parity"
    engine = skill / "scripts/distribution-engine"
    result = subprocess.run(
        [sys.executable, str(engine / "scripts/selftest_distribution_engine.py"), "--source", str(engine)],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    report = json.loads(result.stdout)
    assert report["ok"]
    assert report["stages"][-1]["archive_count"] == 7


def test_generic_plugin_is_deterministic_and_has_working_script(tmp_path):
    cfg = sample(tmp_path)
    out, archive = package(tmp_path, cfg)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert not validate_claude_plugin(tmp_path, cfg)
    package(tmp_path, cfg)
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest
    with zipfile.ZipFile(archive) as z:
        names = set(z.namelist())
        assert {".claude-plugin/plugin.json", "skills/work/SKILL.md",
                "skills/work/references/guide.md", "skills/work/scripts/task.py",
                "skills/work/scripts/lib/helper.py", "runtime-contract.json"} <= names
        assert not any("gpt-byggaren" in name for name in names)
        assert not ({"plugin.json", ".mcp.json", ".claude-plugin/marketplace.json"} & names)
        body = z.read("skills/work/SKILL.md").decode()
        assert yaml.safe_load(body.split("---", 2)[1])["description"] == cfg["skills"]["definitions"][0]["description"]
        assert "Canonical sample assistant." in body
        assert "separate writable project workspace" in body
    result = subprocess.run([sys.executable, str(out / "skills/work/scripts/task.py")], capture_output=True, text=True)
    assert result.returncode == 0 and result.stdout.strip() == "42"


def test_invalid_manifest_and_tampered_zip_are_rejected(tmp_path):
    cfg = sample(tmp_path)
    out, archive = package(tmp_path, cfg)
    with zipfile.ZipFile(archive, "a") as z:
        z.writestr("../escaped.txt", "unsafe")
    assert any("ZIP differs" in e for e in validate_claude_plugin(tmp_path, cfg))
    out, archive = package(tmp_path, cfg)
    (out / ".claude-plugin/plugin.json").write_text('{"name": "Wrong Name"}')
    assert any("name" in e for e in validate_claude_plugin(tmp_path, cfg))
    out, archive = package(tmp_path, cfg)
    (out / "skills/work/references/guide.md").unlink()
    assert any("resource" in e for e in validate_claude_plugin(tmp_path, cfg))


def test_invalid_project_name_is_rejected():
    with pytest.raises(ValueError, match="Claude Plugin name"):
        claude_plugin_manifest({"project": {"id": "Bad Name", "description": "test"}}, "1.0.0")


def test_force_no_marketplace_or_openai_manifest(tmp_path):
    cfg = sample(tmp_path)
    out, _ = package(tmp_path, cfg)
    (out / ".claude-plugin/marketplace.json").write_text("{}")
    (out / "plugin.json").write_text("{}")
    errors = validate_claude_plugin(tmp_path, cfg)
    assert any("marketplace" in e for e in errors)
    assert any("Unsupported" in e and "plugin.json" in e for e in errors)


def test_unsafe_skill_id_does_not_create_outside_files(tmp_path):
    cfg = sample(tmp_path)
    cfg["skills"]["definitions"][0]["id"] = "../escaped"
    with pytest.raises(ValueError, match="Invalid Agent Skill ID"):
        package(tmp_path, cfg)
    assert not (tmp_path / "build/claude-plugin/escaped").exists()


def test_claude_plugin_only_with_project_engine_emits_separate_artifact(tmp_path):
    from lib.project_model import canonical_runtime_targets
    cfg = sample(tmp_path)
    cfg["runtime"]["custom_gpt"] = {"enabled": False}
    cfg["build_system"] = {
        "targets": ["project", "claude_plugin"],
        "runtime_targets": {"claude_plugin": canonical_runtime_targets()["claude_plugin"]},
    }
    cfg["engine"] = {
        "enabled": True,
        "resources": ["scripts/task.py", "scripts/lib/helper.py"],
        "selftest": "scripts/task.py",
    }
    (tmp_path / "gpt-project.yaml").write_text(yaml.safe_dump(cfg))
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/build_distributions.py"),
         "--project-root", str(tmp_path), "--version", "1.2.3"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    dist = tmp_path / "dist"
    manifest = json.loads((dist / "DELIVERY-MANIFEST.json").read_text())
    artifacts = {entry["type"]: entry["file"] for entry in manifest["artifacts"]}
    assert artifacts["claude_plugin_zip"] == "sample-assistant-claude-plugin-1.2.3.zip"
    assert artifacts["engine_zip"] == "sample-assistant-engine-1.2.3.zip"
    with zipfile.ZipFile(dist / artifacts["engine_zip"]) as z:
        assert json.loads(z.read("engine-package.json"))["entrypoint"] == "scripts/task.py"
    assert not validate_claude_plugin(tmp_path, cfg)
