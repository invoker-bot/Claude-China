"""Reduce native headless CLI events to a single, credential-free turn result."""

from dataclasses import dataclass
import json
import re
from typing import Optional


@dataclass
class TurnResult:
    status: str
    reply: str = ""
    session_id: Optional[str] = None
    reason: Optional[str] = None
    exit_code: Optional[int] = None
    error: Optional[str] = None


# Classify only diagnostics or explicit error payloads. An assistant can quite
# legitimately discuss HTTP status codes or authentication in a successful answer.
_ERRORS = (
    ("auth_required", "expired", r"expired|token.{0,20}revoked|invalid.grant|登录失效|(?:登录|凭证|令牌|会话|认证).{0,6}过期"),
    ("auth_required", "invalid_credentials", r"invalid.{0,12}(api.key|token|credential)|incorrect api key|"
                                             r"(api.key|credential|token).{0,12}(invalid|not valid)|密钥无效|无效的.{0,5}密钥"),
    ("auth_required", "not_logged_in", r"not (?:logged|signed) in|not authenticated|login required|"
                                       r"please (?:log ?in|sign ?in)|run /login|missing (?:api key|credentials)|"
                                       r"waiting for (?:login|authentication)|未登录|请.{0,4}登录"),
    ("auth_required", "authentication_failed", r"\b401\b|unauthori[sz]ed|unauthenticated|auth(?:entication)? (?:failed|required|error)|"
                                               r"could not confirm api key|did not confirm api key|api key login failed|认证失败|鉴权失败"),
    ("quota_exceeded", "quota_exceeded", r"insufficient (?:quota|balance|credits)|quota.{0,15}exceeded|"
                                         r"credit balance|out of credits|usage limit|billing hard limit|\b402\b|余额不足|额度不足|配额耗尽"),
    ("rate_limited", "rate_limited", r"\b429\b|rate limit|too many requests|请求过于频繁|限流"),
    ("blocked", "approval_required", r"permission denied|approval required|requires? approval|permission denials|"
                                     r"permission required|awaiting approval|需要审批|等待授权"),
    ("failed", "session_not_found", r"(?:session|thread|conversation).{0,80}(?:not found|does not exist)|"
                                    r"(?:unknown|no saved|no) (?:session|thread|conversation)(?: found)?|会话不存在"),
    ("timeout", "upstream_timeout", r"timed out|deadline exceeded|request timeout|请求超时"),
)


def diagnostic(text):
    text = text.lower().replace("_", " ").replace("-", " ")
    for status, reason, pattern in _ERRORS:
        if re.search(pattern, text):
            return status, reason
    return "failed", "child_error"


def _text(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "\n".join(_text(part.get("text")) for part in value
                         if isinstance(part, dict) and part.get("type") in ("text", "output_text")).strip()
    if isinstance(value, dict):
        return _text(value.get("text") or value.get("content"))
    return ""


def _events(stdout):
    try:
        records = json.loads(stdout)
    except ValueError:
        for line in stdout.splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                yield record
    else:
        for record in records if isinstance(records, list) else [records]:
            if isinstance(record, dict):
                yield record


def _question(data):
    if not isinstance(data, dict):
        return ""
    questions = data.get("questions")
    if isinstance(questions, list):
        lines = []
        for item in questions:
            if isinstance(item, dict):
                options = item.get("options")
                labels = [_text(option.get("label")) for option in (options if isinstance(options, list) else [])
                          if isinstance(option, dict)]
                lines.append(" ".join([_text(item.get("question")), *labels]))
        if lines:
            return "\n".join(lines).strip()
    return _text(data.get("question") or data.get("prompt") or data.get("message") or data.get("text"))


def _permission_signal(denials):
    # Claude print mode can report the question widget as an unavailable tool.
    # Any actual permission request takes precedence over those questions.
    if isinstance(denials, list) and all(
        isinstance(entry, dict) and entry.get("tool_name") == "AskUserQuestion" for entry in denials
    ):
        questions = [_question(entry.get("tool_input")) for entry in denials]
        if any(questions):
            return "needs_input", "question", "\n".join(questions)
    return "blocked", "approval_required", ""


def pending_event(event):
    """Only explicit requests should interrupt a still-running child."""
    if event.get("parent_tool_use_id") or event.get("role") in ("tool", "user"):
        return None
    tag = str(event.get("type") or event.get("event") or "").lower()
    status = str(event.get("status") or "").lower()
    if {tag, status} & {"approval_required", "permission_request", "permission_required", "request_approval"}:
        return "blocked", "approval_required", ""
    if {tag, status} & {"question", "need_input", "needs_input", "input_required", "request_user_input",
                        "user_input_required", "ask_user", "ask_user_question", "askuserquestion", "user_input_requested"}:
        return "needs_input", "question", _question(event)
    if tag in ("assistant", "tool_use", "tool_call", "item.started") or event.get("role") == "assistant":
        message = event.get("message") or {}
        parts = message.get("content") if isinstance(message, dict) else None
        if event.get("tool_calls"):
            parts = event["tool_calls"]
        for part in parts if isinstance(parts, list) else [event.get("item", event)]:
            if not isinstance(part, dict):
                continue
            if isinstance(part.get("function"), dict):
                part = part["function"]
            if (part.get("name") or part.get("type")) in ("AskUserQuestion", "request_user_input", "ask_user",
                                                          "ask_user_question"):
                inputs = part.get("input") or part.get("arguments")
                if isinstance(inputs, str):
                    try:
                        inputs = json.loads(inputs)
                    except ValueError:
                        inputs = None
                return "needs_input", "question", _question(inputs if isinstance(inputs, dict) else part)
    return None


def prompt_signal(text):
    """Recognize terminal prompts even when the CLI never writes a newline."""
    if re.search(r"\[(?:y/n|yes/no)\]|\(y/n\)|\bapprove\??\s*$|please approve|等待审批|请授权|请批准", text, re.I):
        return "blocked", "approval_required", ""
    if re.search(r"press (?:enter|return)|按回车|waiting for input", text, re.I):
        return "blocked", "interactive_prompt", ""
    return None


def reply_signal(reply):
    if not reply:
        return None
    if re.match(r"^(?:not logged in\b|please (?:sign in|log in) to continue|未登录|登录已过期|"
                r"(?:API error:? )?401 (?:unauthorized|expired)|invalid api key\b)", reply, re.I):
        status, reason = diagnostic(reply)
        return status, reason, ""
    last_line = reply.splitlines()[-1].strip()
    if re.match(r"(?i)^(?:please approve|authorize this|请批准|请授权)", last_line):
        return "blocked", "approval_required", ""
    if reply.endswith(("?", "？")) or re.match(
        r"(?i)^(?:please (?:confirm|specify|choose|provide|clarify)|请(?:确认|指定|选择|提供|告知|补充))", last_line
    ):
        return "needs_input", "question", reply
    return None


def waiting_signal(line, stderr):
    """Detect live requests without treating partial assistant text as a final answer."""
    if line.startswith(b"{"):
        try:
            event = json.loads(line)
        except ValueError:
            return None
        if not isinstance(event, dict):
            return None
        if event.get("type") in ("result", "final") and not (
            event.get("is_error") or event.get("error") or event.get("parent_tool_use_id")
        ):
            if event.get("permission_denials"):
                return _permission_signal(event["permission_denials"])
            return reply_signal(_text(event.get("result") or event.get("text")))
        return pending_event(event)
    text = line.decode("utf-8", "replace")
    if diagnostic(text)[1] == "not_logged_in":
        return "auth_required", "not_logged_in", ""
    signal = prompt_signal(text)
    if signal or stderr:
        return signal
    if re.match(r"(?i)^(?:which |what |where |would |please |请|是否|要不要)", text):
        return reply_signal(text)
    return None


def parse_result(kind, stdout, stderr, exit_code, *, session=None, stopped=None):
    session_id = None
    reply = ""
    failure = None
    pending = None
    finished = False
    structured = False
    for event in _events(stdout):
        structured = True
        tag = str(event.get("type") or event.get("event") or "").lower()
        if tag in ("tool_result", "thinking", "reasoning", "user") or event.get("role") in ("tool", "user"):
            continue
        if event.get("parent_tool_use_id"):
            continue
        identity = (event.get("thread_id") or event.get("conversation_id") or
                    event.get("session_id") or event.get("sessionId"))
        if isinstance(identity, str) and identity and identity.isprintable():
            session_id = identity
        request = pending_event(event)
        if request:
            pending = request
            continue

        status = str(event.get("status") or "").lower()
        reason = event.get("reason", event.get("terminal_reason"))
        if isinstance(reason, dict):
            reason = reason.get("kind")
        bad = (tag in ("turn.failed", "error", "failed") or event.get("is_error") or
               status in ("error", "failed", "aborted", "cancelled", "auth_required", "blocked") or
               str(event.get("subtype", "")).startswith("error") or
               (tag == "final" and kind == "deepseek" and reason not in ("completed", "success")) or
               reason in ("error", "aborted", "failed", "cancelled", "permission_denied") or
               (event.get("error") and tag != "turn.step.retrying"))
        if bad:
            # This is used only for classification. Never forward raw error bodies.
            failure = json.dumps({k: event.get(k) for k in (
                "error", "code", "status", "message", "result", "errors", "reason", "terminal_reason",
                "status_code", "text", "response", "subtype")}, ensure_ascii=False)
            continue
        if tag == "item.completed":
            item = event.get("item")
            if isinstance(item, dict) and item.get("type") == "agent_message":
                reply = _text(item.get("text"))
        elif tag == "assistant" or event.get("role") == "assistant":
            if not event.get("tool_calls"):
                reply = _text(event.get("message") or event.get("content") or event.get("text")) or reply
        elif tag == "session.resume_hint":
            finished = True
        elif tag == "turn.completed":
            finished = True
            failure = None
        elif tag in ("result", "final") or (not tag and any(k in event for k in ("result", "response", "text"))):
            reply = _text(event.get("result") or event.get("response") or event.get("text")) or reply
            finished = True
            failure = None
            if event.get("permission_denials"):
                pending = _permission_signal(event["permission_denials"])
    if session and session_id and session_id != session:
        return TurnResult("failed", reason="session_mismatch", exit_code=exit_code)

    def result(status, reason=None, text=""):
        return TurnResult(status, text, session_id or session, reason, exit_code)

    if failure:
        status, reason = diagnostic(failure + "\n" + stderr)
        if reason == "session_not_found":
            return TurnResult(status, reason=reason, exit_code=exit_code)
        if status != "failed" or not (pending or stopped):
            return result(status, reason)
    if stopped:
        return result(*stopped)
    if pending:
        return result(*pending)
    if exit_code or not finished:
        details = stderr
        if not structured:
            details += "\n" + stdout
        signal = prompt_signal(details)
        if signal:
            return result(*signal)
        status, reason = diagnostic(details)
        if reason == "child_error" and not exit_code:
            reason = "incomplete_output"
        return result(status, reason)
    if not reply:
        return result("failed", "incomplete_output")
    question = reply_signal(reply)
    if question:
        return result(*question)
    return result("completed", text=reply)
