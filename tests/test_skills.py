import json
from pathlib import Path
from unittest.mock import ANY, Mock

import pytest
import yaml
from typer.testing import CliRunner

from src.claude_china import cli, config, launcher
from src.claude_china.providers import provider_ids
from src.claude_china.skills.results import TurnResult


@pytest.fixture
def runner(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.yaml")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(launcher, "find_command", lambda kind: "/bin/" + kind)
    return CliRunner()


@pytest.fixture
def launch(runner, monkeypatch):
    mock = Mock(return_value=TurnResult("completed", reply="done", exit_code=0))
    monkeypatch.setattr(launcher, "launch", mock)
    config.save_config({"profiles": {
        f"my {kind}": {"name": f"my {kind}", "type": kind, "mode": "api",
                      "token" if kind == "claude" else "api_key": "test-secret",
                      "default_args": ["--model", "unwanted"]}
        for kind in provider_ids()
    }})
    return mock


def test_install_bundled_skill_without_profile_and_protect_local_edits(runner, tmp_path):
    args = ["skills", "install"]
    root = tmp_path / ".agents" / "skills" / "claudec-delegate"
    result = runner.invoke(cli.app, args)
    assert result.exit_code == 0, result.output
    doc = (root / "SKILL.md").read_text(encoding="utf-8")
    assert yaml.safe_load(doc.split("---")[1])["name"] == root.name
    assert (root / "agents/openai.yaml").is_file()
    ref = root / "references/cli.md"
    assert ref.is_file()
    assert runner.invoke(cli.app, args).exit_code == 0
    ref.write_text("local edit", encoding="utf-8")
    assert runner.invoke(cli.app, args).exit_code != 0
    assert ref.read_text(encoding="utf-8") == "local edit"
    extra = root / "mine.md"
    extra.write_text("keep", encoding="utf-8")
    assert runner.invoke(cli.app, args + ["--force"]).exit_code == 0
    assert ref.read_text(encoding="utf-8") != "local edit"
    assert extra.read_text(encoding="utf-8") == "keep"
    assert not config.CONFIG_FILE.exists()


def test_install_in_callers_custom_directory(runner, tmp_path):
    parent = tmp_path / "caller folder" / "skills"
    result = runner.invoke(cli.app, ["skills", "install", "--dir", str(parent)])
    assert result.exit_code == 0, result.output
    assert (parent / "claudec-delegate/SKILL.md").is_file()


def test_force_does_not_follow_a_link_outside_installed_skill(runner, tmp_path):
    parent = tmp_path / "skills"
    root = parent / "claudec-delegate"
    root.mkdir(parents=True)
    original = tmp_path / "other.md"
    original.write_text("unrelated", encoding="utf-8")
    try:
        (root / "SKILL.md").symlink_to(original)
    except OSError:
        pytest.skip("Creating symbolic links unavailable")
    result = runner.invoke(cli.app, ["skills", "install", "--dir", str(parent), "--force"])
    assert result.exit_code != 0
    assert original.read_text(encoding="utf-8") == "unrelated"
    assert not (root / "agents").exists()


def test_profiles_json_omits_credentials_and_unrelated_settings(runner, launch):
    data = config.load_config()
    data["profiles"]["my claude"].update(proxy="https://private.example", base_url="https://private.example")
    config.save_config(data)
    result = runner.invoke(cli.app, ["skills", "profiles"])
    assert result.exit_code == 0, result.output
    profiles = json.loads(result.output)
    assert {p["type"] for p in profiles} == set(provider_ids())
    assert all(set(p) == {"name", "type", "cli", "configured", "installed"} for p in profiles)
    assert all(p["configured"] and p["installed"] for p in profiles)
    assert "private.example" not in result.output and "test-secret" not in result.output
    launch.assert_not_called()


@pytest.mark.parametrize("route", ["new", "resume", "latest"])
@pytest.mark.parametrize("kind,flags,session,prompt", [
    ("claude", ["--output-format", "json", "--dangerously-skip-permissions"],
     ["--resume", "abc"], ["-p", "--", "task"]),
    ("glm", ["--output-format", "json", "--dangerously-skip-permissions"],
     ["--resume", "abc"], ["-p", "--", "task"]),
    ("codex", ["--json", "--dangerously-bypass-approvals-and-sandbox"], ["abc"], ["--", "task"]),
    ("grok", ["--output-format", "stream-json", "--dangerously-skip-permissions"],
     ["--resume", "abc"], ["--single=task"]),
    ("antigravity", ["--output-format", "json", "--dangerously-skip-permissions"],
     ["--conversation", "abc"], ["--print=task"]),
    ("deepseek", ["--profile", "headless", "--json", "--approval-policy", "never"],
     ["--session-id", "abc"], ["--", "task"]),
    ("kimi", ["--output-format", "stream-json", "--auto"], ["--session", "abc"], ["--prompt=task"]),
    ("qwen", ["--output-format", "stream-json", "--approval-mode", "yolo"],
     ["--resume", "abc"], ["--prompt=task"]),
])
def test_call_skips_approvals_and_profile_defaults(runner, launch, kind, flags, session, prompt, route):
    args = ["skills", "call", f"my {kind}", "-p", "task"]
    target = []
    if route == "resume":
        args += ["--session", "abc"]
        target = session
    elif route == "latest":
        args.append("--continue")
        target = ["--last" if kind == "codex" else "--continue"]
    result = runner.invoke(cli.app, args)
    if kind == "deepseek" and route == "latest":
        assert json.loads(result.stdout)["reason"] == "invalid_options"
        launch.assert_not_called()
        return
    assert result.exit_code == 0, result.output
    expected = flags + target + prompt
    if kind == "codex":
        expected = (["exec"] if route == "new" else ["exec", "resume"]) + expected
    launch.assert_called_once_with(config.load_config()["profiles"][f"my {kind}"], expected,
                                   use_default_args=False, run_cli=ANY)


@pytest.mark.parametrize("kind,effort", [
    ("claude", "--effort"), ("glm", "--effort"), ("antigravity", "--effort"),
    ("grok", "--reasoning-effort"), ("codex", "-c"), ("kimi", None), ("qwen", None),
])
def test_call_passes_model_effort_and_latest_session(runner, launch, kind, effort):
    args = ["skills", "call", f"my {kind}", "-m", "chosen", "--continue", "-p", "-"]
    if effort:
        args += ["--effort", "high"]
    task = 'Check "two words"\n保留空格 & $variables'
    result = runner.invoke(cli.app, args, input=task)
    assert result.exit_code == 0, result.output
    argv = launch.call_args.args[1]
    assert argv[argv.index("--model") + 1] == "chosen"
    assert argv[-1].endswith(task)
    if kind == "codex":
        assert argv[:2] == ["exec", "resume"] and "--last" in argv
        assert "--dangerously-bypass-approvals-and-sandbox" in argv
        assert argv[argv.index("-c") + 1] == 'model_reasoning_effort="high"'
    else:
        assert "--continue" in argv
        if effort:
            assert argv[argv.index(effort) + 1] == "high"


@pytest.mark.parametrize("args", [
    ["missing"], ["my deepseek", "--model", "x"],
    ["my deepseek", "--effort", "high"], ["my kimi", "--effort", "high"],
    ["my qwen", "--effort", "high"], ["my codex", "--session", "abc", "--continue"],
    ["my codex", "--session", "--last"], ["my claude", "--model", "--help"],
])
def test_invalid_calls_never_launch(runner, launch, args):
    result = runner.invoke(cli.app, ["skills", "call", *args, "-p", "task"])
    assert result.exit_code != 0
    launch.assert_not_called()


def test_missing_credentials_fail_closed_for_calls(runner, launch, tmp_path):
    config.save_config({"profiles": {
        "empty": {"type": "claude", "name": "empty", "mode": "api"},
        "unready": {"type": "codex", "name": "unready", "mode": "login",
                    "credentials_path": str(tmp_path / "absent")},
    }})
    result = runner.invoke(cli.app, ["skills", "profiles"])
    assert not any(p["configured"] for p in json.loads(result.output))
    for name in ("empty", "unready"):
        result = runner.invoke(cli.app, ["skills", "call", name, "-p", "task"])
        assert result.exit_code != 0
    launch.assert_not_called()


@pytest.mark.parametrize("prompt", ["private prompt", "-"])
def test_dry_run_skips_stdin_and_does_not_launch_or_print_secrets_or_prompt(runner, launch, prompt):
    # Invalid UTF-8 would fail if the preview tried to read the prompt.
    args = ["skills", "call", "my codex", "-p", prompt, "--dry-run"]
    result = runner.invoke(cli.app, args, input=b"\xff")
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["args"] == [
        "exec", "--json", "--dangerously-bypass-approvals-and-sandbox", "--", "<prompt>",
    ]
    assert "private prompt" not in result.output and "test-secret" not in result.output
    launch.assert_not_called()


@pytest.mark.parametrize("args", [["profiles"], ["call", "broken", "-p", "task"]])
def test_invalid_yaml_does_not_print_profile_contents(runner, args):
    config.CONFIG_FILE.write_text("profiles: [private-key", encoding="utf-8")
    result = runner.invoke(cli.app, ["skills", *args])
    assert result.exit_code == 1
    assert "Cannot read profiles" in result.output
    assert "private-key" not in result.output


@pytest.mark.parametrize("via_stdin", [False, True], ids=["argv", "utf8-stdin"])
def test_windows_call_forwards_prompt_as_data_and_propagates_child_exit(runner, monkeypatch, via_stdin):
    from src.claude_china.desktop import cli_guard, config as desktop_config, playwright_guard, terminal_host

    record = {"name": "work", "type": "claude", "mode": "api", "token": "example",
              "default_args": ["--model", "unwanted"]}
    config.save_config({"profiles": {"work": record}})
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    monkeypatch.setattr(desktop_config, "load_desktop_config", lambda: {})
    monkeypatch.setattr(playwright_guard, "prepare_environment", lambda env, **kwargs: env)
    monkeypatch.setattr(terminal_host, "resolve_cli_argv", lambda kind: ["node.exe", "cli.js"])
    monkeypatch.setattr(cli_guard, "enabled", lambda data: False)
    from src.claude_china.skills import runner as child_runner
    run = Mock(return_value=TurnResult("failed", reason="child_error", exit_code=7))
    monkeypatch.setattr(child_runner, "run_child", run)
    task = (
        r"""--help & "key: value" | '中文：值' at C:\new folder\test.yaml:12"""
        "\n"
        r'  Keep $HOME, `date`, \n and {"key": "a: b"} literal.'
    )

    args = ["skills", "call", "work", "-p", "-" if via_stdin else task]
    result = runner.invoke(cli.app, args, input=task.encode("utf-8") if via_stdin else None)

    assert result.exit_code == 7, result.output
    run.assert_called_once()
    assert run.call_args.args[0] == ["node.exe", "cli.js", "--output-format", "json",
                                     "--dangerously-skip-permissions", "-p", "--", task]
    assert not run.call_args.kwargs.get("shell")
    assert run.call_args.args[1]["ANTHROPIC_AUTH_TOKEN"] == "example"
    assert json.loads(result.stdout)["exit_code"] == 7
