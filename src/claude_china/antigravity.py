import json
import os
from pathlib import Path
import subprocess
import tempfile

from .config_paths import settings_lock


MAX_SETTINGS_BYTES = 1024 * 1024


def settings_path():
    return Path.home() / ".gemini" / "antigravity-cli" / "settings.json"


def read_settings(path=None):
    path = path or settings_path()
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_SETTINGS_BYTES + 1)
    except FileNotFoundError:
        return {}
    if len(raw) > MAX_SETTINGS_BYTES:
        raise ValueError("Antigravity CLI settings are too large to read safely")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeError):
        raise ValueError(f"Antigravity CLI settings are invalid: {path}") from None
    if not isinstance(data, dict):
        raise ValueError(f"Antigravity CLI settings must be a JSON object: {path}")
    return data


def login_arguments(arguments, cwd=None):
    """Select native account auth for this agy process, including login --status."""
    args = list(arguments)
    # agy uses only the last --settings, even when an earlier one selects auth.
    # Keep other inline overrides and never put the contents of a settings file
    # on the command line.
    flags = args[:args.index("--")] if "--" in args else args
    for index in range(len(flags) - 1, -1, -1):
        flag, separator, value = flags[index].partition("=")
        if flag not in ("--settings", "-settings"):
            continue
        end = index + 1
        if not separator:
            if end == len(flags):
                raise ValueError("Expected a JSON object or file after --settings.")
            value = flags[end]
            end += 1
        if not value.startswith("{"):
            path = Path(cwd or os.curdir) / value
            if read_settings(path).get("modelProvider") != "":
                raise ValueError('For Antigravity login, include "modelProvider": "" in the --settings file.')
            return args
        try:
            settings = json.loads(value)
        except ValueError:
            raise ValueError("Invalid Antigravity CLI --settings JSON.") from None
        if settings.get("modelProvider", "") != "":
            raise ValueError("Antigravity login cannot use another modelProvider.")
        settings["modelProvider"] = ""
        args[index:end] = ["--settings", json.dumps(settings, separators=(",", ":"))]
        return args
    return ["--settings", '{"modelProvider":""}', *args]


def login_status(executable, env, timeout):
    """Use agy's non-interactive check without capturing account details."""
    return subprocess.run(
        [executable, *login_arguments(["login", "--status"])],
        env=dict(env, AGY_CLI_DISABLE_AUTO_UPDATE="true"),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=timeout,
    ).returncode


def configure_gemini_api():
    path = settings_path()
    with settings_lock(path):
        data = read_settings()
        data["modelProvider"] = "gemini"
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                             prefix=".settings-", suffix=".tmp", delete=False) as stream:
                temporary = stream.name
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)
    return path


def validate_gemini_api():
    path = settings_path()
    if read_settings().get("modelProvider") != "gemini":
        raise ValueError(
            f"Antigravity CLI API profiles require modelProvider=gemini in {path}. "
            "Run 'claudec configure antigravity' or save the profile in the desktop app."
        )
