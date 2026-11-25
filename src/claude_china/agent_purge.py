"""Use the installed persona tool for opt-in profile launches."""

import os
from pathlib import Path


REAL_BIN = "AGENT_PURGE_REAL_BIN"


def shim_directory():
    override = os.environ.get("AGENT_PURGE_SHIM_DIR")
    if override:
        return os.path.realpath(override)
    home = os.environ.get("AGENT_PURGE_HOME") or Path.home() / ".agent-purge"
    return os.path.realpath(Path(home) / "bin")


def command_argv():
    from .launcher import find_executable, resolve_executable_argv

    command = find_executable("agent-purge")
    if not command:
        raise ValueError("agent-purge was not found on PATH. Install it with 'npm install -g agent-purge'.")
    return resolve_executable_argv(command, "agent-purge", "agent-purge")


def launch_enabled(profile, override=None):
    return bool(profile.agent_purge if override is None else override)


def check_launch(provider, settings, data):
    from .desktop import cli_guard

    if not provider.agent_purge_harness:
        raise ValueError(f"{provider.display} does not support agent-purge profile launches")
    if cli_guard.enabled(data) or (settings.get('router_mode') and provider.command == 'claude'):
        raise ValueError("agent-purge cannot use the registered CLI network protection. "
                         "Run with --no-agent-purge or turn it off for this profile in Desktop.")
