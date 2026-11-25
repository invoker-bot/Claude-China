from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from src.claude_china import agent_purge, cli, config, launcher, models
from src.claude_china.desktop import config as desktop_config
from src.claude_china.desktop import terminal_host, terminals


@pytest.fixture
def profiles(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'CONFIG_FILE', tmp_path / 'config.yaml')
    monkeypatch.setattr(desktop_config, 'DESKTOP_CONFIG_FILE', tmp_path / 'desktop.yaml')
    monkeypatch.setattr('src.claude_china.config_paths.config_dir', lambda: tmp_path / '.claudec')
    monkeypatch.setattr('src.claude_china.desktop.router_guardian.status',
                        lambda target: {'enabled': False})
    config.save_config({'profiles': {}})
    desktop_config.save_desktop_config(dict(desktop_config.DEFAULTS, check_system_proxy=False, safety_check=False))
    return CliRunner()


@pytest.mark.parametrize('kind,command,key_env,url_env,home_env,model_env,default_argv', [
    ('deepseek', 'dsh', 'DEEPSEEK_API_KEY', 'DEEPSEEK_BASE_URL', 'DSH_HOME', None, ['web']),
    ('kimi', 'kimi', 'KIMI_MODEL_API_KEY', 'KIMI_MODEL_BASE_URL', 'KIMI_CODE_HOME', 'KIMI_MODEL_NAME', []),
    ('qwen', 'qwen', 'OPENAI_API_KEY', 'OPENAI_BASE_URL', 'QWEN_HOME', 'OPENAI_MODEL', ['--auth-type', 'openai']),
    ('glm', 'claude', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL', 'CLAUDE_CONFIG_DIR', 'ANTHROPIC_MODEL', []),
])
def test_cli_created_api_profiles_launch_from_desktop_with_isolated_credentials(
    profiles, tmp_path, monkeypatch, kind, command, key_env, url_env, home_env, model_env, default_argv,
):
    from src.claude_china.providers import get_provider

    monkeypatch.setattr(terminals, 'resolve_cli_argv', lambda ptype: [get_provider(ptype).command])
    monkeypatch.setattr(terminals, 'find_command', lambda ptype: get_provider(ptype).command)
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'inherited-anthropic')
    monkeypatch.setenv('OPENAI_API_KEY', 'inherited-openai')
    monkeypatch.setenv('DEEPSEEK_API_KEY', 'inherited-deepseek')
    monkeypatch.setenv('KIMI_MODEL_API_KEY', 'inherited-kimi')
    monkeypatch.setenv(home_env, str(tmp_path / 'foreign-home'))
    endpoint = 'https://gateway.example.test/api'
    args = ['add', '--name', 'work', '--type', kind, '--base-url', endpoint, '--secret-stdin']
    if model_env:
        args.extend(['--model', 'my-test-model'])
    result = profiles.invoke(cli.app, args, input='profile-test-key\n')
    assert result.exit_code == 0, result.output
    assert 'profile-test-key' not in result.output

    service = terminals.TerminalService(Mock())
    detail = service.get_profile('work')
    assert detail['has_secret'] and 'profile-test-key' not in str(detail)
    tool = next(tool for tool in service.workspace()['tools'] if tool['id'] == kind)
    assert tool['installed'] and bool(tool['default_model']) == bool(model_env)
    argv, env = service.prepare('work', str(tmp_path))
    assert argv == [command] + default_argv
    assert env[key_env] == 'profile-test-key' and env[url_env] == endpoint
    for other_key in {'OPENAI_API_KEY', 'DEEPSEEK_API_KEY', 'KIMI_MODEL_API_KEY'} - {key_env}:
        assert other_key not in env
    assert str(tmp_path / '.claudec') in env[home_env]
    assert 'foreign-home' not in env[home_env]
    if model_env:
        assert detail['model'] == env[model_env] == 'my-test-model'
    if kind == 'glm':
        assert 'ANTHROPIC_API_KEY' not in env
        assert env['ANTHROPIC_DEFAULT_HAIKU_MODEL'] == 'my-test-model'


@pytest.mark.parametrize('kind,home_env', [('deepseek', 'DSH_HOME'), ('kimi', 'KIMI_CODE_HOME'), ('qwen', 'QWEN_HOME')])
def test_native_login_profiles_use_the_selected_directory(kind, home_env, tmp_path):
    credentials = tmp_path / kind
    profile = models.profile_from_dict({'name': 'work', 'type': kind, 'mode': 'login',
                                        'credentials_path': str(credentials)})
    env = launcher.prepare_environment(profile, {'OPENAI_API_KEY': 'inherited', 'KIMI_MODEL_NAME': 'inherited'})
    assert env == {home_env: str(credentials)}
    assert credentials.is_dir()


def test_desktop_model_can_be_reset_without_losing_api_secret(profiles):
    service = terminals.TerminalService(Mock())
    saved = service.save_profile({'name': 'work', 'type': 'qwen', 'mode': 'api', 'model': 'qwen-override',
                                  'secret': 'profile-test-key'})
    assert saved['model'] == 'qwen-override'
    result = profiles.invoke(cli.app, ['edit', 'work', '--model', ''])
    assert result.exit_code == 0, result.output
    record = config.load_config()['profiles']['work']
    assert not record.get('model') and record['api_key'] == 'profile-test-key'


def test_desktop_saves_agent_purge_preference_shared_with_cli(profiles, tmp_path, monkeypatch):
    monkeypatch.setattr(terminals, 'resolve_cli_argv', lambda kind: ['claude'])
    monkeypatch.setattr(launcher, 'find_command', lambda kind: 'claude')
    monkeypatch.setattr(agent_purge, 'command_argv', lambda: ['agent-purge'])
    service = terminals.TerminalService(Mock())
    saved = service.save_profile({'name': 'work', 'type': 'glm', 'mode': 'api', 'secret': 'profile-test-key',
                                  'agent_purge': True, 'default_args': ['--model', 'glm-example']})
    assert saved['agent_purge'] is True and 'profile-test-key' not in str(saved)
    argv, env = service.prepare('work', str(tmp_path))
    assert argv == ['agent-purge', 'claude', '--', '--model', 'glm-example']
    assert env['ANTHROPIC_AUTH_TOKEN'] == 'profile-test-key'
    result = profiles.invoke(cli.app, ['edit', 'work', '--no-agent-purge'])
    assert result.exit_code == 0, result.output
    argv, env = service.prepare('work', str(tmp_path))
    assert argv == ['claude', '--model', 'glm-example']
    assert 'AGENT_PURGE_REAL_BIN' not in env


def test_deepseek_npm_shim_uses_its_actual_dsh_bin_key(tmp_path, monkeypatch):
    shim = tmp_path / 'dsh.cmd'
    node = tmp_path / 'node.exe'
    package = tmp_path / 'node_modules' / '@deepseek-ai' / 'dsh'
    package.mkdir(parents=True)
    entry = package / 'entry.js'
    for path in (shim, node, entry):
        path.touch()
    (package / 'package.json').write_text('{"bin":{"dsh":"entry.js"}}', encoding='utf-8')
    monkeypatch.setattr(terminal_host.sys, 'platform', 'win32')
    monkeypatch.setattr(terminal_host, 'find_command', lambda kind: str(shim))
    assert terminal_host.resolve_cli_argv('deepseek') == [str(node), str(entry)]


def test_glm_and_zcode_select_the_same_cli_upgrade():
    assert [p.id for p in cli._selected_providers(['glm'])] == ['zcode']
    assert [p.id for p in cli._selected_providers(['zcode', 'glm', 'qwen', 'claude'])] == [
        'zcode', 'qwen', 'claude',
    ]
    assert sum(p.id == 'zcode' for p in cli._selected_providers()) == 1
    assert 'zcode' not in {p.id for p in cli._selected_providers(exclude=['glm'])}
