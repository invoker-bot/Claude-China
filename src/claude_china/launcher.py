import json
import os
from pathlib import Path
import shlex
import sys
import shutil
import subprocess
from typing import List

from . import agent_purge
from .config_paths import profile_api_home
from .models import profile_from_dict, ApiProfile, LoginProfile, is_builtin_grok_api
from .grok import find_npm_installation
from .providers import PROVIDERS, get_provider, safety_app_id

ENV_MAP = {
    provider.id: {"env": dict(provider.env), "cmd": provider.command}
    for provider in PROVIDERS
}

CONFIG_DIR_ENV_VARS = {
    provider.id: provider.config_dir_env
    for provider in PROVIDERS if provider.config_dir_env
}

PROXY_ENV_VARS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "http_proxy",
    "https_proxy",
)

MANUAL_BROWSER_MARKER = "CLAUDEC_MANUAL_BROWSER_LOGIN"
PREVIOUS_BROWSER = "CLAUDEC_PREVIOUS_BROWSER"

MANAGED_ENV_VARS = frozenset(
    env_var
    for spec in ENV_MAP.values()
    for env_var in spec["env"]
) | frozenset(CONFIG_DIR_ENV_VARS.values()) | frozenset(PROXY_ENV_VARS) | frozenset(
    (MANUAL_BROWSER_MARKER, PREVIOUS_BROWSER, agent_purge.REAL_BIN)
) | frozenset(
    env_var for provider in PROVIDERS for env_var in provider.managed_env
)


def clear_managed_environment(env):
    """Remove environment variables managed by this tool."""
    if env.get(MANUAL_BROWSER_MARKER) == "1" and env.get("BROWSER") in (r"\\.\NUL", "/dev/null"):
        try:
            previous = json.loads(env.get(PREVIOUS_BROWSER, "null"))
        except (TypeError, ValueError):
            previous = None
        if isinstance(previous, str):
            env["BROWSER"] = previous
        else:
            env.pop("BROWSER", None)
    for env_var in list(env):
        # Windows child environments are case-insensitive, even when desktop
        # common_env supplied an ordinary dict with lowercase keys.
        if env_var in MANAGED_ENV_VARS or (sys.platform == "win32" and env_var.upper() in MANAGED_ENV_VARS):
            env.pop(env_var, None)


def prepare_environment(profile, base_env=None):
    """Prepare environment variables based on profile type and mode"""
    env = dict(os.environ if base_env is None else base_env)
    clear_managed_environment(env)
    ptype = profile.type

    if ptype not in ENV_MAP:
        raise ValueError(f"Unknown profile type '{ptype}'")

    spec = ENV_MAP[ptype]

    # Handle authentication based on profile type
    if isinstance(profile, LoginProfile):
        if profile.manual_browser_login and ptype != "claude":
            raise ValueError("Manual browser login currently supports Claude Code only")
        # Keyring-backed login uses the system account without changing HOME.
        config_dir_var = CONFIG_DIR_ENV_VARS.get(ptype)
        if config_dir_var:
            credentials_path = os.path.expanduser(profile.credentials_path)
            if not credentials_path:
                raise ValueError(f"Login profile '{profile.name or ptype}' is missing credentials_path")
            os.makedirs(credentials_path, exist_ok=True)
            # For codex: ensure config.toml exists with default openai provider
            # to prevent inheriting custom providers from ~/.codex/config.toml
            if ptype == "codex":
                config_toml = os.path.join(credentials_path, "config.toml")
                if not os.path.exists(config_toml):
                    with open(config_toml, "w", encoding="utf-8") as f:
                        f.write('model_provider = "openai"\n')
            env[config_dir_var] = credentials_path
        if profile.uses_manual_browser_login:
            # Claude Code prints a manual sign-in URL when its browser opener
            # fails. Use the OS null device, not a command in the user's PATH.
            env[PREVIOUS_BROWSER] = json.dumps(env.get("BROWSER"))
            env[MANUAL_BROWSER_MARKER] = "1"
            env["BROWSER"] = r"\\.\NUL" if sys.platform == "win32" else "/dev/null"
    elif isinstance(profile, ApiProfile):
        # API mode: set API environment variables.
        # Grok's public API is already the CLI default for API-key auth.
        # GROK_CLI_CHAT_PROXY_BASE_URL replaces the separate cli-chat-proxy
        # host, so an official api.x.ai URL must not be exported as that proxy.
        provider = get_provider(ptype)
        defaults = {}
        if provider.isolated_api_home:
            if not profile.api_key or any(char.isspace() or char == "\0" for char in profile.api_key):
                raise ValueError(f"{provider.display} API profile requires a non-empty, single-line api_key")
            env[provider.config_dir_env] = str(profile_api_home(ptype, profile.name).resolve())
            defaults = {"base_url": provider.official_base_url, "model": provider.default_model}
        for env_var, config_key in spec["env"].items():
            value = getattr(profile, config_key, None) or defaults.get(config_key)
            if not value:
                continue
            if env_var == "GROK_CLI_CHAT_PROXY_BASE_URL" and is_builtin_grok_api(value):
                continue
            env[env_var] = value
        if ptype == "codex":
            from .codex_auth import prepare_environment as prepare_codex_environment
            prepare_codex_environment(profile, env)
        if ptype == "glm":
            for key in list(env):
                if key == "ANTHROPIC_API_KEY" or (sys.platform == "win32" and key.upper() == "ANTHROPIC_API_KEY"):
                    env.pop(key)
            for tier in ("HAIKU", "SONNET", "OPUS", "FABLE"):
                env[f"ANTHROPIC_DEFAULT_{tier}_MODEL"] = env["ANTHROPIC_MODEL"]
            env["API_TIMEOUT_MS"] = "3000000"
            env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
        if provider.settings_provider:
            if not profile.api_key:
                raise ValueError(f"API profile '{profile.name or ptype}' is missing api_key")
            from .antigravity import validate_gemini_api
            validate_gemini_api()

    # Handle proxy (all modes)
    if profile.proxy:
        for env_var in PROXY_ENV_VARS:
            env[env_var] = profile.proxy

    # On Windows, enable PowerShell tool for Claude Code
    if sys.platform == "win32" and spec["cmd"] == "claude":
        env.setdefault("CLAUDE_CODE_USE_POWERSHELL_TOOL", "1")

    return env


def resolve_default_args(value) -> List[str]:
    """Normalize a profile's `default_args` field into List[str].

    Accepts:
      - None / "" / []  -> []
      - List[str]       -> returned as-is
      - str             -> shlex.split(value, posix=True)

    Raises TypeError on unsupported shapes so config bugs surface loudly.
    """
    if not value:
        return []
    if isinstance(value, list):
        return [str(x) for x in value]
    if isinstance(value, str):
        return shlex.split(value, posix=True)
    raise TypeError(
        f"default_args must be a list or string, got {type(value).__name__}"
    )


def merge_launch_args(
    extra_args: List[str],
    default_args,
    use_default_args: bool = True,
) -> List[str]:
    """Combine command-line extra_args with the profile's default_args.

    Design decision (Q3 = B): command-line args come first, profile defaults
    are appended last so they always win for "last-occurrence-wins" flags
    like `--model`. When use_default_args is False, defaults are skipped
    entirely (escape hatch via `--no-default-args`).

    Args:
        extra_args:        Args passed on the command line (already a list).
        default_args:      Raw value from profile (None | list | str).
        use_default_args:  When False, ignore default_args completely.

    Returns:
        Final argv list to pass to the underlying CLI.

    Helpful: call resolve_default_args() to normalize default_args first.
    """
    if not use_default_args:
        return list(extra_args)
    return list(extra_args) + resolve_default_args(default_args)


def find_executable(name, path=None):
    which = shutil.which if path is None else lambda command: shutil.which(command, path=path)
    if sys.platform == "win32":
        return which(f"{name}.cmd") or which(name)
    return which(name)


def resolve_executable_argv(command, name, npm_package):
    path = Path(command)
    if sys.platform != "win32" or path.suffix.lower() not in (".cmd", ".bat", ".ps1"):
        return [str(path)]
    # Avoid passing user arguments through the npm batch shell on Windows.
    modules = path.parent.parent if path.parent.name == ".bin" else path.parent / "node_modules"
    try:
        if not npm_package:
            raise ValueError()
        package = modules / npm_package
        metadata = json.loads((package / "package.json").read_text(encoding="utf-8"))
        entry = metadata.get("bin", {})
        relative = entry.get(name) if isinstance(entry, dict) else entry
        target = (package / relative).resolve(strict=True)
        if package.resolve() not in target.parents or not target.is_file():
            raise ValueError()
        if target.suffix.lower() == ".exe":
            return [str(target)]
        local_node = path.parent / "node.exe"
        node = str(local_node) if local_node.is_file() else shutil.which("node.exe")
        if not node:
            raise ValueError()
        return [node, str(target)]
    except (OSError, ValueError, TypeError, AttributeError):
        raise ValueError(f"无法识别 {name} 的 npm 启动脚本，请检查该 CLI 和 Node.js 的安装。") from None


def find_command(ptype):
    """Resolve the same installed CLI for both command-line and desktop entry."""
    if ptype not in ENV_MAP:
        raise ValueError(f"Unknown profile type '{ptype}'")
    cmd = ENV_MAP[ptype]['cmd']
    cmd_path = find_executable(cmd)
    if cmd_path:
        shim = os.path.normcase(agent_purge.shim_directory())
        if os.path.normcase(os.path.realpath(os.path.dirname(cmd_path))) == shim:
            # Find the actual executable so the profile can select its launch path.
            search_path = os.pathsep.join(
                directory for directory in os.get_exec_path()
                if os.path.normcase(os.path.realpath(directory.strip('"'))) != shim
            )
            cmd_path = find_executable(cmd, search_path)

    if ptype == "grok":
        installation = find_npm_installation()
        if installation:
            cmd_path = installation.command
    if ptype == "antigravity" and not cmd_path:
        if sys.platform == "win32":
            local = os.environ.get("LOCALAPPDATA")
            candidates = [os.path.join(local, "agy", "bin", "agy.exe")] if local else []
        else:
            candidates = [os.path.expanduser("~/.local/bin/agy")]
        cmd_path = next((path for path in candidates if os.path.isfile(path)), None)
    return cmd_path


def prepare_profile_command(profile, command, arguments, env, cwd=None, *, executable=None):
    """Share authentication and launch options between CLI and Desktop."""
    wrapper = []
    if profile.agent_purge:
        provider = get_provider(profile.type)
        if not provider.agent_purge_harness:
            raise ValueError(f"{provider.display} does not support agent-purge profile launches")
        wrapper = agent_purge.command_argv() + [provider.agent_purge_harness, "--"]
        # Some npm native shims use batch syntax that upstream rejects for
        # arguments containing spaces. Pin the resolved native executable.
        if (sys.platform == "win32" and len(command) == 1
                and Path(command[0]).name.lower() == provider.command + ".exe"):
            real_bin = command[0]
        else:
            real_bin = executable or find_command(profile.type)
        if not real_bin:
            raise ValueError(f"'{provider.command}' was not found on PATH")
        env[agent_purge.REAL_BIN] = real_bin
        if profile.type == "kimi" and env.get("KIMI_CODE_HOME"):
            env["KIMI_HOME"] = env["KIMI_CODE_HOME"]
    arguments = list(arguments)
    if isinstance(profile, LoginProfile) and get_provider(profile.type).keyring_login:
        from .antigravity import login_arguments
        arguments = login_arguments(arguments, cwd=cwd)
    if profile.type == "deepseek" and not arguments:
        arguments = ["web"]
    if isinstance(profile, ApiProfile) and profile.type == "qwen":
        arguments = ["--auth-type", "openai"] + arguments
    if isinstance(profile, ApiProfile) and profile.type == "codex":
        from .codex_auth import prepare_command
        arguments = prepare_command(profile, command, arguments, env, cwd=cwd)[len(command):]
    return (wrapper or list(command)) + arguments


def launch(profile_dict, extra_args, use_default_args=True, *, run_cli=None):
    """Launch normally, or hand the guarded argv and environment to a skills runner."""
    # Convert dict to dataclass
    profile = profile_from_dict(profile_dict)
    ptype = profile.type
    provider = get_provider(ptype)
    if ptype not in ENV_MAP:
        print(f"Error: unknown profile type '{ptype}'.")
        sys.exit(1)
    cmd = ENV_MAP[ptype]['cmd']
    cmd_path = find_command(ptype)

    if not cmd_path:
        print(f"Error: '{cmd}' not found in PATH. Install it first.")
        sys.exit(1)

    # Prepare environment
    try:
        env = prepare_environment(profile)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    from .desktop import config as desktop_config
    data = desktop_config.load_desktop_config()
    settings = desktop_config.get_safety_settings(data)
    purge_enabled = profile.agent_purge
    if purge_enabled:
        try:
            agent_purge.check_launch(provider, settings, data)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
    if settings.get("router_mode") is True:
        from .desktop import router
        from .desktop.platforms import get_backend
        backend = get_backend()
        try:
            if backend is None:
                raise router.RouterError("当前平台无法检查路由器模式。")
            router.check_ready("playwright", data, backend)
            env = router.direct_environment(env)
            app_id = safety_app_id(ptype)
            report = router.inspect(app_id, backend)
            if not router.allowed(report, settings):
                raise router.RouterError(report.get("reason", "无法确认网络环境。"))
            router.check_ready("playwright", data, backend)
            if desktop_config.launch_settings_changed(data, desktop_config.load_desktop_config()):
                raise router.RouterError("检测期间启动设置发生变化，请重试。")
        except router.RouterError as exc:
            print("安全检查未通过：" + str(exc), file=sys.stderr)
            sys.exit(1)
    from .desktop.playwright_guard import prepare_environment as guard_environment
    try:
        env = guard_environment(env, ensure_router_clear=cmd == 'claude')
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

    keyring_login = isinstance(profile, LoginProfile) and provider.keyring_login
    if keyring_login and extra_args and extra_args[0] in ("login", "logout"):
        # agy's account subcommands reject chat options such as --model.
        use_default_args = False
    final_args = merge_launch_args(extra_args, profile.default_args, use_default_args)
    full_cmd = [cmd_path] + final_args

    if settings.get('router_mode') is True and cmd == 'claude':
        from .desktop import playwright_guard, router_guardian
        from .desktop.terminal_host import resolve_cli_argv
        guardian = None
        released = False
        try:
            if sys.platform != 'win32':
                raise router_guardian.GuardError('Claude 路由器运行防护目前仅支持 Windows。')
            full_cmd, targets = router_guardian.cli_targets(resolve_cli_argv(ptype) + final_args, env, data)
            guardian = router_guardian.start('playwright', targets, report, settings, delegated=run_cli is not None)
            env = playwright_guard.prepare_router_environment(env)
            if run_cli is not None:
                result = run_cli(full_cmd, env)
            else:
                result = subprocess.run(full_cmd, env=env)
        except KeyboardInterrupt:
            sys.exit(130)
        except Exception:
            if guardian and run_cli is None:
                router_guardian.stop_session(guardian)
            print('无法启动 Claude 路由器运行防护，请检查管理员授权和程序路径。', file=sys.stderr)
            sys.exit(1)
        finally:
            if guardian is not None and run_cli is not None:
                released = router_guardian.finish_turn(guardian)
        if run_cli is not None:
            if not released and result.status in ('completed', 'needs_input'):
                # Keep the reply and session ID. Replaying an executed task can repeat edits.
                result.status = 'blocked'
                result.reason = 'router_guard_pending'
                result.error = 'The child returned but router guard release is unconfirmed. Do not repeat the task.'
            return result
        sys.exit(result.returncode)

    if sys.platform == "win32":
        from .desktop import cli_guard
        codex_api = ptype == "codex" and isinstance(profile, ApiProfile)
        if (run_cli is not None or cli_guard.enabled(data) or codex_api or purge_enabled
                or provider.isolated_api_home or keyring_login):
            from .desktop.terminal_host import resolve_cli_argv
            try:
                command = resolve_cli_argv(ptype)
                full_cmd, env = cli_guard.prepare(command + final_args, env, data)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                sys.exit(1)
            if cli_guard.enabled(data) and settings['enabled']:
                from .desktop import egress, safety
                from .desktop.platforms import get_backend
                from .desktop.platforms.base import AppStatus
                try:
                    tunnel = (egress._store().read().get('playwright') or {}).get('tunnel')
                    backend = get_backend()
                    if not tunnel or backend is None:
                        raise ValueError('missing tunnel')
                    app_id = safety_app_id(ptype)
                    status = AppStatus(app_id, True, True, full_cmd[0], full_cmd[0])
                    report = safety.inspect_environment(app_id, env, backend, status, tunnel=tunnel)
                except Exception:
                    print('安全检查未通过：无法确认指定 TUN 的出口地区。', file=sys.stderr)
                    sys.exit(1)
                if not safety.launch_allowed(report, settings):
                    print('安全检查未通过：' + report.get('reason', '无法确认出口地区。'), file=sys.stderr)
                    sys.exit(1)
                if desktop_config.launch_settings_changed(data, desktop_config.load_desktop_config()):
                    print('安全检查未通过：检测期间启动设置发生变化，请重试。', file=sys.stderr)
                    sys.exit(1)
            try:
                full_cmd = prepare_profile_command(profile, full_cmd[:len(command)], final_args, env,
                                                   executable=cmd_path)
                if (codex_api or purge_enabled) and desktop_config.launch_settings_changed(data, desktop_config.load_desktop_config()):
                    raise ValueError('检测期间启动设置发生变化，请重试。')
                if run_cli is not None:
                    return run_cli(full_cmd, env)
                result = subprocess.run(full_cmd, env=env)
                sys.exit(result.returncode)
            except (OSError, ValueError) as exc:
                print(f"Error: {exc}", file=sys.stderr)
                sys.exit(1)
            except KeyboardInterrupt:
                sys.exit(130)
            return
        _, env = cli_guard.prepare(full_cmd, env, data)
        # On Windows, ensure UTF-8 console encoding (fixes mojibake/encoding issues
        # in PowerShell when launching AI editors like claude, codex, grok, agy).
        # PowerShell defaults to UTF-16LE; we wrap the launch in PowerShell
        # to set OutputEncoding to UTF8 so the child process inherits a UTF-8 console.
        ps_script = (
            '$OutputEncoding = [console]::OutputEncoding = [Text.Encoding]::UTF8; '
            f'& {shlex.join(full_cmd)}'
        )
        ps_cmd = f'powershell.exe -NoProfile -Command "{ps_script}"'
        try:
            result = subprocess.run(ps_cmd, env=env, shell=True)
            sys.exit(result.returncode)
        except KeyboardInterrupt:
            sys.exit(130)
    else:
        # Pass the complete environment so removed profile variables do not
        # leak back in from the launcher process.
        try:
            full_cmd = prepare_profile_command(profile, [cmd_path], final_args, env, executable=cmd_path)
            if ((purge_enabled or (ptype == "codex" and isinstance(profile, ApiProfile)))
                    and desktop_config.launch_settings_changed(data, desktop_config.load_desktop_config())):
                raise ValueError('检测期间启动设置发生变化，请重试。')
            if run_cli is not None:
                return run_cli(full_cmd, env)
            os.execvpe(full_cmd[0], full_cmd, env)
        except (OSError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
