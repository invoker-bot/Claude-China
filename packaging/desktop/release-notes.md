## Claude China 0.7.0

### Delegate tasks and resume the same conversation

Install the new `claudec-delegate` skill in the calling agent with
`claudec skills install`. Use `claudec skills profiles` to find a saved profile,
then choose a model and reasoning effort where supported.

Each `claudec skills call` returns one JSON object with the child's reply,
status and session ID. When the child asks a question, the parent can answer
from context or present the choices to the user. It then resumes the same
session with `--session`. The [delegation guide](https://github.com/invoker-bot/Claude-China/blob/v0.7.0/README.md#delegate-to-another-cli)
covers UTF-8 input, quoting, timeouts and blocked turns.

**Delegated children can run commands and edit files without approval.
Codex also runs without its sandbox.** Use external isolation for read-only
or untrusted work. These settings apply only to `skills call`. Ordinary
`claudec run` and desktop launches keep their existing permissions.

In Windows router mode, each delegated Claude or GLM turn now waits for
its guard to exit and verifies that its rules have cleared before returning.
If you see `router_guard_pending`, keep the reply and session ID and check
the guard before continuing. Repeating the task could duplicate work.

### Profiles and upgrades

- Launch DeepSeek Harness, Kimi Code, Qwen Code and GLM through saved profiles
  in the CLI or desktop terminal workspace.
- Use native `agy` sign-in alongside Gemini API profiles. All Antigravity login
  profiles share the account signed in through the system keyring.
- Each Codex API profile now has its own `CODEX_HOME`. Existing settings and
  sessions stay in their previous location. See the [profile guide](https://github.com/invoker-bot/Claude-China/blob/v0.7.0/README.md#profiles-and-configuration).
- Enable the optional `agent-purge` wrapper per supported profile. It defaults to off.
- `claudec upgrade` now updates only detected installations. Name a tool to
  install it for the first time. The default upgrade skips incompatible
  DeepSeek releases with a warning and continues with other tools.
  Use `claudec upgrade zcode` for the standalone ZCode CLI.

### Install and upgrade

- On **Windows x64**, install `Claude-China-0.7.0-windows-x64-setup.exe` or use
  **检查更新 → 下载更新 → 安装并重启** in v0.4.0 or newer.
- On **macOS**, download the Apple Silicon or Intel DMG for your Mac and replace
  the app in Applications. Ad-hoc signed packages require manual updates.
- On **Linux x64**, install the matching `.deb` or `.rpm` package.
- To upgrade a separately installed **CLI**, run
  `python -m pip install --upgrade claude-china`. Desktop installers bundle Python.

Windows setup installs Microsoft WebView2 Runtime if missing. Windows installers
remain unsigned and macOS packages remain ad-hoc signed and not notarized. Verify
downloads against `SHA256SUMS`. Uninstallation preserves profiles, settings and
credentials after restoring owned network protection.
