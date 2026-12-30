"""Real-entry-point tests for the gravion CLI, manifest discovery, registry, and doctor."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from gravion.cli import main


def _run_cli(
    *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, "-m", "gravion.cli", *args],
        capture_output=True,
        text=True,
        check=False,
        env=merged_env,
    )


def _write_fake_uv_tool(
    tool_dir: Path,
    *,
    name: str,
    pkg: str,
    version: str,
    health_cmd: list[str],
) -> Path:
    tool_env = tool_dir / name
    sp = (
        tool_env / "Lib" / "site-packages"
        if sys.platform == "win32"
        else tool_env / "lib" / "python3.11" / "site-packages"
    )
    bin_dir = tool_env / ("Scripts" if sys.platform == "win32" else "bin")
    bin_dir.mkdir(parents=True, exist_ok=True)
    dist_info = sp / f"{pkg}-{version}.dist-info"
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "entry_points.txt").write_text(
        f"[gravion.modules]\n{name} = {pkg}.gravion_module:get_manifest\n",
        encoding="utf-8",
    )
    pkg_dir = sp / pkg
    pkg_dir.mkdir(parents=True, exist_ok=True)
    cmd_toml = ", ".join(json.dumps(part) for part in health_cmd)
    manifest = f"""schema_version = "1.1"
name = "{name}"
version = "{version}"
description = "Test module {name}"
owned_packages = ["{pkg}"]
supported_os = ["linux", "macos", "windows"]

[health]
command = [{cmd_toml}]
timeout_seconds = 10

[interfaces.cli]
command = "{name}"
verbs = ["status"]
supports_json = true

[interfaces.cli.exit_codes]
0 = "ok"
2 = "usage_error"

[interfaces.mcp]
enabled = false
transport = "none"
tools = []

[interfaces.api]
kind = "python-protocol"
api_version = "1.0.0"
entrypoint = "{pkg}.gravion_module:get_api"

[interfaces.schemas]
schema_dialect = "https://json-schema.org/draft/2020-12/schema"
event_envelope = "cloudevents-1.0"

[interfaces.schemas.outputs]
status = "schemas/status.schema.json"
"""
    manifest_path = pkg_dir / "gravion.module.toml"
    manifest_path.write_text(manifest, encoding="utf-8")
    return manifest_path


def test_version_and_manifest_schema() -> None:
    proc = _run_cli("--version")
    assert proc.returncode == 0
    assert "gravion 0.1.0" in proc.stdout

    schema_proc = _run_cli("manifest", "schema")
    assert schema_proc.returncode == 0
    schema = json.loads(schema_proc.stdout)
    assert schema["$id"] == "urn:gravion:schemas:module-manifest/v1.json"


def test_modules_available_lists_all_three_pinned_modules() -> None:
    proc = _run_cli("modules", "available", "--json")
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["count"] == 3
    by_name = {m["name"]: m for m in payload["modules"]}
    assert set(by_name) == {"agent-wake", "git-inbox", "host-hygiene"}
    assert by_name["agent-wake"]["min_version"] == "0.1.17"
    assert by_name["git-inbox"]["min_version"] == "0.2.1"
    assert by_name["host-hygiene"]["min_version"] == "0.2.31"


def test_modules_add_dry_run_and_unknown_module() -> None:
    proc = _run_cli("modules", "add", "agent-wake", "--dry-run")
    assert proc.returncode == 0, proc.stderr
    assert "uv tool install --upgrade" in proc.stdout
    assert "agent-wake>=0.1.17" in proc.stdout

    bad = _run_cli("modules", "add", "does-not-exist", "--dry-run")
    assert bad.returncode == 2
    assert "unknown module" in bad.stdout


def test_modules_list_and_doctor_pass_and_fail(tmp_path: Path) -> None:
    tool_dir = tmp_path / "uv-tools"
    tool_dir.mkdir()
    _write_fake_uv_tool(
        tool_dir,
        name="demo-ok",
        pkg="demo_ok",
        version="0.1.0",
        health_cmd=[sys.executable, "-c", "print('demo-ok 0.1.0')"],
    )

    list_proc = _run_cli("modules", "list", "--json", env={"UV_TOOL_DIR": str(tool_dir)})
    assert list_proc.returncode == 0, list_proc.stderr
    listed = json.loads(list_proc.stdout)
    names = [m["name"] for m in listed["modules"]]
    assert "demo-ok" in names

    doc_ok = _run_cli("doctor", "--json", env={"UV_TOOL_DIR": str(tool_dir)})
    assert doc_ok.returncode == 0, doc_ok.stdout
    ok_payload = json.loads(doc_ok.stdout)
    assert ok_payload["passed"] is True
    assert any(m["name"] == "demo-ok" and m["passed"] for m in ok_payload["modules"])

    _write_fake_uv_tool(
        tool_dir,
        name="demo-bad",
        pkg="demo_bad",
        version="0.1.0",
        health_cmd=[sys.executable, "-c", "import sys; sys.stderr.write('broken'); sys.exit(1)"],
    )
    doc_fail = _run_cli("doctor", "--json", env={"UV_TOOL_DIR": str(tool_dir)})
    assert doc_fail.returncode == 1
    fail_payload = json.loads(doc_fail.stdout)
    assert fail_payload["passed"] is False
    by_name = {m["name"]: m for m in fail_payload["modules"]}
    assert by_name["demo-ok"]["passed"] is True
    assert by_name["demo-bad"]["passed"] is False
    assert "broken" in by_name["demo-bad"]["detail"]


def test_manifest_validate_valid_and_invalid(tmp_path: Path) -> None:
    tool_dir = tmp_path / "uv-tools"
    tool_dir.mkdir()
    manifest_path = _write_fake_uv_tool(
        tool_dir,
        name="sample-mod",
        pkg="sample_mod",
        version="1.2.3",
        health_cmd=[sys.executable, "--version"],
    )
    assert main(["manifest", "validate", str(manifest_path)]) == 0
    assert main(["manifest", "validate", str(tmp_path / "missing.toml")]) == 2
