"""Health checks for installed gravion modules."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from gravion.manifest import ModuleManifest, discover_installed_manifests


@dataclass(frozen=True)
class ModuleHealthResult:
    name: str
    version: str
    command: tuple[str, ...]
    passed: bool
    exit_code: int
    detail: str

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "version": self.version,
            "command": list(self.command),
            "passed": self.passed,
            "exit_code": self.exit_code,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class DoctorReport:
    results: tuple[ModuleHealthResult, ...]

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results)

    def as_dict(self) -> dict[str, object]:
        return {
            "passed": self.passed,
            "count": len(self.results),
            "modules": [r.as_dict() for r in self.results],
        }


def _resolve_command(exe: str, tool_bin_dir: Path | None) -> str | None:
    if Path(exe).is_file():
        return exe
    if tool_bin_dir is not None and tool_bin_dir.is_dir():
        found = shutil.which(exe, path=str(tool_bin_dir))
        if found is not None:
            return found
    return shutil.which(exe)


def check_module_health(manifest: ModuleManifest) -> ModuleHealthResult:
    if manifest.health is None:
        return ModuleHealthResult(
            name=manifest.name,
            version=manifest.version,
            command=(),
            passed=False,
            exit_code=1,
            detail="no [health] command declared in manifest",
        )
    raw_cmd = manifest.health.command
    resolved = _resolve_command(raw_cmd[0], manifest.tool_bin_dir)
    if resolved is None:
        return ModuleHealthResult(
            name=manifest.name,
            version=manifest.version,
            command=raw_cmd,
            passed=False,
            exit_code=1,
            detail=f"health command {raw_cmd[0]!r} not found on PATH",
        )
    env = os.environ.copy()
    if manifest.tool_bin_dir is not None:
        env["PATH"] = f"{manifest.tool_bin_dir}{os.pathsep}{env.get('PATH', '')}"
    try:
        proc = subprocess.run(
            [resolved, *raw_cmd[1:]],
            capture_output=True,
            text=True,
            check=False,
            timeout=manifest.health.timeout_seconds,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return ModuleHealthResult(
            name=manifest.name,
            version=manifest.version,
            command=raw_cmd,
            passed=False,
            exit_code=1,
            detail=f"timed out after {manifest.health.timeout_seconds}s",
        )
    except OSError as exc:
        return ModuleHealthResult(
            name=manifest.name,
            version=manifest.version,
            command=raw_cmd,
            passed=False,
            exit_code=1,
            detail=str(exc),
        )
    output = (proc.stdout.strip() or proc.stderr.strip()).splitlines()
    first_line = output[0] if output else f"exited {proc.returncode}"
    return ModuleHealthResult(
        name=manifest.name,
        version=manifest.version,
        command=raw_cmd,
        passed=proc.returncode == 0,
        exit_code=proc.returncode,
        detail=first_line,
    )


def run_doctor(
    manifests: Sequence[ModuleManifest] | None = None,
) -> DoctorReport:
    items = (
        list(manifests) if manifests is not None else discover_installed_manifests()
    )
    results = tuple(check_module_health(m) for m in items)
    return DoctorReport(results=results)
