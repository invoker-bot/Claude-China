from contextlib import nullcontext
from unittest.mock import Mock

import pytest

from src.claude_china import zcode_upgrade


@pytest.fixture
def upgrade_fixture(tmp_path, monkeypatch):
    env = {'ZCODE_DIST_BIN_DIR': str(tmp_path / 'bin')}
    monkeypatch.setattr(zcode_upgrade, '_latest_tag', lambda: 'v4.0.0')
    monkeypatch.setattr(zcode_upgrade, '_binary_version', lambda binary, env: binary.read_text(encoding='utf-8'))
    binary = tmp_path / 'built-zcode'
    binary.write_text('0.18.0', encoding='utf-8')
    build = Mock(return_value=(binary, '0.18.0'))
    monkeypatch.setattr(zcode_upgrade, '_build', build)
    return env, zcode_upgrade._destination(env), binary, build


def test_upgrade_installs_verified_cli_and_skips_the_same_release(upgrade_fixture):
    env, destination, _, build = upgrade_fixture

    first = zcode_upgrade.upgrade_zcode(env)
    second = zcode_upgrade.upgrade_zcode(env)

    assert destination.read_text(encoding='utf-8') == '0.18.0'
    assert '0.18.0 (v4.0.0)' in first and first == second
    assert str(destination) in first
    build.assert_called_once()


def test_workspace_build_receives_the_resolved_temp_path(upgrade_fixture, tmp_path, monkeypatch):
    env, _, _, build = upgrade_fixture
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    alias = workspace / '..' / 'workspace'
    monkeypatch.setattr(zcode_upgrade.tempfile, 'TemporaryDirectory', lambda **kwargs: nullcontext(str(alias)))

    zcode_upgrade.upgrade_zcode(env)

    assert build.call_args.args[0] == workspace.resolve() / 'source'


def test_bad_artifact_keeps_the_installed_cli(upgrade_fixture):
    env, destination, binary, _ = upgrade_fixture
    destination.parent.mkdir()
    destination.write_text('0.17.0', encoding='utf-8')
    binary.write_text('0.16.0', encoding='utf-8')

    with pytest.raises(RuntimeError, match='expected 0.18.0'):
        zcode_upgrade.upgrade_zcode(env)

    assert destination.read_text(encoding='utf-8') == '0.17.0'
    assert list(destination.parent.glob('.zcode-staged-*')) == []


def test_manually_replaced_binary_cannot_reuse_the_old_release_record(upgrade_fixture):
    env, destination, _, build = upgrade_fixture
    zcode_upgrade.upgrade_zcode(env)
    destination.write_text('0.17.0', encoding='utf-8')

    zcode_upgrade.upgrade_zcode(env)

    assert build.call_count == 2
    assert destination.read_text(encoding='utf-8') == '0.18.0'
