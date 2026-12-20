import json
import os
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from src.claude_china import cli, upgrades
from src.claude_china.cli import UPGRADE_PACKAGES
from src.claude_china.providers import get_provider


def mock_deepseek_release(monkeypatch, node_version):
    def check_output(command, **kwargs):
        if command in ('npm --version', ['npm', '--version']):
            return '11.19.1\n'
        if command == ['node', '--version']:
            return f'v{node_version}\n'
        assert command[0] in ('npm', 'npm.cmd')
        assert command[1:] == ['view', '@deepseek-ai/dsh@latest', 'version', 'engines', '--json']
        return json.dumps({'version': '0.3.0-rc.4', 'engines': {'node': '^24.22.3 || >=26.13.1'}})

    monkeypatch.setattr(cli.subprocess, 'check_output', check_output)


@pytest.fixture(autouse=True)
def verified_commands(monkeypatch):
    monkeypatch.setattr(cli, '_verify_cli', lambda kind, env: 'fixture-version')
    monkeypatch.setattr(upgrades, 'ensure_not_running', lambda kind: None)
    monkeypatch.setattr(cli, '_upgrade_native', lambda provider, env: SimpleNamespace(returncode=0))
    monkeypatch.setattr(cli, 'upgrade_zcode', lambda env: 'fixture-version')
    monkeypatch.setattr(cli.subprocess, 'check_output', lambda *args, **kwargs: '11.0.0\n')



@pytest.fixture(autouse=True)
def installed_grok(monkeypatch, tmp_path):
    installation = SimpleNamespace(command=str(tmp_path / "npm-grok"), version="1.0.46")
    monkeypatch.setattr(cli, "find_npm_installation", lambda: installation)
    monkeypatch.setattr(cli, "load_config", lambda: {"profiles": {}})
    checks = []
    monkeypatch.setattr(cli, "check_grok_version", lambda command, env, version: checks.append((command, env, version)))
    return installation, checks


def test_upgrade_packages_use_official_grok_cli_instead_of_gemini():
    assert "@xai-official/grok" in UPGRADE_PACKAGES
    assert "@google/gemini-cli" not in UPGRADE_PACKAGES


@pytest.mark.parametrize("platform", ["win32", "linux", "darwin"])
def test_upgrade_refreshes_each_grok_login_home(monkeypatch, tmp_path, platform, installed_grok):
    homes = [str(tmp_path / "account-a"), str(tmp_path / "account-b")]
    monkeypatch.setattr(cli.sys, "platform", platform)
    monkeypatch.setenv("GROK_HOME", homes[0])
    monkeypatch.setattr(cli, "load_config", lambda: {
        "profiles": {
            "grok-a": {"type": "grok", "mode": "login", "credentials_path": homes[0]},
            "grok-b": {"type": "grok", "mode": "login", "credentials_path": homes[1]},
            "grok-api": {"type": "grok", "mode": "api"},
            "claude": {"type": "claude", "mode": "login", "credentials_path": str(tmp_path / "claude")},
        },
    })
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(cli.subprocess, "run", run)

    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=["grok"])

    assert exc.value.code == 0
    assert len(calls) == 3
    assert "GROK_HOME" not in calls[0][1]["env"]
    assert [call[1]["env"]["GROK_HOME"] for call in calls[1:]] == homes
    allow_grok = "--allow-scripts=@xai-official/grok"
    install_args = ["install", "-g", "--ignore-scripts=false", allow_grok, "@xai-official/grok"]
    if platform == "win32":
        assert calls[0][0] == " ".join(["npm", *install_args])
        assert all(call[1]["shell"] for call in calls)
        assert [call[0] for call in calls[1:]] == ["npm rebuild -g --ignore-scripts=false --foreground-scripts " + allow_grok + " @xai-official/grok"] * 2
    else:
        assert calls[0][0] == ["npm", *install_args]
        assert [call[0] for call in calls[1:]] == [["npm", "rebuild", "-g", "--ignore-scripts=false", "--foreground-scripts", allow_grok, "@xai-official/grok"]] * 2
    installation, checks = installed_grok
    binary_name = "grok.exe" if platform == "win32" else "grok"
    assert [check[0] for check in checks] == [
        installation.command,
        os.path.join(os.path.expanduser("~/.grok"), "bin", binary_name),
        os.path.join(homes[0], "bin", binary_name),
        os.path.join(homes[1], "bin", binary_name),
    ]
    assert all(check[2] == "1.0.46" for check in checks)
    assert os.environ["GROK_HOME"] == homes[0]


def test_upgrade_expands_and_deduplicates_grok_login_homes(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    home = str(tmp_path / "account-a")
    monkeypatch.setattr(cli, "load_config", lambda: {
        "profiles": {
            "grok-a": {"type": "grok", "mode": "login", "credentials_path": "~/account-a"},
            "grok-alias": {"type": "grok", "mode": "login", "credentials_path": home},
            "grok-default": {"type": "grok", "mode": "login", "credentials_path": "~/.grok"},
        },
    })
    calls = []

    def run(command, **kwargs):
        calls.append(kwargs["env"].get("GROK_HOME"))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(cli.subprocess, "run", run)

    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=["grok"])

    assert exc.value.code == 0
    assert calls == [None, os.path.expanduser("~/account-a")]


def test_upgrade_without_grok_login_profiles_only_installs_packages(monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: {"profiles": {}})
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(cli.subprocess, "run", run)

    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=["grok"])

    assert exc.value.code == 0
    assert len(calls) == 1


def test_upgrade_stops_when_global_install_fails(monkeypatch):
    monkeypatch.setattr(cli.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=7))

    def unexpected_load():
        pytest.fail("Profiles must not be refreshed after a failed package install")

    monkeypatch.setattr(cli, "load_config", unexpected_load)

    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=["grok"])

    assert exc.value.code == 7


def test_upgrade_reports_grok_home_refresh_failure(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "load_config", lambda: {
        "profiles": {
            "grok-a": {"type": "grok", "mode": "login", "credentials_path": str(tmp_path / "account-a")},
        },
    })
    results = iter([0, 9])
    monkeypatch.setattr(cli.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=next(results)))

    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=["grok"])

    assert exc.value.code == 9
    assert "grok-a" in capsys.readouterr().err


def test_upgrade_rejects_successful_rebuild_that_leaves_profile_binary_old(monkeypatch, tmp_path, capsys):
    home = str(tmp_path / "account-a")
    monkeypatch.setattr(cli, "load_config", lambda: {"profiles": {
        "grok-a": {"type": "grok", "mode": "login", "credentials_path": home},
    }})
    monkeypatch.setattr(cli.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0))

    def check(command, env, version):
        if env.get("GROK_HOME") == home:
            raise RuntimeError("Grok CLI is still 0.2.118; expected 1.0.46")

    monkeypatch.setattr(cli, "check_grok_version", check, raising=False)
    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=["grok"])
    assert exc.value.code == 1
    assert "0.2.118" in capsys.readouterr().err


def test_upgrade_rejects_stale_default_binary(monkeypatch, capsys, installed_grok):
    monkeypatch.setattr(cli.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0))
    installation, _ = installed_grok

    def check(command, env, version):
        if command != installation.command:
            raise RuntimeError("Grok CLI is still 0.2.118; expected 1.0.46")

    monkeypatch.setattr(cli, "check_grok_version", check, raising=False)
    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=["grok"])
    assert exc.value.code == 1
    assert "0.2.118" in capsys.readouterr().err


def test_upgrade_fails_when_npm_installation_cannot_be_found(monkeypatch, capsys):
    monkeypatch.setattr(cli.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0))
    monkeypatch.setattr(cli, "find_npm_installation", lambda: None, raising=False)
    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=["grok"])
    assert exc.value.code == 1
    assert "npm" in capsys.readouterr().err


@pytest.mark.parametrize('version, expected', [
    ('11.19.1\n', ['--allow-scripts=@anthropic-ai/claude-code,@openai/codex']),
    ('10.9.4\n', []),
    ('unknown\n', []),
])
def test_npm_script_permissions_require_npm_11(monkeypatch, version, expected):
    monkeypatch.setattr(cli.subprocess, 'check_output', lambda *args, **kwargs: version)
    assert cli._npm_script_permissions(['@anthropic-ai/claude-code', '@openai/codex'], {}) == expected


def test_npm_script_permissions_tolerate_version_check_failure(monkeypatch):
    monkeypatch.setattr(cli.subprocess, 'check_output', Mock(side_effect=OSError('npm unavailable')))
    assert cli._npm_script_permissions(['@openai/codex'], {}) == []


def test_upgrade_can_select_only_requested_npm_tools(monkeypatch):
    calls = []
    discover = Mock(side_effect=AssertionError('explicit tools do not need installation detection'))
    monkeypatch.setattr(cli, '_installed_upgrade_providers', discover)
    monkeypatch.setattr(cli.subprocess, 'run', lambda *args, **kwargs: calls.append(args[0]) or SimpleNamespace(returncode=0))
    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=['claude', 'codex'])
    assert exc.value.code == 0
    assert len(calls) == 1
    command = calls[0] if isinstance(calls[0], list) else calls[0].split()
    assert '@anthropic-ai/claude-code' in command and '@openai/codex' in command
    assert '@xai-official/grok' not in command


@pytest.fixture
def local_upgrade_paths(monkeypatch, tmp_path):
    prefix = tmp_path / 'npm'
    npm_bin = prefix if cli.sys.platform == 'win32' else prefix / 'bin'
    modules = prefix / ('node_modules' if cli.sys.platform == 'win32' else 'lib/node_modules')
    native_bin = tmp_path / 'native'
    zcode_bin = tmp_path / 'zcode'

    def make_command(directory, name, *, npm=False):
        suffix = ('.cmd' if npm else '.exe') if cli.sys.platform == 'win32' else ''
        binary = directory / (name + suffix)
        binary.parent.mkdir(parents=True, exist_ok=True)
        binary.touch()
        binary.chmod(0o755)

    def add_npm_cli(kind):
        provider = get_provider(kind)
        make_command(npm_bin, provider.command, npm=True)
        package = modules / provider.npm_package / 'package.json'
        package.parent.mkdir(parents=True)
        package.write_text(json.dumps({'name': provider.npm_package, 'version': '1.2.3'}), encoding='utf-8')

    make_command(npm_bin, 'npm', npm=True)
    monkeypatch.setenv('PATH', os.pathsep.join([str(native_bin), str(npm_bin)]))
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('USERPROFILE', str(tmp_path))
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.setenv('ZCODE_DIST_BIN_DIR', str(zcode_bin))
    prefix_lookup = Mock(return_value=SimpleNamespace(returncode=0, stdout=str(prefix)))
    monkeypatch.setattr(upgrades.subprocess, 'run', prefix_lookup)
    return SimpleNamespace(native_bin=native_bin, zcode_bin=zcode_bin, make_command=make_command,
                           add_npm_cli=add_npm_cli, prefix_lookup=prefix_lookup)


def test_default_upgrade_only_updates_existing_installations(monkeypatch, local_upgrade_paths):
    mock_deepseek_release(monkeypatch, '24.22.3')
    paths = local_upgrade_paths
    paths.add_npm_cli('deepseek')
    paths.add_npm_cli('codex')
    paths.make_command(paths.native_bin, 'codex', npm=True)
    paths.make_command(paths.native_bin, 'qwen')
    paths.make_command(paths.native_bin, 'agy')
    paths.make_command(paths.zcode_bin, 'zcode')
    npm = Mock(return_value=SimpleNamespace(returncode=0))
    native = Mock(return_value=SimpleNamespace(returncode=0))
    zcode = Mock(return_value='fixture-version')
    monkeypatch.setattr(cli, '_run_npm', npm)
    monkeypatch.setattr(cli, '_upgrade_native', native)
    monkeypatch.setattr(cli, 'upgrade_zcode', zcode)

    result = CliRunner().invoke(cli.app, ['upgrade'])

    assert result.exit_code == 0, result.output
    assert 'Upgrading antigravity, deepseek, zcode...' in result.output
    npm.assert_called_once()
    assert npm.call_args.args[0][3:] == ['--allow-scripts=@deepseek-ai/dsh', '@deepseek-ai/dsh@latest']
    native.assert_called_once()
    assert native.call_args.args[0].id == 'antigravity'
    zcode.assert_called_once()
    paths.prefix_lookup.assert_called_once()


def test_default_upgrade_keeps_incompatible_deepseek_out_of_npm_batch(monkeypatch, local_upgrade_paths):
    local_upgrade_paths.add_npm_cli('deepseek')
    local_upgrade_paths.add_npm_cli('codex')
    mock_deepseek_release(monkeypatch, '24.22.1')
    npm = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(cli, '_run_npm', npm)

    result = CliRunner().invoke(cli.app, ['upgrade'])

    assert result.exit_code == 0, result.output
    assert 'WARNING: Skipping DeepSeek Harness' in result.output
    assert '24.22.1' in result.output and '^24.22.3 || >=26.13.1' in result.output
    assert 'Upgrading codex...' in result.output
    assert 'DeepSeek Harness: fixture-version' not in result.output
    npm.assert_called_once()
    assert npm.call_args.args[0][3:] == ['--allow-scripts=@openai/codex', '@openai/codex']


def test_default_upgrade_with_only_incompatible_deepseek_warns_on_stderr(monkeypatch, local_upgrade_paths, capsys):
    local_upgrade_paths.add_npm_cli('deepseek')
    mock_deepseek_release(monkeypatch, '25.0.0')
    install = Mock()
    monkeypatch.setattr(cli, '_upgrade_selected', install)

    with pytest.raises(SystemExit) as exc:
        cli.upgrade()

    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert 'WARNING: Skipping DeepSeek Harness' in captured.err
    assert 'incompatible' in captured.err
    assert 'Node.js 25.0.0' in captured.err and '^24.22.3 || >=26.13.1' in captured.err
    assert 'claudec upgrade deepseek' in captured.err
    assert not captured.out
    install.assert_not_called()


def test_explicit_deepseek_upgrade_reports_incompatible_node_before_install(monkeypatch):
    mock_deepseek_release(monkeypatch, '26.13.0')
    npm = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(cli, '_run_npm', npm)

    result = CliRunner().invoke(cli.app, ['upgrade', 'deepseek'])

    assert result.exit_code == 1, result.output
    assert 'DeepSeek Harness' in result.output and '0.3.0-rc.4' in result.output
    assert '26.13.0' in result.output and '^24.22.3 || >=26.13.1' in result.output
    assert 'claudec upgrade deepseek' in result.output
    npm.assert_not_called()


def test_explicit_deepseek_upgrade_installs_tag_with_unversioned_script_permissions(monkeypatch):
    mock_deepseek_release(monkeypatch, '26.13.1')
    npm = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(cli, '_run_npm', npm)

    result = CliRunner().invoke(cli.app, ['upgrade', 'deepseek', 'kimi'])

    assert result.exit_code == 0, result.output
    npm.assert_called_once()
    assert npm.call_args.args[0][3:] == [
        '--allow-scripts=@deepseek-ai/dsh,@moonshot-ai/kimi-code',
        '@deepseek-ai/dsh@latest', '@moonshot-ai/kimi-code',
    ]


@pytest.mark.parametrize('response', [
    subprocess.CalledProcessError(1, 'npm view'),
    subprocess.TimeoutExpired('npm view', 20),
    'not JSON',
])
def test_deepseek_metadata_failures_do_not_force_install(monkeypatch, response):
    monkeypatch.setattr(cli.subprocess, 'check_output', Mock(side_effect=[response]))
    npm = Mock()
    monkeypatch.setattr(cli, '_run_npm', npm)

    result = CliRunner().invoke(cli.app, ['upgrade', 'deepseek'])

    assert result.exit_code == 1, result.output
    assert 'npm view @deepseek-ai/dsh@latest engines' in result.output
    npm.assert_not_called()


def test_excluded_deepseek_does_not_query_registry(monkeypatch, local_upgrade_paths):
    local_upgrade_paths.add_npm_cli('deepseek')
    check = Mock(side_effect=AssertionError('excluded CLI must not be checked'))
    monkeypatch.setattr(cli.subprocess, 'check_output', check)

    result = CliRunner().invoke(cli.app, ['upgrade', '--exclude', 'deepseek'])

    assert result.exit_code == 0, result.output
    check.assert_not_called()


def test_default_upgrade_with_no_installed_tools_is_a_no_op(monkeypatch, local_upgrade_paths):
    install = Mock()
    monkeypatch.setattr(cli, '_upgrade_selected', install)

    result = CliRunner().invoke(cli.app, ['upgrade'])

    assert result.exit_code == 0, result.output
    assert 'No installed CLI tools to upgrade.' in result.output
    install.assert_not_called()


def test_upgrade_exclusions_preserve_other_installed_tools(monkeypatch, local_upgrade_paths):
    paths = local_upgrade_paths
    paths.add_npm_cli('claude')
    paths.add_npm_cli('grok')
    paths.make_command(paths.native_bin, 'agy')
    npm = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(cli, '_run_npm', npm)
    native = []
    monkeypatch.setattr(cli, '_upgrade_native', lambda provider, env: native.append(provider.id) or SimpleNamespace(returncode=0))
    with pytest.raises(SystemExit) as exc:
        cli.upgrade(exclude=['grok'])
    assert exc.value.code == 0
    assert native == ['antigravity']
    npm.assert_called_once()
    assert npm.call_args.args[0][3:] == ['--allow-scripts=@anthropic-ai/claude-code', '@anthropic-ai/claude-code']


def test_upgrade_native_tool_does_not_run_npm(monkeypatch):
    run = Mock(side_effect=AssertionError('npm must not run'))
    monkeypatch.setattr(cli.subprocess, 'run', run)
    native = []
    monkeypatch.setattr(cli, '_upgrade_native', lambda provider, env: native.append(provider.id) or SimpleNamespace(returncode=0))
    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=['antigravity'])
    assert exc.value.code == 0 and native == ['antigravity']


def test_zcode_upgrade_uses_its_own_installer(monkeypatch, capsys):
    npm = Mock(side_effect=AssertionError('a ZCode upgrade must not install Claude Code'))
    zcode = Mock(return_value='0.18.0 (v4.0.0)')
    monkeypatch.setattr(cli, '_run_npm', npm)
    monkeypatch.setattr(cli, 'upgrade_zcode', zcode)

    with pytest.raises(SystemExit) as exc:
        cli.upgrade(tools=['zcode'])

    assert exc.value.code == 0
    zcode.assert_called_once()
    npm.assert_not_called()
    assert 'ZCode CLI: 0.18.0 (v4.0.0)' in capsys.readouterr().out


@pytest.mark.parametrize('arguments', [['glm'], ['--exclude', 'glm']])
def test_upgrade_rejects_glm_as_a_tool_name(arguments, monkeypatch):
    install = Mock()
    monkeypatch.setattr(cli, '_upgrade_selected', install)

    result = CliRunner().invoke(cli.app, ['upgrade', *arguments])

    assert result.exit_code == 2
    assert "Unknown upgrade tool 'glm'" in result.output
    install.assert_not_called()


def test_upgrade_rejects_unknown_or_empty_selection():
    with pytest.raises(ValueError, match='Unknown'):
        cli.upgrade(tools=['unknown'])
    with pytest.raises(ValueError, match='No CLI'):
        cli.upgrade(tools=['claude'], exclude=['claude'])
