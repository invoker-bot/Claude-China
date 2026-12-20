# Native CLI options and responses

`claudec skills call PROFILE -p "TASK"` chooses the executable from the saved
profile. The parent reads one object with `status`, `reply`, `session_id`,
`reason`, `exit_code` and `error`. The tables show how claudec translates its options for that
executable. Model IDs, aliases and effort levels depend on the configured
provider and model.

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
