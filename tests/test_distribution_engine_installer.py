"""Regression checks for canonical engine installation in generated projects."""
from pathlib import Path
import importlib.util
import yaml
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "distribution_installer", ROOT / "scripts" / "install_distribution_engine.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_install_into_generated_project(tmp_path):
    project = tmp_path / "generated"
    project.mkdir()
    builders = {
        "chat": "chat",
        "plugin": "plugin",
        "claude_project": "claude",
        "claude_skills": "claude_skills",
        "opencode": "opencode",
    }
    config = yaml.safe_load((ROOT / "gpt-project.yaml").read_text(encoding="utf-8"))
    before = yaml.safe_dump(config)
    (project / "gpt-project.yaml").write_text(before, encoding="utf-8")
    copied = module.install(ROOT, project)
    assert set(module.ENGINE_FILES).issubset(copied)
    for relative in module.ENGINE_FILES:
        assert (project / relative).read_bytes() == (ROOT / relative).read_bytes()
    assert (project / "gpt-project.yaml").read_text(encoding="utf-8") == before


def test_missing_targets_rejected(tmp_path):
    project = tmp_path / "incomplete"
    project.mkdir()
    (project / "gpt-project.yaml").write_text(
        "build_system:\n  runtime_targets:\n    chat:\n      builder: chat\n",
        encoding="utf-8",
    )
    try:
        module.install(ROOT, project)
    except ValueError as exc:
        assert "Missing platform-specific runtime targets" in str(exc)
    else:
        raise AssertionError("Incomplete project must be rejected")


def test_installed_engine_builds_distinct_runtime_archives(tmp_path):
    import subprocess
    import sys
    import zipfile

    project = tmp_path / "generated"
    project.mkdir()
    config = yaml.safe_load((ROOT / "gpt-project.yaml").read_text(encoding="utf-8"))
    config["project"]["id"] = "generated-smoke"
    config["project"]["name"] = "Generated Smoke"
    config["instructions"].pop("mode", None)
    config["instructions"].pop("core", None)
    config["instructions"].pop("assembly", None)
    # Avoid inheriting Builder-only verifier references in this minimal smoke GPT.
    config.pop("testing", None)
    config.pop("linting", None)
    config.get("model_robustness", {}).pop("model_compatibility", None)
    config.pop("reference_profiles", None)  # Builder-only profile definitions are not inherited.
    config["skills"]["definitions"] = []
    config["tools"]["tools"] = []
    config["runtime"]["chat_zip"]["include"]["knowledge"] = []
    config["runtime"]["opencode"]["skills"]["definitions"] = []
    (project / "gpt-project.yaml").write_text(
        yaml.safe_dump(config, allow_unicode=True), encoding="utf-8"
    )
    module.install(ROOT, project, require_current=True)
    # ZIP-only projects do not need GitHub or a release workflow.
    status = {"delivery": {"mode": "zip"}, "phase": "implementation"}
    (project / "project-status.yaml").write_text(
        yaml.safe_dump(status), encoding="utf-8"
    )
    assert not (project / ".github").exists()
    # Canonical build configuration is exercised against an isolated project root.
    # Minimal canonical instructions and one Skill are sufficient for the smoke run.
    instruction_path = project / config["instructions"]["canonical"]
    instruction_path.parent.mkdir(parents=True, exist_ok=True)
    instruction_path.write_text("You are a test assistant.\n", encoding="utf-8")
    for skill in config["skills"]["definitions"]:
        for key in ("references", "assets", "scripts"):
            for item in skill.get(key, []):
                relative = item if isinstance(item, str) else item.get("path")
                if not relative:
                    continue
                source = ROOT / relative
                if source.is_file():
                    destination = project / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(source.read_bytes())
    result = subprocess.run(
        [sys.executable, str(project / "scripts/build_distributions.py"),
         "--project-root", str(project), "--version", "0.1.0",
         "--targets", ",".join(config["build_system"]["targets"])],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + "\\n" + result.stderr
    archives = list((project / "dist").glob("*.zip"))
    assert len(archives) == len(config["build_system"]["targets"])
    assert (project / ".gitignore").is_file()
    assert not list(project.glob("*custom-gpt*.zip"))
    project_archive = project / "dist/generated-smoke-project-0.1.0.zip"
    with zipfile.ZipFile(project_archive) as zf:
        names = zf.namelist()
        assert ".gitignore" in names
        assert "gpt-project.yaml" in names
        assert "scripts/build_distributions.py" in names
        assert "project-status.yaml" in names
        assert yaml.safe_load(zf.read("project-status.yaml"))["delivery"]["mode"] == "zip"
        assert not any(name.startswith((".git/", "dist/", "build/", ".github/")) for name in names)
    for archive in archives:
        if archive == project_archive:
            continue
        with zipfile.ZipFile(archive) as zf:
            assert ".gitignore" not in zf.namelist()
    delivery = subprocess.run(
        [sys.executable, str(ROOT / "scripts/validate_generated_delivery.py"),
         "--project-root", str(project),
         "--project-zip", str(project / "dist/generated-smoke-project-0.1.0.zip"),
         "--dist-dir", str(project / "dist"), "--require-current-targets"],
        capture_output=True, text=True,
    )
    assert delivery.returncode == 0, delivery.stdout + "\\n" + delivery.stderr
    layouts = []
    for archive in archives:
        if archive == project_archive:
            continue
        with zipfile.ZipFile(archive) as zf:
            layouts.append(frozenset(zf.namelist()))
    assert len(set(layouts)) == len(config["build_system"]["targets"]) - 1
    for archive in archives:
        with zipfile.ZipFile(archive) as zf:
            assert all("gpt-byggaren" not in name for name in zf.namelist())
            assert any("generated-smoke" in name for name in zf.namelist()) or archive.name.startswith("generated-smoke")
    assert config["project"]["id"] == "generated-smoke"
    assert not (project / "src/instructions/system.md").read_text(encoding="utf-8").startswith("GPT Byggaren")

    # Downgrade only the configuration to the pre-CP2 contract, then exercise
    # the actual safe-copy CLI with the original engine. Preserve domain source.
    config["build_system"].pop("runtime_target_contract")
    config["build_system"]["targets"].remove("claude_plugin")
    config["build_system"]["runtime_targets"].pop("claude_plugin")
    config["runtime"].pop("claude_plugin")
    config["build"].pop("build_claude_plugin_zip")
    config["runtime_parity"]["registered_runtimes"].remove("claude_plugin")
    original = yaml.safe_dump(config, allow_unicode=True)
    (project / "gpt-project.yaml").write_text(original)
    migrated = tmp_path / "migrated"
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/migrate_legacy_copy.py"),
         "--source", str(project), "--destination", str(migrated),
         "--upgrade-build", "--version", "0.2.0"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    import json
    report = json.loads((migrated / "MIGRATION-REPORT.json").read_text())
    upgrade = report["canonical_build_upgrade"]
    assert upgrade["status"] == "built_pending_host_acceptance", upgrade
    assert upgrade["runtime_target_upgrade"]["status"] == "upgraded"
    assert upgrade["release_ready"] is False
    assert (project / "gpt-project.yaml").read_text() == original
    assert (migrated / config["instructions"]["canonical"]).read_text() == instruction_path.read_text()
    assert len(list((migrated / "dist").glob("*.zip"))) == 7
    with zipfile.ZipFile(migrated / "dist/generated-smoke-claude-plugin-0.2.0.zip") as archive:
        manifest = json.loads(archive.read(".claude-plugin/plugin.json"))
        assert manifest["name"] == "generated-smoke"
        assert any(name.endswith("/SKILL.md") for name in archive.namelist())
        assert not any(name.endswith("marketplace.json") for name in archive.namelist())
    delivery = subprocess.run(
        [sys.executable, str(migrated / "scripts/validate_generated_delivery.py"),
         "--project-root", str(migrated), "--require-current-targets",
         "--project-zip", str(migrated / "dist/generated-smoke-project-0.2.0.zip"),
         "--dist-dir", str(migrated / "dist")],
        capture_output=True, text=True,
    )
    assert delivery.returncode == 0, delivery.stdout + delivery.stderr
    migrated_cfg = yaml.safe_load((migrated / "gpt-project.yaml").read_text())
    assert migrated_cfg["build_system"]["runtime_target_contract"] == 2
    from lib.project_model import upgrade_runtime_targets
    assert upgrade_runtime_targets(migrated_cfg)["status"] == "already_declared"



def test_existing_project_script_is_preserved(tmp_path):
    project = tmp_path / "custom"
    project.mkdir()
    config = yaml.safe_load((ROOT / "gpt-project.yaml").read_text(encoding="utf-8"))
    (project / "gpt-project.yaml").write_text(
        yaml.safe_dump(config), encoding="utf-8"
    )
    own_script = project / "scripts" / "validate_model_robustness.py"
    own_script.parent.mkdir(parents=True)
    own_script.write_text("# Custom project validator\n", encoding="utf-8")
    module.install(ROOT, project)
    assert own_script.read_text(encoding="utf-8") == "# Custom project validator\n"


def test_wrong_runtime_builder_is_rejected(tmp_path):
    project = tmp_path / "wrong-builder"
    project.mkdir()
    config = yaml.safe_load((ROOT / "gpt-project.yaml").read_text(encoding="utf-8"))
    targets = config["build_system"]["runtime_targets"]
    targets["plugin"]["builder"] = "chat"
    (project / "gpt-project.yaml").write_text(
        yaml.safe_dump(config),
        encoding="utf-8",
    )
    try:
        module.install(ROOT, project)
    except ValueError as exc:
        assert "Incorrect builder for plugin" in str(exc)
    else:
        raise AssertionError("Wrong runtime builder must be rejected")


def test_legacy_manualguiden_target_list_rejected(tmp_path):
    project = tmp_path / "manualguiden"
    project.mkdir()
    (project / "gpt-project.yaml").write_text(
        "build_system:\n  runtime_targets:\n  - chatgpt-chat\n  - openai-plugin\\n"
        "  - claude-projects\n  - claude-skills\n  - opencode\\n",
        encoding="utf-8",
    )
    try:
        module.install(ROOT, project)
    except ValueError as exc:
        assert "must be a mapping" in str(exc)
    else:
        raise AssertionError("Legacy target lists must fail with actionable error")


def test_project_specific_template_is_preserved(tmp_path):
    project = tmp_path / "manualguiden"
    project.mkdir()
    config = yaml.safe_load((ROOT / "gpt-project.yaml").read_text(encoding="utf-8"))
    config["project"]["id"] = "manualguiden"
    config["project"]["name"] = "Manualguiden"
    (project / "gpt-project.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    relative = config["runtime"]["chat_zip"]["start_here_template"]
    custom = project / relative
    custom.parent.mkdir(parents=True, exist_ok=True)
    custom.write_text("Manualguidens egen introduktion\n", encoding="utf-8")
    module.install(ROOT, project)
    assert custom.read_text(encoding="utf-8") == "Manualguidens egen introduktion\n"
    assert (project / "gpt-project.yaml").read_text(encoding="utf-8").find("manualguiden") != -1


def test_installer_creates_gitignore_without_overwriting_existing(tmp_path):
    project = tmp_path / "generated"
    project.mkdir()
    config = yaml.safe_load((ROOT / "gpt-project.yaml").read_text(encoding="utf-8"))
    (project / "gpt-project.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    module.install(ROOT, project)
    assert "dist/" in (project / ".gitignore").read_text(encoding="utf-8")
    assert "build/" in (project / ".gitignore").read_text(encoding="utf-8")
    (project / ".gitignore").write_text("custom-ignore\\n", encoding="utf-8")
    module.install(ROOT, project)
    assert (project / ".gitignore").read_text(encoding="utf-8") == "custom-ignore\\n"


def test_legacy_five_target_configuration_still_installs(tmp_path):
    project = tmp_path / "legacy"
    project.mkdir()
    cfg = yaml.safe_load((ROOT / "gpt-project.yaml").read_text())
    cfg["build_system"].pop("runtime_target_contract")
    cfg["runtime"].pop("claude_plugin")
    cfg["build_system"]["targets"].remove("claude_plugin")
    cfg["build_system"]["runtime_targets"].pop("claude_plugin")
    original = yaml.safe_dump(cfg)
    (project / "gpt-project.yaml").write_text(original)
    assert module.install(ROOT, project)
    assert (project / "gpt-project.yaml").read_text() == original


def test_new_project_gate_rejects_missing_claude_target(tmp_path):
    cfg = yaml.safe_load((ROOT / "gpt-project.yaml").read_text())
    cfg["build_system"].pop("runtime_target_contract")
    cfg["runtime"].pop("claude_plugin")
    cfg["build_system"]["targets"].remove("claude_plugin")
    cfg["build_system"]["runtime_targets"].pop("claude_plugin")
    (tmp_path / "gpt-project.yaml").write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError, match="claude_plugin"):
        module.install(ROOT, tmp_path, require_current=True)
    cfg["build_system"]["runtime_target_contract"] = 2
    (tmp_path / "gpt-project.yaml").write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError, match="claude_plugin"):
        module.install(ROOT, tmp_path)


def test_partial_runtime_migration_does_not_invent_profile():
    from lib.project_model import upgrade_runtime_targets
    cfg = {"build_system": {"runtime_targets": {"chat": {"builder": "chat"}}}}
    original = yaml.safe_dump(cfg)
    assert upgrade_runtime_targets(cfg)["status"] == "review_required"
    assert yaml.safe_dump(cfg) == original
