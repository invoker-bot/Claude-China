# Native CLI options and responses

`claudec skills call PROFILE -p "TASK"` chooses the executable from the saved
profile. The parent reads one object with `status`, `reply`, `session_id`,
`reason`, `exit_code` and `error`. The tables show how claudec translates its options for that
executable. Model IDs, aliases and effort levels depend on the configured
provider and model.

## Prompt quoting and encoding

Prefer a process API that takes an argument array. Keep the exact profile name,
each option and each value in separate elements. The whole prompt is one value.
Use ASCII hyphens and straight quotes for command syntax. Preserve punctuation
in the data, including the difference between `:` and `：`. A path like
`C:\src\a b.yaml:12` needs no colon escapes or extra quote characters in argv.

When the caller takes JSON, serialize the array once. For example, this array
passes a two-line prompt with literal double quotes and single backslashes.

```json
["claudec", "skills", "call", "review-codex", "-p", "Explain \"key: value\" at C:\\src\\a b.yaml:12.\nReply in English."]
```

- **JSON** uses `\"` for a quote, `\\` for a backslash, `\n` for a line break
  and `\\n` for the two characters `\n`. Let the serializer handle these.
  Decode stdout once as JSON, including escapes like `\u4e2d` in `reply`.
- **YAML** can interpret a colon followed by a space as a mapping separator.
  Use a literal block (`|-`) to keep internal line breaks and strip the final one.
- **PowerShell and POSIX sh** accept `-p 'Check key: value in a b.yaml'` for
  simple literal text. To include an apostrophe, PowerShell uses `'it''s'` and
  sh uses `'it'\''s'`. In PowerShell double quotes, use `${name}:` when a
  variable is followed by a colon. For literal `$name`, keep single quotes.
  PowerShell uses a backtick for escapes in double quotes. Avoid copying
  shell escapes into argv or reusing these quoting rules in `cmd.exe`.

### Multiline or shell-sensitive prompts

Use `-p -` for mixed quotes, backticks, pipes, substitutions or untrusted text.
Write the raw prompt with real newlines to stdin, then close it. Leave backslashes
alone. Never interpolate external text into a shell script. Send it through the
process API's stdin instead. The examples below use fixed text.

Match both ends of the pipe. Write UTF-8 without a byte order mark (BOM) and
set `PYTHONIOENCODING=utf-8` for claudec. Otherwise a local encoding such as GBK
can silently corrupt non-ASCII input.

In PowerShell, set `$OutputEncoding` for the pipe and use a single-quoted
here-string. Keep the closing `'@` at column one. Windows PowerShell 5.1 can
also prepend a BOM from the console input encoding. The example temporarily
adjusts it on that version. If saving the example as a `.ps1` for 5.1, save
the **script file** as UTF-8 with a BOM so the shell reads its literals correctly.

```powershell
& {
    $OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    $previous = $env:PYTHONIOENCODING
    $legacy = $PSVersionTable.PSVersion.Major -eq 5
    if ($legacy) { $savedInput = [Console]::InputEncoding }
    try {
        if ($legacy) { [Console]::InputEncoding = $OutputEncoding }
        $env:PYTHONIOENCODING = 'utf-8'
        $task = @'
Check this YAML as text. Explain any syntax errors in English.
label: "中文：$HOME & 'ok'"
path: 'C:\new folder\test.yaml'
'@
        $task | claudec skills call 'review-codex' -p -
    } finally {
        $env:PYTHONIOENCODING = $previous
        if ($legacy) { [Console]::InputEncoding = $savedInput }
    }
}
```

In a UTF-8 POSIX shell, quote the here-document delimiter to disable expansion.

```sh
PYTHONIOENCODING=utf-8 claudec skills call 'review-codex' -p - <<'TASK'
Check this YAML as text. Explain any syntax errors in English.
label: "中文：$HOME & 'ok'"
path: 'C:\new folder\test.yaml'
TASK
```

Both examples add a final newline. Use the process API for precise control of
that newline. The prompt must contain non-whitespace text and no NUL. Even
with `-p -`, claudec passes the task to the child in argv, so command length
limits still apply and sensitive text can be visible in process listings.

## Tool approvals

`claudec skills call` requests these settings on every turn, including
`--session` and `--continue`. Use `--dry-run` to check the selected flags.
The caller does not need to add them to the prompt or profile.

| Child CLI | Native option |
| --- | --- |
| Claude Code / GLM | `--dangerously-skip-permissions` |
| Codex | `--dangerously-bypass-approvals-and-sandbox` |
| Grok | `--dangerously-skip-permissions` (alias for `--always-approve`) |
| Antigravity | `--dangerously-skip-permissions` |
| DeepSeek | `--approval-policy never` |
| Kimi | `--auto` (Never Ask). Its `--yolo` mode can still ask. |
| Qwen | `--approval-mode yolo` |

Codex disables its own sandbox for these turns. It can access files outside
the working directory with the caller's OS permissions. Use external isolation
for sensitive work. Managed policies and OS permissions may still deny an
operation. Verify the actual result, especially file changes. A completed turn
can report a denial. Task questions still use `needs_input` when returned.

## Model and effort

| Profile type and executable | One turn and structured output | `--model M` | `--effort E` |
| --- | --- | --- | --- |
| `claude` → Claude Code | `-p --output-format json` | `--model M`, e.g. `sonnet` or a full ID | `--effort E`, e.g. `low`, `medium`, `high`, `xhigh`, `max` |
| `glm` → Claude Code | `-p --output-format json` | Omit to use the GLM profile model, or pass `--model M` with the endpoint's GLM ID | Claude's `--effort E` only if the endpoint honors it |
| `codex` → Codex CLI | `exec --json` | `--model M` | `-c 'model_reasoning_effort="high"'` for `high`. Use a level the model supports, e.g. `low`, `medium`, `high`, `xhigh` |
| `grok` → Grok CLI | `--single=TASK --output-format stream-json` | `--model M` | `--reasoning-effort E`, e.g. `low`, `medium`, `high` |
| `antigravity` → `agy` | `--print=TASK --output-format json` | `--model M` using a name from `models` | `--effort E`, e.g. `low` or `high` |
| `deepseek` → `dsh` | `--profile headless --json` | Use the configured headless model route | Use the route's configured effort |
| `kimi` → Kimi Code | `--prompt=TASK --output-format stream-json` | `--model M` using a configured alias | No portable effort option |
| `qwen` → Qwen Code | `--prompt=TASK --output-format stream-json` | `--model M` using an authorized model ID | No portable effort option |

The helper rejects unsupported overrides. Only omit a required setting or
switch profiles with the user's agreement. Token budgets and planning modes
are separate controls from reasoning effort. For DeepSeek, `--profile headless` is an internal
dsh mode. The outer profile is still the saved claudec name. GLM runs through
Claude Code. ZCode is an upgrade target without a claudec profile type.

Antigravity login profiles share the account signed in to `agy`. The helper
selects native login for this session even if Gemini API mode is configured
on disk. For `auth_required`, ask the user to sign in privately with
`claudec run PROFILE login` and verify with `claudec run PROFILE login --status`.
Never collect sign-in links or authorization codes in the parent conversation.

## Session routing

Use `--session ID` to continue a known conversation or `--continue` for the
latest one. Never combine them. A fresh call lets the child assign the ID.

| Profile | Native argument for `--session ID` | Native argument for `--continue` | Native output parsed by claudec |
| --- | --- | --- | --- |
| Claude / GLM | `--resume ID` | `--continue` | JSON `session_id` and `result`. Check `is_error`. |
| Codex | `exec resume --json ID` | `exec resume --json --last` | JSONL `thread.started` → `thread_id`. Read the last completed `agent_message` item's `text`, then check `turn.completed` or `turn.failed`. |
| Grok | `--resume ID` | `--continue` | JSONL `system` / `init` → `session_id`. Read terminal `result` and check errors. |
| Antigravity | `--conversation ID` | `--continue` | JSON `conversation_id`, `status`, `response` and `error`. |
| DeepSeek | `--session-id ID` | Unavailable. Keep the ID including `session-`. | JSONL opening `session` → `sessionId`. Read `final` and its termination reason. An unknown ID fails. |
| Kimi | `--session ID` | `--continue` | JSONL assistant text and trailing `session.resume_hint` → `session_id`. |
| Qwen | `--resume ID` | `--continue` | JSONL `system` / `session_start` → `session_id`. Read assistant text and check the terminal `result` for success. History recording must be enabled. |

`--session-id` on Claude, Grok and Qwen can designate a **new** conversation.
It has a different meaning from DeepSeek's resume flag. Avoid ephemeral modes,
session forks, restore-code flags and bare interactive resume pickers. A child
may share its history directory with other profiles. A latest-session shortcut
can pick up someone else's work even in the same repository.

## Two-way conversation

In this example, the child already knows two values called A and B. Keep the
same working directory for both answers. Replace `review-codex` with the
original profile name and `CHILD_ID` with the child's returned `session_id`.

### The parent knows the answer

The child asks which effort the caller requested.

```json
{"status":"needs_input","reason":"question","reply":"Which effort level did you request?","session_id":"CHILD_ID","exit_code":0,"error":null}
```

The parent launched this session with `--effort low`. Answer immediately.

```sh
claudec skills call "review-codex" --effort low --session CHILD_ID -p "I requested low effort. Continue the task."
```

### The user needs to decide

The next turn returns `needs_input` with `reply` asking “A then B or B then A?”
The order was never specified. Use the parent's own interaction tool when
available, such as `request_user_input_async`, `request_user_input` or
`AskUserQuestion`. Keep the pending question linked to the child's ID while
waiting for the user's reply.
For a Chinese-speaking user, the parent could ask “你希望按什么顺序输出？”
with choices “A 在前（A|B）” and “B 在前（B|A）”. In plain chat, number the
choices and wait for the answer. Accept a clear free-text answer too.

Once the user picks “B 在前”, start the following command, write the answer
shown in the second block to stdin as UTF-8 and close the stream.

```sh
claudec skills call "review-codex" --effort low --session CHILD_ID -p -
```

```text
The user chose B first, then A. Continue the task and return the two saved values in that order separated by a single pipe.
```

Check the returned ID and status. If the child returns `completed`, verify
that the actual values appear in the selected order. For another question,
repeat the decision process. If the user cancels, leave the task stopped.

### Several children are waiting

Ask once when the same decision applies to several tasks. Name the affected
tasks and keep each pending question linked to its own profile, directory,
child ID and settings. Send the decision separately to each original session.
Map by meaning even if the children list the options in different orders.
For unrelated questions, label each one so answers reach only the intended child.

## Example handoffs

The following names are placeholders. Use the exact name returned by
`claudec skills profiles`. The first two commands are consecutive turns.

```sh
claudec skills call "review-claude" -m sonnet --effort medium -p "List gaps in the test plan."
claudec skills call "review-claude" -m sonnet --effort medium --session CHILD_ID -p "Prioritize those gaps by risk."
claudec skills call "review-grok" --continue -p "Summarize your last result."
claudec skills call "review-dsh" --session session-UUID -p "Recheck the second case."
```

For native options beyond the helper, check help through the same saved profile
with `claudec run --no-default-args -- PROFILE --help` or
`claudec run --no-default-args -- PROFILE --profile headless --help` for dsh.
The first `--` keeps child flags out of claudec's option parser. For Kimi,
`claudec run --no-default-args -- PROFILE session list --json --limit 5` can
locate a previous ID in the current directory. Keep unrelated sessions private.

### Upstream references

- [Claude Code CLI](https://code.claude.com/docs/en/cli-reference) and [Codex non-interactive mode](https://developers.openai.com/codex/noninteractive/)
- [Grok headless mode](https://github.com/xai-org/grok-build/blob/main/crates/codegen/xai-grok-pager/docs/user-guide/14-headless-mode.md) and [Antigravity headless mode](https://antigravity.google/docs/cli/headless/)
- [DeepSeek headless mode](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/bundle/headless/README.md), [Kimi command reference](https://github.com/MoonshotAI/kimi-code/blob/main/docs/en/reference/kimi-command.md) and [Qwen headless mode](https://qwenlm.github.io/qwen-code-docs/en/users/features/headless/)
