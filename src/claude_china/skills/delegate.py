"""Build a single non-interactive CLI turn for a saved profile."""

import json
from pathlib import Path

from .. import launcher
from ..models import LoginProfile, profile_from_dict
from ..providers import get_cli_provider, get_provider


# Per-turn flags for both new and resumed children. GLM uses Claude's adapter.
# Codex disables its sandbox too. Kimi's --yolo can still ask, so use --auto.
_TURN_FLAGS = {
    "claude": ("--output-format", "json", "--dangerously-skip-permissions"),
    "codex": ("--json", "--dangerously-bypass-approvals-and-sandbox"),
    "grok": ("--output-format", "stream-json", "--dangerously-skip-permissions"),
    "antigravity": ("--output-format", "json", "--dangerously-skip-permissions"),
    "deepseek": ("--profile", "headless", "--json", "--approval-policy", "never"),
    "kimi": ("--output-format", "stream-json", "--auto"),
    "qwen": ("--output-format", "stream-json", "--approval-mode", "yolo"),
}


def configured(profile):
    if isinstance(profile, LoginProfile):
        if get_provider(profile.type).keyring_login:
            # No per-profile directory. The native status probe runs after the
            # launcher's environment and network checks, never while listing.
            return True
        try:
            return bool(profile.credentials_path and any(Path(profile.credentials_path).expanduser().iterdir()))
        except OSError:
            return False
    secret = getattr(profile, get_provider(profile.type).secret_field)
    return bool(secret and secret.strip())


def profile_summary(name, record):
    profile = profile_from_dict(record)
    return {"name": name, "type": profile.type, "cli": get_cli_provider(profile.type).command,
            "configured": configured(profile), "installed": bool(launcher.find_command(profile.type))}


def turn_args(kind, prompt, *, model=None, effort=None, session=None, latest=False):
    """Use each CLI's machine-readable output so the caller can retain the session ID."""
    if not prompt.strip() or "\0" in prompt:
        raise ValueError("Provide a non-empty prompt without NUL bytes.")
    if session is not None and latest:
        raise ValueError("Choose either --session or --continue.")
    for option, value in (("model", model), ("effort", effort), ("session", session)):
        if value is not None and (not value.strip() or value.startswith("-") or not value.isprintable()):
            raise ValueError(f"Invalid --{option} value.")
    if kind not in _TURN_FLAGS:
        raise ValueError(f"No non-interactive adapter for {kind}.")
    options = list(_TURN_FLAGS[kind])
    if kind == "deepseek":
        if model or effort:
            raise ValueError("DeepSeek headless uses its configured model and effort. Omit --model and --effort.")
        if latest:
            raise ValueError("DeepSeek headless requires --session with the saved session ID.")
        if session:
            options += ["--session-id", session]
        return options + ["--", prompt]

    if model:
        options += ["--model", model]
    if kind == "codex":
        if effort:
            options += ["-c", "model_reasoning_effort=" + json.dumps(effort)]
        args = ["exec", "resume"] if session or latest else ["exec"]
        target = [session] if session else ["--last"] if latest else []
        return args + options + target + ["--", prompt]

    if effort:
        if kind in ("kimi", "qwen"):
            raise ValueError(f"{kind} has no portable --effort flag. Choose a configured model or omit --effort.")
        options += ["--reasoning-effort" if kind == "grok" else "--effort", effort]
    if session:
        flag = {"antigravity": "--conversation", "kimi": "--session"}.get(kind, "--resume")
        options += [flag, session]
    elif latest:
        options.append("--continue")

    # Bind the prompt to its option or put it after -- so even a task beginning
    # with a dash cannot become a child CLI flag.
    if kind == "claude":
        return options + ["-p", "--", prompt]
    flag = {"antigravity": "--print=", "grok": "--single="}.get(kind, "--prompt=")
    return options + [flag + prompt]
