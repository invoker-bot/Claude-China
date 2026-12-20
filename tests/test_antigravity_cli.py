import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock, patch

import pytest
from typer.testing import CliRunner

from src.claude_china import antigravity, cli, config, diagnostics, launcher
from src.claude_china.desktop import config as desktop_config
from src.claude_china.desktop.terminals import TerminalService
from src.claude_china.desktop.terminal_history import new_session_args
from src.claude_china.models import ApiProfile, LoginProfile, profile_from_dict, profile_to_dict
from src.claude_china.profiles import add_profile
from src.claude_china.providers import get_provider


def profile(**values):
    values.setdefault('base_url', 'https://gemini.example.test')
    values.setdefault('api_key', 'gemini-test-key')
    return ApiProfile(name='google', type='antigravity', **values)


def enable_api():
    antigravity.settings_path().parent.mkdir(parents=True, exist_ok=True)
    antigravity.settings_path().write_text('{"modelProvider":"gemini"}', encoding='utf-8')


def test_provider_uses_official_command_and_native_keyring_login():
    provider = get_provider('antigravity')
    assert provider.command == 'agy'
    assert provider.auth_modes == ('api', 'login')
    assert provider.keyring_login and not provider.config_dir_env
    assert not provider.npm_package and provider.native_upgrade
    record = {'name': 'google', 'type': provider.id, 'mode': 'login'}
    assert profile_to_dict(profile_from_dict(record)) == record
    with pytest.raises(ValueError, match='keyring'):
        profile_from_dict(dict(record, credentials_path='~/.fake-account'))


def test_api_environment_requires_key_and_explicit_provider_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity.Path, 'home', lambda: tmp_path)
    with pytest.raises(ValueError, match='modelProvider'):
        launcher.prepare_environment(profile(), base_env={})
    enable_api()
    with pytest.raises(ValueError, match='missing api_key'):
        launcher.prepare_environment(profile(api_key=None), base_env={})
    env = launcher.prepare_environment(profile(), base_env={
        'GEMINI_API_KEY': 'stale-key', 'GOOGLE_GEMINI_BASE_URL': 'https://stale.example.test',
        'AGY_ADC_AUTH': 'true', 'ANTHROPIC_AUTH_TOKEN': 'must-not-leak',
    })
    assert env['GEMINI_API_KEY'] == 'gemini-test-key'
    assert env['GOOGLE_GEMINI_BASE_URL'] == 'https://gemini.example.test'
    assert 'AGY_ADC_AUTH' not in env and 'ANTHROPIC_AUTH_TOKEN' not in env


def test_blank_endpoint_uses_cli_default(tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity.Path, 'home', lambda: tmp_path)
    enable_api()
    env = launcher.prepare_environment(profile(base_url=''), base_env={})
    assert 'GOOGLE_GEMINI_BASE_URL' not in env


def test_configure_preserves_unrelated_settings_and_rejects_invalid_json(tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity.Path, 'home', lambda: tmp_path)
    path = antigravity.settings_path()
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({'theme': 'dark', 'permissions': {'allow': ['Read']}}), encoding='utf-8')
    assert antigravity.configure_gemini_api() == path
    assert json.loads(path.read_text(encoding='utf-8')) == {
        'theme': 'dark', 'permissions': {'allow': ['Read']}, 'modelProvider': 'gemini',
    }
    path.write_text('{broken', encoding='utf-8')
    before = path.read_bytes()
    with pytest.raises(ValueError, match='invalid'):
        antigravity.configure_gemini_api()
    assert path.read_bytes() == before


def test_interactive_add_configures_antigravity_api_by_default(tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity.Path, 'home', lambda: tmp_path)
    inputs = iter(['google', 'antigravity', '', '', 'api-secret', '', '--model flash', ''])
    monkeypatch.setattr('builtins.input', lambda prompt='': next(inputs))
    data = add_profile({'profiles': {}})
    record = data['profiles']['google']
    assert record['mode'] == 'api' and record['api_key'] == 'api-secret'
    assert record['base_url'] == ''
    assert json.loads(antigravity.settings_path().read_text(encoding='utf-8'))['modelProvider'] == 'gemini'


@pytest.fixture
def keyring_home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(config, 'CONFIG_FILE', tmp_path / 'config.yaml')
    monkeypatch.setattr(desktop_config, 'DESKTOP_CONFIG_FILE', tmp_path / 'desktop.yaml')
    return CliRunner()


def test_interactive_login_add_uses_no_directory_or_secret_and_leaves_settings_alone(keyring_home, monkeypatch):
    inputs = iter(['work', 'antigravity', 'login', 'http://proxy.test', '--effort high', ''])
    monkeypatch.setattr('builtins.input', lambda prompt='': next(inputs))
    record = add_profile({'profiles': {}})['profiles']['work']
    assert record == {'name': 'work', 'type': 'antigravity', 'mode': 'login',
                      'proxy': 'http://proxy.test', 'default_args': '--effort high'}
    assert not antigravity.settings_path().exists()


def test_cli_add_edit_list_and_doctor_support_keyring(keyring_home, monkeypatch):
    invoke = keyring_home.invoke
    monkeypatch.setattr(diagnostics, 'find_command', lambda kind: '/tools/agy')
    result = invoke(cli.app, ['add', '--type', 'antigravity', '--name', 'work', '--mode', 'login'])
    assert result.exit_code == 0, result.output
    assert not antigravity.settings_path().exists()
    assert 'keyring' in invoke(cli.app, ['list']).stdout.lower()
    detail = invoke(cli.app, ['show', 'work']).stdout
    assert 'keyring' in detail.lower() and 'Credentials Path' not in detail and 'API Key' not in detail
    report = invoke(cli.app, ['doctor', 'work'])
    assert report.exit_code == 0 and 'credentials_path' not in report.output
    assert 'login --status' in report.output
    assert invoke(cli.app, ['edit', 'work', '--mode', 'api', '--secret-stdin'], input='fixture\n').exit_code == 0
    path = antigravity.settings_path()
    path.write_text('{"modelProvider":"gemini","showThinking":true}', encoding='utf-8')
    before = path.read_bytes()
    assert invoke(cli.app, ['edit', 'work', '--mode', 'login']).exit_code == 0
    assert invoke(cli.app, ['edit', 'work', '--proxy', 'https://proxy.test']).exit_code == 0
    assert config.load_config()['profiles']['work'] == {
        'name': 'work', 'mode': 'login', 'type': 'antigravity', 'proxy': 'https://proxy.test',
    }
    assert path.read_bytes() == before
    assert invoke(cli.app, ['edit', 'work', '--credentials-path', '~/.fake']).exit_code != 0


@pytest.mark.parametrize('options', [
    ['--credentials-path', '~/.fake'], ['--base-url', 'https://api.example.test'], ['--secret-stdin'],
])
def test_login_rejects_credentials_directory_and_api_options(keyring_home, options):
    result = keyring_home.invoke(cli.app, ['add', '--type', 'antigravity', '--mode', 'login',
                                            '--name', 'work', *options], input='fake-key\n')
    assert result.exit_code != 0
    assert 'fake-key' not in result.output
    assert not antigravity.settings_path().exists()
    assert not config.load_config()['profiles']


def test_keyring_login_overrides_gemini_only_for_this_process(keyring_home):
    enable_api()
    before = antigravity.settings_path().read_bytes()
    account = LoginProfile(name='work', type='antigravity', proxy='https://proxy.test')
    inherited = dict(HOME='original', USERPROFILE='existing', AGY_ADC_AUTH='true',
                     GEMINI_API_KEY='wrong', GOOGLE_GEMINI_BASE_URL='https://wrong.test')
    env = launcher.prepare_environment(account, base_env=inherited)
    assert all(key not in env for key in ('AGY_ADC_AUTH', 'GEMINI_API_KEY', 'GOOGLE_GEMINI_BASE_URL'))
    assert env['HOME'] == 'original' and env['USERPROFILE'] == 'existing'
    assert env['HTTPS_PROXY'] == account.proxy
    argv = launcher.prepare_profile_command(account, ['agy'], ['--model', 'flash'], env)
    assert argv[:2] == ['agy', '--settings']
    assert json.loads(argv[2]) == {'modelProvider': ''}
    assert argv[3:] == ['--model', 'flash']
    assert antigravity.settings_path().read_bytes() == before
    assert launcher.prepare_environment(profile(), env)['GEMINI_API_KEY'] == 'gemini-test-key'


@pytest.mark.parametrize('command', [['login', '--status'], ['login', '--no-browser'], ['logout']])
def test_auth_commands_have_no_chat_defaults(keyring_home, monkeypatch, command):
    monkeypatch.setattr(launcher, 'find_command', lambda kind: '/tools/agy')
    monkeypatch.setattr(launcher.sys, 'platform', 'linux')
    execute = Mock()
    monkeypatch.setattr(launcher.os, 'execvpe', execute)
    launcher.launch({'name': 'work', 'mode': 'login', 'type': 'antigravity',
                     'default_args': ['--model', 'flash']}, command)
    argv = execute.call_args.args[1]
    assert argv[:2] == ['/tools/agy', '--settings']
    assert json.loads(argv[2])['modelProvider'] == ''
    assert argv[3:] == command


def test_desktop_login_saves_without_folder_and_preserves_api_settings(keyring_home, tmp_path, monkeypatch):
    monkeypatch.setattr('src.claude_china.desktop.terminals.resolve_cli_argv', lambda kind: ['fixture-agy'])
    monkeypatch.setattr('src.claude_china.desktop.safety.inspect_environment', Mock(return_value={'status': 'supported'}))
    monkeypatch.setattr('src.claude_china.desktop.terminals.find_command', lambda kind: 'fixture-agy')
    service = TerminalService(Mock())
    tool = next(tool for tool in service.workspace()['tools'] if tool['id'] == 'antigravity')
    assert tool['keyring_login'] and tool['auth_modes'] == ['api', 'login']
    api = service.save_profile({'name': 'work', 'type': 'antigravity', 'mode': 'api', 'secret': 'fixture'})
    path = antigravity.settings_path()
    path.write_text('{"modelProvider":"gemini","showThinking":false}', encoding='utf-8')
    before = path.read_bytes()
    saved = service.save_profile({'name': 'work', 'type': 'antigravity', 'mode': 'login',
                                  'default_args': ['--effort', 'medium']}, 'work', api['revision'])
    assert saved['supported'] and not saved['has_secret']
    assert 'credentials_path' not in config.load_config()['profiles']['work']
    argv, env = service.prepare('work', str(tmp_path))
    assert 'GEMINI_API_KEY' not in env and 'GOOGLE_GEMINI_BASE_URL' not in env
    assert argv[:2] == ['fixture-agy', '--settings']
    assert json.loads(argv[2])['modelProvider'] == ''
    assert argv[3:] == ['--effort', 'medium']
    assert path.read_bytes() == before
    with pytest.raises(ValueError):
        service.save_profile(dict(saved, credentials_path=str(tmp_path)), 'work', saved['revision'])


@pytest.mark.parametrize('override', [
    ['--settings', '{"showThinking":false}'], ['--settings={"showThinking":false}'],
])
def test_login_keeps_other_session_overrides(override):
    args = antigravity.login_arguments(override + ['--effort', 'high', '--', '--settings'])
    assert args[0] == '--settings'
    assert json.loads(args[1]) == {'modelProvider': '', 'showThinking': False}
    assert args[2:] == ['--effort', 'high', '--', '--settings']


def test_login_cannot_silently_change_to_api_or_copy_setting_file_into_argv(tmp_path):
    with pytest.raises(ValueError, match='modelProvider'):
        antigravity.login_arguments(['--settings', '{"modelProvider":"gemini"}'])
    with pytest.raises(ValueError, match='JSON'):
        antigravity.login_arguments(['--settings', '{broken'])
    path = tmp_path / 'options.json'
    path.write_text('{"modelProvider":"","other":"private"}', encoding='utf-8')
    args = ['--settings', path.name]
    assert antigravity.login_arguments(args, cwd=str(tmp_path)) == args
    assert json.loads(path.read_text(encoding='utf-8'))['other'] == 'private'
    path.write_text('{"modelProvider":"gemini"}', encoding='utf-8')
    with pytest.raises(ValueError, match='modelProvider'):
        antigravity.login_arguments(args, cwd=str(tmp_path))


def test_windows_login_uses_argv_instead_of_quoting_settings_for_a_shell(keyring_home, monkeypatch):
    from src.claude_china.desktop import cli_guard, terminal_host

    monkeypatch.setattr(launcher.sys, 'platform', 'win32')
    monkeypatch.setattr(launcher, 'find_command', lambda kind: 'agy.exe')
    monkeypatch.setattr(terminal_host, 'resolve_cli_argv', lambda kind: ['agy.exe'])
    monkeypatch.setattr(cli_guard, 'enabled', lambda data: False)
    run = Mock(return_value=Mock(returncode=0))
    monkeypatch.setattr(launcher.subprocess, 'run', run)
    with pytest.raises(SystemExit) as exc:
        launcher.launch({'type': 'antigravity', 'name': 'work', 'mode': 'login'}, ['login', '--status'])
    assert exc.value.code == 0
    run.assert_called_once()
    assert run.call_args.args[0] == ['agy.exe', '--settings', '{"modelProvider":""}', 'login', '--status']
    assert not run.call_args.kwargs.get('shell')


@pytest.mark.parametrize('probe,expected', [
    (1, 'auth_required'), (2, 'failed'), (subprocess.TimeoutExpired('login', 1), 'timeout'),
])
def test_delegation_stops_before_sending_prompt_if_native_login_unavailable(keyring_home, monkeypatch, probe, expected):
    from src.claude_china.skills import runner

    config.save_config({'profiles': {'work': {'type': 'antigravity', 'name': 'work', 'mode': 'login'}}})
    monkeypatch.setattr(launcher, 'find_command', lambda kind: 'agy.exe')
    monkeypatch.setattr(launcher.sys, 'platform', 'linux')
    status = Mock(side_effect=[probe])
    child = Mock(side_effect=AssertionError('never start a task without a confirmed login'))
    monkeypatch.setattr(antigravity, 'login_status', status)
    monkeypatch.setattr(runner.subprocess, 'Popen', child)
    result = keyring_home.invoke(cli.app, ['skills', 'call', 'work', '-p', 'private task'])
    assert result.exit_code != 0
    assert json.loads(result.stdout)['status'] == expected
    status.assert_called_once()
    assert status.call_args.args[0] == 'agy.exe'
    assert 'private task' not in str(status.call_args.args[0]) and 'private task' not in result.output
    child.assert_not_called()


def test_login_profile_is_listed_and_preview_never_probes_account(keyring_home, monkeypatch):
    config.save_config({'profiles': {'work': {'type': 'antigravity', 'name': 'work', 'mode': 'login'}}})
    monkeypatch.setattr(launcher, 'find_command', lambda kind: 'agy.exe')
    status = Mock(side_effect=AssertionError('no account access for metadata'))
    monkeypatch.setattr(antigravity, 'login_status', status)
    result = keyring_home.invoke(cli.app, ['skills', 'profiles'])
    assert json.loads(result.stdout) == [
        {'name': 'work', 'type': 'antigravity', 'cli': 'agy', 'configured': True, 'installed': True},
    ]
    preview = keyring_home.invoke(cli.app, ['skills', 'call', 'work', '--dry-run', '-p', 'private'])
    args = json.loads(preview.stdout)['args']
    assert args[:2] == ['--settings', '{"modelProvider":""}']
    assert '--dangerously-skip-permissions' in args
    assert args[-1] == '--print=<prompt>'
    status.assert_not_called()


def test_login_status_probe_is_noninteractive_and_quiet(monkeypatch):
    run = Mock(return_value=Mock(returncode=0))
    monkeypatch.setattr(antigravity.subprocess, 'run', run)
    assert antigravity.login_status('agy', {'HTTPS_PROXY': 'https://proxy.test'}, 2) == 0
    args, kwargs = run.call_args
    assert args[0] == ['agy', '--settings', '{"modelProvider":""}', 'login', '--status']
    assert kwargs['stdin'] == kwargs['stdout'] == kwargs['stderr'] == subprocess.DEVNULL
    assert kwargs['env']['HTTPS_PROXY'] == 'https://proxy.test' and kwargs['timeout'] == 2


def test_configure_command_is_explicit_and_does_not_print_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity.Path, 'home', lambda: tmp_path)
    result = CliRunner().invoke(cli.app, ['configure', 'antigravity'])
    assert result.exit_code == 0
    assert 'modelProvider' not in result.stdout
    assert json.loads(antigravity.settings_path().read_text(encoding='utf-8'))['modelProvider'] == 'gemini'


def test_desktop_profile_save_and_launch_preparation_share_api_setup(tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity.Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(config, 'CONFIG_FILE', tmp_path / 'config.yaml')
    monkeypatch.setattr(desktop_config, 'DESKTOP_CONFIG_FILE', tmp_path / 'desktop.yaml')
    monkeypatch.setattr('src.claude_china.desktop.terminals.resolve_cli_argv', lambda kind: ['fixture-agy'])
    monkeypatch.setattr('src.claude_china.desktop.safety.inspect_environment', Mock(return_value={'status': 'supported'}))
    service = TerminalService(Mock())
    saved = service.save_profile({
        'name': 'google', 'type': 'antigravity', 'mode': 'api', 'base_url': '',
        'secret': 'desktop-secret', 'proxy': '', 'default_args': ['--model', 'flash'],
    })
    assert saved['has_secret'] and saved['supported']
    argv, env = service.prepare('google', str(tmp_path))
    assert argv == ['fixture-agy', '--model', 'flash']
    assert env['GEMINI_API_KEY'] == 'desktop-secret'
    assert service.history('google')['sessions'] == []
    assert service.history('google')['warnings']


def test_launch_forwards_arguments_to_agy_with_prepared_environment(tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity.Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(desktop_config, 'DESKTOP_CONFIG_FILE', tmp_path / 'desktop.yaml')
    desktop_config.save_desktop_config({'safety_check': False})
    enable_api()
    monkeypatch.setattr(launcher.sys, 'platform', 'linux')
    monkeypatch.setattr(launcher, 'find_command', lambda kind: '/usr/local/bin/agy')
    with patch.object(launcher.os, 'execvpe') as execute:
        launcher.launch({
            'name': 'google', 'type': 'antigravity', 'mode': 'api',
            'api_key': 'launch-key', 'default_args': ['--model', 'flash'],
        }, ['--mode', 'plan'])
    assert execute.call_args.args[:2] == (
        '/usr/local/bin/agy', ['/usr/local/bin/agy', '--mode', 'plan', '--model', 'flash'],
    )
    assert execute.call_args.args[2]['GEMINI_API_KEY'] == 'launch-key'


def test_agy_defaults_cannot_switch_workspace_or_conversation_in_managed_terminal():
    for arguments in [['--conversation', 'id'], ['--remote-agent'], ['--project', 'other'], ['--new-project']]:
        with pytest.raises(ValueError, match='默认参数'):
            new_session_args('antigravity', arguments)
    assert new_session_args('antigravity', ['--mode', 'plan']) == ['--mode', 'plan']


def test_working_tree_cli_launches_real_fake_agy_process_end_to_end(tmp_path):
    root = Path(__file__).resolve().parents[1]
    home = tmp_path / 'home'
    home.mkdir()
    binary_dir = tmp_path / 'bin'
    binary_dir.mkdir()
    output = tmp_path / 'received.json'
    recorder = tmp_path / 'fake_agy.py'
    recorder.write_text(
        'import json, os, sys\n'
        'from pathlib import Path\n'
        'Path(os.environ["FAKE_AGY_OUTPUT"]).write_text(json.dumps({\n'
        '  "argv": sys.argv[1:], "key": os.environ.get("GEMINI_API_KEY"),\n'
        '  "endpoint": os.environ.get("GOOGLE_GEMINI_BASE_URL"),\n'
        '  "stale": os.environ.get("ANTHROPIC_AUTH_TOKEN")}), encoding="utf-8")\n'
        'print("fake agy completed")\n',
        encoding='utf-8',
    )
    if os.name == 'nt':
        command = binary_dir / 'agy.cmd'
        command.write_text(f'@echo off\r\n"{sys.executable}" "{recorder}" %*\r\n', encoding='utf-8')
    else:
        command = binary_dir / 'agy'
        command.write_text(f'#!{sys.executable}\n' + recorder.read_text(encoding='utf-8'), encoding='utf-8')
        command.chmod(0o755)
    env = dict(os.environ)
    for key in list(env):
        if key.startswith(('CLAUDEC_', 'ANTHROPIC_', 'OPENAI_', 'GEMINI_', 'GOOGLE_GEMINI_', 'AGY_')):
            env.pop(key, None)
    env.update(HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(tmp_path / 'local'),
               PYTHONPATH=str(root / 'src'), PATH=str(binary_dir) + os.pathsep + env.get('PATH', ''),
               FAKE_AGY_OUTPUT=str(output), PYTHONIOENCODING='utf-8')
    base = [sys.executable, '-m', 'claude_china.cli']
    added = subprocess.run(base + ['add', '--name', 'google', '--type', 'antigravity',
                                   '--base-url', 'https://gemini.example.test', '--default-args', '--model flash',
                                   '--secret-stdin'], input='process-secret\n', text=True, capture_output=True,
                           cwd=root, env=env, timeout=30)
    assert added.returncode == 0, added.stderr
    assert 'process-secret' not in added.stdout + added.stderr
    shown = subprocess.run(base + ['show', 'google'], text=True, capture_output=True,
                           cwd=root, env=env, timeout=30)
    assert shown.returncode == 0 and 'process-secret' not in shown.stdout and '********' in shown.stdout
    doctor = subprocess.run(base + ['doctor', 'google'], text=True, capture_output=True,
                            cwd=root, env=env, timeout=30)
    assert doctor.returncode == 0, doctor.stdout + doctor.stderr
    env['ANTHROPIC_AUTH_TOKEN'] = 'must-not-leak'
    launched = subprocess.run(base + ['run', 'google', '--mode', 'plan'], text=True, capture_output=True,
                              cwd=root, env=env, timeout=30)
    assert launched.returncode == 0, launched.stdout + launched.stderr
    assert 'fake agy completed' in launched.stdout
    received = json.loads(output.read_text(encoding='utf-8'))
    assert received == {'argv': ['--mode', 'plan', '--model', 'flash'], 'key': 'process-secret',
                        'endpoint': 'https://gemini.example.test', 'stale': None}


def test_settings_keep_google_upstream_directory_after_provider_rename(tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity.Path, 'home', lambda: tmp_path)
    assert antigravity.settings_path() == tmp_path / '.gemini' / 'antigravity-cli' / 'settings.json'
