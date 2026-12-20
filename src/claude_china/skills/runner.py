"""Run one non-interactive child with bounded output, silence and elapsed time."""

from contextlib import redirect_stderr, redirect_stdout
from functools import partial
import io
import os
import queue
import signal
import subprocess
import threading
from time import monotonic

from .. import launcher
from .results import TurnResult, diagnostic, parse_result, waiting_signal


MAX_STREAM_BYTES = 16 * 1024 * 1024


def _read(stream, index, chunks):
    size = 0
    try:
        with stream:
            while True:
                chunk = stream.read1(65536)
                if not chunk:
                    break
                chunks.put((index, chunk))
                size += len(chunk)
                if size > MAX_STREAM_BYTES:
                    break
    finally:
        chunks.put((index, None))


def _stop_tree(process):
    # Only the process group we created (POSIX) or this child's descendants
    # (Windows). Never match other agent sessions by executable name.
    if os.name == "nt":
        import psutil
        try:
            children = psutil.Process(process.pid).children(recursive=True)
        except psutil.Error:
            children = []
        for child in reversed(children):
            try:
                child.kill()
            except psutil.Error:
                pass
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if process.poll() is None:
        process.kill()
    process.wait(timeout=5)


def _collect(process, output, timeout, idle_timeout):
    chunks = queue.Queue()
    for index, stream in enumerate((process.stdout, process.stderr)):
        threading.Thread(target=_read, args=(stream, index, chunks), daemon=True).start()
    deadline = monotonic() + timeout
    last_activity = monotonic()
    open_streams = 2
    offsets = [0, 0]
    pending = None
    while True:
        # Allow a question or login notice to flush a trailing session ID and
        # exit normally. Repeated prompts must not keep moving the deadline.
        limit, reason = deadline, ("timeout", "deadline_exceeded", "")
        if idle_timeout and last_activity + idle_timeout < limit:
            limit, reason = last_activity + idle_timeout, ("blocked", "idle_timeout", "")
        if pending and pending[0] < limit:
            limit, reason = pending
        remaining = limit - monotonic()
        if remaining <= 0:
            return reason
        if not open_streams:
            try:
                process.wait(timeout=remaining)
                return pending[1] if pending else None
            except subprocess.TimeoutExpired:
                return reason
        try:
            index, chunk = chunks.get(timeout=remaining)
        except queue.Empty:
            return reason
        if chunk is None:
            open_streams -= 1
            continue
        last_activity = monotonic()
        buf = output[index]
        buf.extend(chunk)
        if len(buf) > MAX_STREAM_BYTES:
            return "failed", "output_limit", ""
        if pending:
            continue
        while offsets[index] < len(buf):
            start = offsets[index]
            end = buf.find(b"\n", start)
            # Check unterminated terminal prompts without repeatedly decoding
            # long JSON fragments on every read.
            if end < 0 and len(buf) - start > 4096:
                break
            line = buf[start:end if end >= 0 else None].strip()
            if end >= 0:
                offsets[index] = end + 1
            request = waiting_signal(line, index == 1)
            if request:
                pending = (monotonic() + 0.25, request)
                break
            if end < 0:
                break


def run_child(argv, env, *, kind, timeout, idle_timeout, session=None, check_agy_login=False):
    if check_agy_login:
        from .. import agent_purge, antigravity
        started = monotonic()
        # Check the guarded executable, even when agent-purge wraps the chat.
        executable = env.get(agent_purge.REAL_BIN) or argv[0]
        try:
            status = antigravity.login_status(executable, env, min(timeout, 15))
        except subprocess.TimeoutExpired:
            return TurnResult("timeout", session_id=session, reason="login_check_timeout")
        if status == 1:
            return TurnResult("auth_required", session_id=session, reason="not_logged_in")
        if status:
            return TurnResult("failed", session_id=session, reason="login_check_failed",
                              error="Check that agy supports --settings and login --status.")
        timeout -= monotonic() - started
        if timeout <= 0:
            return TurnResult("timeout", session_id=session, reason="deadline_exceeded")
    output = [bytearray(), bytearray()]
    process = subprocess.Popen(
        argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        start_new_session=os.name != "nt",
    )
    try:
        stopped = _collect(process, output, timeout, idle_timeout)
    except KeyboardInterrupt:
        stopped = ("failed", "interrupted", "")
    finally:
        if process.poll() is None:
            _stop_tree(process)
    stdout, stderr = (buf.decode("utf-8", "replace") for buf in output)
    return parse_result(kind, stdout, stderr, process.returncode, session=session, stopped=stopped)


def run_turn(record, args, *, kind, timeout, idle_timeout, session=None):
    run_cli = partial(run_child, kind=kind, session=session, timeout=timeout, idle_timeout=idle_timeout,
                      check_agy_login=kind == "antigravity" and record.get("mode") == "login")
    diagnostics = io.StringIO()
    try:
        # The regular launcher may print local checks and exit before spawning.
        # Classify them without copying paths or credentials to the JSON result.
        with redirect_stdout(diagnostics), redirect_stderr(diagnostics):
            result = launcher.launch(record, args, use_default_args=False, run_cli=run_cli)
    except (SystemExit, OSError, ValueError, subprocess.SubprocessError):
        text = diagnostics.getvalue()
        status, reason = diagnostic(text)
        if "not found in PATH" in text:
            reason = "cli_not_installed"
        elif reason == "child_error":
            reason = "launch_failed"
        return TurnResult(status, session_id=session, reason=reason)
    for key in ("token", "api_key", "proxy"):
        value = record.get(key)
        if value:
            result.reply = result.reply.replace(value, "[redacted]")
    return result
