from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from src.claude_china import agent_purge, cli, launcher, models


def test_cli_passthrough_preserves_the_delimiter_and_child_status(monkeypatch):
    monkeypatch.setattr(agent_purge, 'command_argv', lambda: ['node', 'agent-purge.mjs'])
    run = Mock(return_value=Mock(returncode=23))
    monkeypatch.setattr(cli.subprocess, 'run', run)
    arguments = ['codex', '--mode', 'append', '--', 'exec', '空格 & 100% "quoted"', '--help']
    result = CliRunner().invoke(cli.app, ['agent-purge'] + arguments)
    assert result.exit_code == 23, result.output
    assert run.call_args.args[0] == ['node', 'agent-purge.mjs'] + arguments
    assert not run.call_args.kwargs.get('shell')


def test_run_uses_saved_preference_and_preserves_native_arguments(monkeypatch):
    launch = Mock()
    record = {'name': 'work', 'type': 'claude', 'agent_purge': True}
    monkeypatch.setattr(cli, 'launch', launch)
    monkeypatch.setattr(cli, 'load_config', lambda: {'profiles': {'work': record}})
    runner = CliRunner()
    help_result = runner.invoke(cli.app, ['run', '--help'])
    assert help_result.exit_code == 0 and 'agent-purge' not in help_result.output

    run = runner.invoke(cli.app, ['run', 'work', '--', '--no-agent-purge', 'arg'])
    assert run.exit_code == 0, run.output
    launch.assert_called_once_with(record, ['--no-agent-purge', 'arg'], use_default_args=True)


def test_agent_purge_launch_keeps_the_selected_profiles_environment(monkeypatch):
    monkeypatch.setattr(agent_purge, 'command_argv', lambda: ['agent-purge'])
    monkeypatch.setattr(launcher, 'find_command', lambda kind: '/managed/claude')
    profile = models.profile_from_dict({'name': 'work', 'type': 'claude', 'agent_purge': True})
    env = {'ANTHROPIC_AUTH_TOKEN': 'fake-key'}
    arguments = ['--mode', 'label with spaces', '--', 'literal']
    command = launcher.prepare_profile_command(profile, ['/managed/claude'], arguments, env)
    assert command == ['agent-purge', 'claude', '--'] + arguments
    assert env == {'ANTHROPIC_AUTH_TOKEN': 'fake-key', 'AGENT_PURGE_REAL_BIN': '/managed/claude'}
    for disabled in [{}, {'agent_purge': False}]:
        direct = models.profile_from_dict({'name': 'personal', 'type': 'claude', **disabled})
        command = launcher.prepare_profile_command(direct, ['/managed/claude'], arguments, {})
        assert command == ['/managed/claude'] + arguments


def test_missing_agent_purge_reports_installation_instead_of_launching_directly(monkeypatch):
    monkeypatch.setattr(launcher.shutil, 'which', lambda executable: None)
    profile = models.profile_from_dict({'name': 'work', 'type': 'claude', 'agent_purge': True})
    with pytest.raises(ValueError, match='npm install -g agent-purge'):
        launcher.prepare_profile_command(profile, ['claude'], [], {})


@pytest.mark.parametrize('kind,network', [
    ('glm', {'safety_router_mode': True}),
    ('qwen', {'network_guard': {'playwright': True}, 'network_guard_include_cli': True}),
])
def test_agent_purge_cannot_bypass_executable_network_protection(kind, network):
    from src.claude_china.desktop.config import get_safety_settings
    from src.claude_china.providers import get_provider

    with pytest.raises(ValueError, match='registered CLI network protection'):
        agent_purge.check_launch(get_provider(kind), get_safety_settings(network), network)


def test_real_cli_resolution_skips_agent_purge_path_shims(tmp_path, monkeypatch):
    import os

    monkeypatch.setattr(launcher.sys, 'platform', 'linux')
    shims = tmp_path / 'shims'
    actual = tmp_path / 'bin'
    for directory in (shims, actual):
        directory.mkdir()
        path = directory / 'claude'
        path.write_text('fixture', encoding='utf-8')
        path.chmod(0o700)
    monkeypatch.setenv('AGENT_PURGE_SHIM_DIR', str(shims))
    monkeypatch.setenv('PATH', os.pathsep.join((str(shims), str(actual))))

    assert launcher.find_command('claude') == str(actual / 'claude')


def test_agent_purge_pins_resolved_native_cli_on_windows(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher.sys, 'platform', 'win32')
    monkeypatch.setattr(agent_purge, 'command_argv', lambda: ['node.exe', 'agent-purge.mjs'])
    native = str(tmp_path / 'node_modules' / '@anthropic-ai' / 'claude-code' / 'bin' / 'claude.exe')
    shim = str(tmp_path / 'claude.cmd')
    profile = models.profile_from_dict({'name': 'glm', 'type': 'glm', 'agent_purge': True})
    env = {}

    argv = launcher.prepare_profile_command(profile, [native], ['-p', 'quoted prompt'], env, executable=shim)

    assert argv == ['node.exe', 'agent-purge.mjs', 'claude', '--', '-p', 'quoted prompt']
    assert env['AGENT_PURGE_REAL_BIN'] == native
