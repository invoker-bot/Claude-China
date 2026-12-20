import json
import sys
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from src.claude_china import cli, config, launcher
from src.claude_china.skills.results import parse_result
from src.claude_china.skills.runner import run_child


def events(*records):
    return "\n".join(json.dumps(record) for record in records)


@pytest.mark.parametrize("kind,stdout", [
    ("claude", json.dumps({"type": "result", "session_id": "abc", "result": "done",
                           "is_error": False}, indent=2)),
    ("glm", events({"session_id": "abc", "result": "done"})),
    ("grok", events({"type": "system", "subtype": "init", "session_id": "abc"},
                    {"type": "thinking", "text": "hidden"}, {"type": "result", "result": "done"})),
    ("codex", events({"type": "thread.started", "thread_id": "abc"},
                     {"type": "item.completed", "item": {"type": "agent_message", "text": "working"}},
                     {"type": "item.completed", "item": {"type": "command_execution", "text": "tool"}},
                     {"type": "item.completed", "item": {"type": "agent_message", "text": "done"}},
                     {"type": "turn.completed"})),
    ("antigravity", events({"conversation_id": "abc", "status": "SUCCESS", "response": "done", "error": ""})),
    ("deepseek", events({"type": "session", "sessionId": "abc"},
                        {"type": "final", "text": "done", "reason": {"kind": "completed"}})),
    ("kimi", events({"role": "assistant", "content": "first", "tool_calls": [{"id": "nested"}]},
                    {"role": "tool", "content": "hidden"}, {"role": "assistant", "content": "done"},
                    {"role": "meta", "type": "session.resume_hint", "session_id": "abc"})),
    ("qwen", events({"type": "system", "subtype": "session_start", "session_id": "abc"},
                    {"type": "assistant", "message": {"content": [{"type": "thinking", "thinking": "hidden"},
                                                                 {"type": "text", "text": "done"}]}},
                    {"type": "result", "subtype": "success", "is_error": False, "terminal_reason": "completed"})),
])
def test_final_reply_and_child_identity(kind, stdout):
    result = parse_result(kind, stdout, "", 0)
    assert (result.status, result.session_id, result.reply) == ("completed", "abc", "done")
    assert result.exit_code == 0


@pytest.mark.parametrize("message,expected", [
    ("Which directory?", "needs_input"), ("请告诉我使用哪种配置？", "needs_input"),
    ("Check 401 handling in test_auth.py. Fixed.", "completed"),
    ("The example uses `why?`.", "completed"),
])
def test_plain_clarification_is_resumable_without_treating_discussion_as_an_error(message, expected):
    result = parse_result("claude", events({"result": message, "session_id": "child"}), "", 0)
    assert (result.status, result.reply, result.session_id) == (expected, message, "child")


@pytest.mark.parametrize("kind,stdout,stderr,code,status,reason", [
    ("claude", events({"result": "401 expired", "is_error": True}), "", 0, "auth_required", "expired"),
    ("claude", "", "Not logged in. Run /login", 7, "auth_required", "not_logged_in"),
    ("kimi", "", "登录已过期，请重新登录", 1, "auth_required", "expired"),
    ("codex", events({"type": "turn.failed", "error": {"message": "invalid_api_key"}}),
     "", 0, "auth_required", "invalid_credentials"),
    ("grok", events({"type": "result", "is_error": True, "result": "429 insufficient_quota"}),
     "", 1, "quota_exceeded", "quota_exceeded"),
    ("antigravity", events({"status": "ERROR", "error": "HTTP 429 Too Many Requests"}),
     "", 0, "rate_limited", "rate_limited"),
    ("deepseek", events({"type": "final", "reason": {"kind": "error"}, "text": "partial"}),
     "", 0, "failed", "child_error"),
    ("qwen", events({"type": "result", "is_error": True, "terminal_reason": "permission_denied"}),
     "", 0, "blocked", "approval_required"),
    ("claude", events({"type": "approval_required"}), "", 0, "blocked", "approval_required"),
    ("codex", events({"type": "thread.started", "thread_id": "abc"}), "", 0, "failed", "incomplete_output"),
    ("grok", "garbage", "secret stderr", 0, "failed", "incomplete_output"),
    ("claude", events({"result": "done"}), "", 8, "failed", "child_error"),
])
def test_classifies_failures_even_with_successful_process_exit(kind, stdout, stderr, code, status, reason):
    result = parse_result(kind, stdout, stderr, code)
    assert (result.status, result.reason, result.exit_code) == (status, reason, code)
    assert result.reply == ""


def test_wrong_session_is_never_silently_adopted():
    result = parse_result("claude", events({"result": "other account", "session_id": "wrong"}),
                          "", 0, session="requested")
    assert result.status == "failed" and result.reason == "session_mismatch"
    assert not result.reply and not result.session_id


@pytest.mark.parametrize("stdout,status,reason", [
    ("Not logged in. Please run /login", "auth_required", "not_logged_in"),
    ("Login failed: access token has expired", "auth_required", "expired"),
    (events({"type": "result", "is_error": True, "result": "authentication_error: invalid x-api-key"}),
     "auth_required", "invalid_credentials"),
    (events({"type": "result", "result": "Please approve the file write.",
             "permission_denials": [{"tool_name": "Write"}]}), "blocked", "approval_required"),
    (events({"type": "result", "result": "Please confirm the destination."}), "needs_input", "question"),
    (events({"type": "result", "result": "请指定目标目录。"}), "needs_input", "question"),
    (events({"type": "result", "is_error": True, "result": "No conversation found with session ID abc"}),
     "failed", "session_not_found"),
])
def test_native_messages_without_success_exit_clues(stdout, status, reason):
    result = parse_result("claude", stdout, "", 0)
    assert (result.status, result.reason) == (status, reason)


def test_structured_question_keeps_choices_without_tool_details():
    prompt = {"questions": [{"question": "Where?", "options": [{"label": "src"}, {"label": "tests"}]}]}
    stdout = events({"type": "assistant", "session_id": "abc", "message": {"content": [
        {"type": "tool_use", "name": "AskUserQuestion", "input": prompt},
    ]}})
    result = parse_result("claude", stdout, "", 0)
    assert result.status == "needs_input" and result.session_id == "abc"
    assert all(text in result.reply for text in ["Where?", "src", "tests"])


def test_headless_question_tool_in_claude_denials_is_still_answerable():
    stdout = events({"type": "result", "session_id": "abc", "permission_denials": [
        {"tool_name": "AskUserQuestion", "tool_input": {"questions": [{"question": "Which repo?"}]}}
    ]})
    result = parse_result("claude", stdout, "", 0)
    assert (result.status, result.session_id, result.reply) == ("needs_input", "abc", "Which repo?")


def test_authentication_failure_is_not_a_success_when_only_result_text_describes_it():
    result = parse_result("claude", events({"type": "result", "result": "Not logged in · Please run /login"}),
                          "", 0)
    assert (result.status, result.reason) == ("auth_required", "not_logged_in")


def test_empty_result_cannot_hide_codex_failure():
    stdout = events({"type": "thread.started", "thread_id": "abc"},
                    {"type": "item.completed", "item": {"type": "agent_message", "text": "partial"}},
                    {"type": "turn.failed", "error": {"message": "401 Unauthorized"}})
    result = parse_result("codex", stdout, "", 0)
    assert result.status == "auth_required" and not result.reply


@pytest.mark.parametrize("line,status", [
    ("Please sign in to continue", "auth_required"),
    ("Continue? [y/N]", "blocked"),
    ('{"type":"input_required","prompt":"Which file?"}', "needs_input"),
])
def test_hanging_prompts_without_newline_return_before_deadline(line, status):
    script = f"import threading;print({line!r}, end='', flush=True);threading.Event().wait(30)"
    result = run_child([sys.executable, "-c", script], None, kind="claude", timeout=2, idle_timeout=0)
    assert result.status == status


def test_active_output_does_not_extend_wall_clock_deadline():
    script = """import threading
while True:
    print('{"type":"progress"}',flush=True)
    threading.Event().wait(.05)"""
    result = run_child([sys.executable, "-c", script], None, kind="codex", timeout=.5, idle_timeout=.4)
    assert result.status == "timeout"


def test_kimi_native_tool_question():
    stdout = events({"role": "assistant", "tool_calls": [{"function": {
        "name": "ask_user_question", "arguments": json.dumps({"question": "Which path?"})}}]},
        {"type": "session.resume_hint", "session_id": "abc"})
    result = parse_result("kimi", stdout, "", 0)
    assert (result.status, result.reply, result.session_id) == ("needs_input", "Which path?", "abc")


def test_genuine_failure_takes_priority_over_earlier_question_and_hint():
    stdout = events({"type": "need_input", "question": "Which path?"},
                    {"type": "error", "message": "refresh token expired"},
                    {"type": "session.resume_hint", "session_id": "abc"})
    result = parse_result("kimi", stdout, "", 1)
    assert (result.status, result.reason, result.session_id) == ("auth_required", "expired", "abc")


def test_tool_errors_are_not_parent_authentication_failures():
    stdout = events({"type": "system", "session_id": "root"},
                    {"type": "tool_result", "session_id": "other", "is_error": True,
                     "result": "token expired"},
                    {"type": "assistant", "parent_tool_use_id": "inner", "session_id": "other",
                     "message": {"content": [{"type": "tool_use", "name": "AskUserQuestion"}]}},
                    {"type": "result", "result": "The test succeeded."})
    result = parse_result("grok", stdout, "", 0)
    assert (result.status, result.session_id) == ("completed", "root")


@pytest.mark.parametrize("line,expected", [
    ("Which file?", "needs_input"),
    ('{"type":"result","session_id":"abc","result":"请指定目标。"}', "needs_input"),
    ("Approve? [y/N]", "blocked"),
])
def test_pending_question_with_saved_session_and_no_newline(line, expected):
    script = ("import sys,threading;sys.stdout.buffer.write(" +
              repr(('{"type":"system","session_id":"abc"}\n' + line).encode()) +
              ");sys.stdout.flush();threading.Event().wait(30)")
    result = run_child([sys.executable, "-c", script], None, kind="claude", timeout=2, idle_timeout=0)
    assert (result.status, result.session_id) == (expected, "abc")
    if expected == "needs_input":
        assert result.reply in ("Which file?", "请指定目标。")


@pytest.mark.parametrize("args", [["--timeout", "0"], ["--idle-timeout", "-1"], ["--timeout", "nan"]])
def test_bad_deadlines_return_one_failure_without_launch(tmp_path, monkeypatch, args):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.yaml")
    config.save_config({"profiles": {"one": {"name": "one", "type": "claude", "token": "private"}}})
    launch = Mock()
    monkeypatch.setattr(launcher, "launch", launch)
    response = CliRunner().invoke(cli.app, ["skills", "call", "one", "-p", "check", *args])
    assert response.exit_code != 0
    assert json.loads(response.output)["reason"] == "invalid_timeout"
    launch.assert_not_called()


def test_hung_process_tree_is_terminated(tmp_path):
    import psutil
    pid = tmp_path / "grandchild.pid"
    script = """import subprocess,sys,threading,pathlib
p = subprocess.Popen([sys.executable, '-c', 'import threading;threading.Event().wait(30)'])
pathlib.Path(sys.argv[1]).write_text(str(p.pid))
print('{"type":"need_input","question":"Which one?"}', flush=True)
threading.Event().wait(30)"""
    result = run_child([sys.executable, "-c", script, str(pid)], None, kind="claude", timeout=5, idle_timeout=3)
    assert result.status == "needs_input"
    try:
        child = psutil.Process(int(pid.read_text()))
        if child.status() != psutil.STATUS_ZOMBIE:
            child.wait(timeout=2)
    except psutil.NoSuchProcess:
        pass


@pytest.mark.parametrize("event,status", [
    ({"type": "need_input", "question": "Which file?"}, "needs_input"),
    ({"type": "approval_required"}, "blocked"),
])
def test_waiting_child_is_stopped_and_keeps_id(event, status):
    script = ("import threading;print(" + repr(events(dict(event, session_id="child"))) +
              ",flush=True);threading.Event().wait(30)")
    result = run_child([sys.executable, "-c", script], None, kind="claude", timeout=4, idle_timeout=2)
    assert (result.status, result.session_id) == (status, "child")
    if status == "needs_input":
        assert result.reply == "Which file?"


@pytest.mark.parametrize("timeout,idle,status", [(0.4, 0, "timeout"), (3, 0.4, "blocked")])
def test_hung_child_keeps_session_even_without_complete_output(timeout, idle, status):
    script = """import threading
print('{"type":"thread.started","thread_id":"saved"}', flush=True)
threading.Event().wait(30)"""
    result = run_child([sys.executable, "-c", script], None, kind="codex", timeout=timeout, idle_timeout=idle)
    assert (result.status, result.session_id) == (status, "saved")


def test_child_stdin_is_closed_and_no_stderr_or_secret_is_forwarded(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.yaml")
    config.save_config({"profiles": {"one": {"name": "one", "type": "claude", "mode": "api",
                                               "token": "private-credential"}}})
    def invoke(record, args, **kwargs):
        assert "private-credential" not in str(args)
        script = """import sys,json
assert not sys.stdin.read()
print("not for display",file=sys.stderr)
print(json.dumps({"result":"Which file?","session_id":"child"}))"""
        return kwargs["run_cli"]([sys.executable, "-c", script], None)

    monkeypatch.setattr(launcher, "launch", invoke)
    result = CliRunner().invoke(cli.app, ["skills", "call", "one", "-p", "review"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["status"] == "needs_input" and payload["reply"] == "Which file?"
    assert payload["session_id"] == "child" and payload["exit_code"] == 0
    assert "not for display" not in result.output and "private-credential" not in result.output


def test_empty_login_directory_and_missing_profile_never_launch(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.yaml")
    login = tmp_path / "login"
    login.mkdir()
    config.save_config({"profiles": {"empty": {"name": "empty", "type": "claude", "mode": "login",
                                                 "credentials_path": str(login)}}})
    launch = Mock()
    monkeypatch.setattr(launcher, "launch", launch)
    runner = CliRunner()
    assert not json.loads(runner.invoke(cli.app, ["skills", "profiles"]).output)[0]["configured"]
    for target, expected in (("empty", "auth_required"), ("missing", "failed")):
        result = runner.invoke(cli.app, ["skills", "call", target, "-p", "task"])
        assert result.exit_code != 0 and json.loads(result.output)["status"] == expected
    launch.assert_not_called()
