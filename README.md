# gravion

gravion is a modular shell for AI coding agent harnesses. It defines a standard module manifest, installs official modules as isolated `uv` tools, and checks that every installed module is healthy. Each module stays an independent black box behind its own CLI, API, and schemas.

## Install

```sh
pip install gravion
```

Or with `uv`:

```sh
uv tool install gravion
```

Installing modules with `gravion modules add` requires [uv](https://docs.astral.sh/uv/) on your `PATH`.

## Example

```sh
$ gravion modules available
agent-wake (>=0.1.17)  Route events to AI coding sessions and wake them
git-inbox (>=0.2.1)  Messages between AI coding sessions carried by git refs
host-hygiene (>=0.2.31)  Proof-gated cleanup of temp, scratch, test and cache residue

$ gravion modules add agent-wake --dry-run
uv tool install --upgrade 'agent-wake>=0.1.17'

$ gravion modules list --json
{
  "count": 3,
  "modules": [
    {
      "api_version": "1.0.0",
      "cli_command": "agent-wake",
      "mcp_enabled": false,
      "name": "agent-wake",
      "version": "0.1.17"
    },
    {
      "api_version": "1.0.0",
      "cli_command": "git-inbox",
      "mcp_enabled": false,
      "name": "git-inbox",
      "version": "0.2.1"
    },
    {
      "api_version": "1.0.0",
      "cli_command": "host-hygiene",
      "mcp_enabled": false,
      "name": "host-hygiene",
      "version": "0.2.31"
    }
  ]
}

$ gravion doctor
[PASS] agent-wake 0.1.17: agent-wake 0.1.17
[PASS] git-inbox 0.2.1: git-inbox 0.2.1
[PASS] host-hygiene 0.2.31: host-hygiene 0.2.31
```

Other commands in 0.1.0:

- `gravion manifest schema` prints the JSON Schema for `gravion.module.toml`.
- `gravion manifest validate <path>` validates a module manifest file.
- `gravion contract-test <path>` runs the black-box contract checks against a module repository.

## What is not in 0.1.0 yet

- No skill or context-file compiler.
- No hook runner or client installer.
- No session coordinator, task tracker, or multi-host orchestrator.
- No automatic upgrades or module removal command yet (use `uv tool uninstall <name>` to remove a module).
