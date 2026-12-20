"""Build a single non-interactive CLI turn for a saved profile."""

import json
from pathlib import Path

from .. import launcher
from ..models import LoginProfile, profile_from_dict
from ..providers import get_cli_provider, get_provider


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
    if kind == "deepseek":
        if model or effort:
            raise ValueError("DeepSeek headless uses its configured model and effort. Omit --model and --effort.")
        if latest:
            raise ValueError("DeepSeek headless requires --session with the saved session ID.")
        args = ["--profile", "headless", "--json"]
        if session:
            args += ["--session-id", session]
        return args + ["--", prompt]

    options = ["--model", model] if model else []
    if kind == "codex":
        if effort:
            options += ["-c", "model_reasoning_effort=" + json.dumps(effort)]
        args = ["exec", "resume"] if session or latest else ["exec"]
        target = [session] if session else ["--last"] if latest else []
        return args + ["--json"] + options + target + ["--", prompt]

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
        return ["--output-format", "json"] + options + ["-p", "--", prompt]
    if kind == "antigravity":
        return ["--output-format", "json"] + options + ["--print=" + prompt]
    if kind in ("grok", "kimi", "qwen"):
        flag = "--single=" if kind == "grok" else "--prompt="
        return ["--output-format", "stream-json"] + options + [flag + prompt]
    raise ValueError(f"No non-interactive adapter for {kind}.")
