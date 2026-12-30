"""Module catalog and isolated uv-tool installer for gravion."""

from __future__ import annotations

import shutil
import subprocess
import tomllib
from dataclasses import dataclass
from importlib import resources


@dataclass(frozen=True)
class AvailableModule:
    name: str
    package: str
    min_version: str
    install_spec: str
    description: str
    repository: str

    def as_dict(self) -> dict[str, str]:
        return {
            "name": self.name,
            "package": self.package,
            "min_version": self.min_version,
            "install_spec": self.install_spec,
            "description": self.description,
            "repository": self.repository,
        }


@dataclass(frozen=True)
class AddModuleResult:
    name: str
    command: tuple[str, ...]
    dry_run: bool
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "command": list(self.command),
            "dry_run": self.dry_run,
            "returncode": self.returncode,
            "ok": self.ok,
            "stdout": self.stdout,
            "stderr": self.stderr,
        }


def load_available_modules() -> list[AvailableModule]:
    raw_text = resources.files("gravion").joinpath("modules.toml").read_text(encoding="utf-8")
    data = tomllib.loads(raw_text)
    modules_table = data.get("modules", {})
    items: list[AvailableModule] = []
    for name, cfg in sorted(modules_table.items()):
        items.append(
            AvailableModule(
                name=name,
                package=str(cfg["package"]),
                min_version=str(cfg["min_version"]),
                install_spec=str(cfg["install_spec"]),
                description=str(cfg["description"]),
                repository=str(cfg.get("repository", "")),
            )
        )
    return items


def find_available_module(name: str) -> AvailableModule | None:
    for mod in load_available_modules():
        if mod.name == name:
            return mod
    return None


def build_add_command(module: AvailableModule) -> tuple[str, ...]:
    return ("uv", "tool", "install", "--upgrade", module.install_spec)


def add_module(
    name: str,
    *,
    dry_run: bool = False,
) -> AddModuleResult:
    module = find_available_module(name)
    if module is None:
        known = ", ".join(m.name for m in load_available_modules())
        return AddModuleResult(
            name=name,
            command=(),
            dry_run=dry_run,
            returncode=2,
            stdout="",
            stderr=f"unknown module {name!r}; available: {known}",
        )
    cmd = build_add_command(module)
    if dry_run:
        return AddModuleResult(
            name=module.name,
            command=cmd,
            dry_run=True,
            returncode=0,
            stdout="",
            stderr="",
        )
    uv_bin = shutil.which("uv")
    if uv_bin is None:
        return AddModuleResult(
            name=module.name,
            command=cmd,
            dry_run=False,
            returncode=3,
            stdout="",
            stderr="uv not found on PATH; install uv from https://docs.astral.sh/uv/",
        )
    proc = subprocess.run(
        [uv_bin, *cmd[1:]],
        capture_output=True,
        text=True,
        check=False,
    )
    return AddModuleResult(
        name=module.name,
        command=cmd,
        dry_run=False,
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
    )
