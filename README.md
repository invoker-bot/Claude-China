# Claude China

Launch your AI coding apps, resume CLI sessions, and keep your project profiles
in one place.

`claude-china` gives each profile its own provider, endpoint, credentials,
proxy, and default arguments. Use the profile from `claudec` or the Desktop
terminal workspace to launch Claude Code, Codex, Grok, Antigravity, DeepSeek
Harness, Kimi Code, Qwen Code, or GLM through Claude Code.

Repository: [invoker-bot/Claude-China](https://github.com/invoker-bot/Claude-China)
· Desktop: [Download](https://github.com/invoker-bot/Claude-China/releases/latest)
· PyPI: [claude-china](https://pypi.org/project/claude-china/)
· CLI: `claudec`

![Claude China desktop: Claude, Codex, Grok Bot and Antigravity with launch controls and shared settings](https://raw.githubusercontent.com/invoker-bot/Claude-China/main/docs/screenshots/desktop-apps.png)

**Your apps, one launcher.** Start Claude, Codex, Grok Bot and Antigravity with shared or
per-app environment settings, and check for launcher updates from the header.

## Features

- Manage multiple profiles from one command-line interface
- Use API keys, isolated login directories or [Antigravity's native account](#antigravity-cli-login-and-api-setup)
- Configure a custom endpoint and proxy for each profile
- Forward arguments to the underlying AI CLI
- [Delegate a task to another CLI](#delegate-to-another-cli) from a desktop or terminal agent and resume its session
- Set per-profile default arguments such as `--model`
- Upgrade all supported AI CLIs, or select and exclude tools explicitly
- Standalone Windows, macOS and Linux desktop launcher
- Download missing desktop apps through current official OS-specific installers or stores
- Desktop display languages: English, Simplified Chinese and Traditional Chinese
- Open project terminals and manage CLI profiles in the desktop app
- Search local CLI session history and resume a specific conversation
- Pin favorite project folders and start new sessions with the selected profile
- Inspect local token usage, tool calls, models, estimated API costs and daily trends
- Check the exit region and enable reversible Windows network protection while keeping WebRTC enabled

## Desktop tour

Screenshots use the English interface and sample data. Local statistics are
available in v0.4.3.

<details>
<summary><strong>Understand your usage — local statistics</strong></summary>

Compare token usage, active sessions and projects by day, application or model.
Explore Bash, Read, Write and MCP call counts, plus estimated API-equivalent
token costs with visible pricing sources and coverage.
Statistics are indexed locally in the background. Missing usage is clearly
marked, including Grok Bot's activity-only records. See the
[statistics guide](docs/desktop-statistics.md) for supported sources and limits.

![Local statistics: token usage, active sessions, projects and daily trends in English](https://raw.githubusercontent.com/invoker-bot/Claude-China/main/docs/screenshots/usage-statistics.png)

</details>

<details>
<summary><strong>Pick up where you left off — searchable session history</strong></summary>

Find a previous Claude Code, Codex CLI or Grok CLI session by title, project path
or session ID, then continue it in the original project directory. History follows
the selected profile and includes sessions started outside the launcher.

![My terminals: search project history and resume a selected CLI session](https://raw.githubusercontent.com/invoker-bot/Claude-China/main/docs/screenshots/terminal-history.png)

</details>

<details>
<summary><strong>Start something new — favorite project folders</strong></summary>

Keep frequently used folders within reach. Choose a CLI profile, start a fresh
session in a favorite project, or open its folder and terminal directly.

![My terminals: favorite project folders and new-session actions using a Codex CLI profile](https://raw.githubusercontent.com/invoker-bot/Claude-China/main/docs/screenshots/favorite-projects.png)

</details>

<details>
<summary><strong>Set it once — proxy and environment settings</strong></summary>

Manage shared environment variables and per-app overrides in the Settings tab.
Optionally derive proxy variables from the system HTTP proxy and require launch
checks before opening an app.

![Settings: system proxy checks, automatic proxy environment variables and shared configuration](https://raw.githubusercontent.com/invoker-bot/Claude-China/main/docs/screenshots/desktop-settings.png)

</details>

<details>
<summary><strong>Make it yours — display language</strong></summary>

Choose **Settings → General → Display language**, with English,
Simplified Chinese, Traditional Chinese and a system default. Language changes
apply immediately, including the tray and macOS application menu, and are saved
automatically without discarding unfinished settings. Available since v0.4.2.

![English desktop settings with display language selection](https://raw.githubusercontent.com/invoker-bot/Claude-China/main/docs/screenshots/desktop-language-en.png)

</details>

## Installation

Install the CLI from PyPI:

```bash
python -m pip install claude-china
```

For local development, install the checkout in editable mode:

```bash
python -m pip install -e .
```

Download the desktop app from
[GitHub Releases](https://github.com/invoker-bot/Claude-China/releases/latest).
It includes Python and the desktop dependencies; installing the CLI is optional.

Release tags publish Windows, macOS and Linux installers plus the CLI directly
to GitHub Releases. Older releases may not contain every platform asset.

| Platform | Download | Install | Uninstall |
| --- | --- | --- | --- |
| Windows x64 | `*-windows-x64-setup.exe` | Run the installer | Settings → Apps → Installed apps → Claude China |
| macOS Apple Silicon | `*-macos-arm64.dmg` | Drag Claude China to Applications | Quit the app, then move it to Trash |
| macOS Intel | `*-macos-x64.dmg` | Drag Claude China to Applications | Quit the app, then move it to Trash |
| Debian / Ubuntu x64 | `*-linux-x64.deb` | Open with the software installer, or `sudo apt install ./<file>.deb` | Software manager, or `sudo apt remove claude-china-desktop` |
| Fedora x64 | `*-linux-x64.rpm` | Open with the software installer, or `sudo dnf install ./<file>.rpm` | Software manager, or `sudo dnf remove claude-china-desktop` |

In the desktop app, choose **检查更新** (Check for updates) in the top-right
corner, or **Claude China → 检查更新…** on macOS. The system tray
menu also has **检查更新…**. In Settings → **版本更新**, choose **下载更新** (Download),
then **安装并重启** (Install and restart). Returning to that page keeps the current
download or prepared update; switching pages does not cancel a download.
Checks are manual and use the latest
stable GitHub Release for your OS and architecture. Downloads show progress,
can be cancelled and must pass SHA-256 verification before installation.
Save or cancel any unsaved settings changes before restarting.
Windows/Linux integrate the titlebar into the page navigation, with minimize,
maximize/restore and close buttons, header dragging and edge resizing. Closing
still follows the platform's tray policy. There is no extra native window menu bar.
The tray also provides **设置…** (Settings), **发布页面** (Release page) and
**退出** (Quit). On macOS the standard application menu retains Settings,
Check for updates, About, Hide and Quit (Cmd+Q).

The display-language preference is stored as `language` in
`~/.claudec/desktop.yaml` (`system`, `en`, `zh-CN`, or `zh-TW`). System default
uses the operating system's display language when the launcher opens; unsupported
languages fall back to English. Changing it does not alter the system language,
timezone, region, launch environment, profile names, project paths or session
titles. It does not change the underlying AI apps' or CLIs' own language.

Settings → **安全检查** shows local timezone/language/region and checks the
current public-IP region before each app launch or restart. Unsupported regions
and, by default, unknown/failed checks block launching without stopping an
already running app. The settings include automatic-check and strict-mode
switches. **检查环境** queries the exit country and reads local settings. On Windows, **启用网络防护** restricts the selected app to the pinned
HTTP proxy endpoint; **还原网络防护** removes its protection in one click.
Region eligibility does not guarantee account safety. See the
[environment check guide](docs/desktop-safety.md) for supported rules, network
privacy, limitations and maintenance.

Windows upgrades the registered installation; macOS replaces the installed app
after Developer ID/Gatekeeper verification; Linux requests system authorization
and upgrades through apt/dnf. macOS needs an Applications folder you can write
to; Linux needs `pkexec` and a desktop authentication agent. Development/unpacked
copies can check releases and open the download page but do not self-install.
Updating restarts only the launcher, leaving launched provider apps running.
Failures are shown in the launcher when it reopens.

You can also install a newer package over the existing installation.
Uninstalling preserves profiles and settings in `~/.claudec/`, legacy files in
`~/.code-ai/`, and your login credential directories.
The v0.3.0 release predates the update controls; install v0.4.0 or later manually once
to enable subsequent in-app updates on Windows and Linux.

CLI requirements:

- Python 3.9 or later
- At least one supported AI CLI installed and available on `PATH`
- Node.js and npm for npm-backed CLI upgrades; PowerShell or Bash/curl for Antigravity's official installer

Desktop requirements: Windows 10/11, macOS 12 or later, or a Linux desktop with
GTK 3 and WebKitGTK 4.1 (Ubuntu 22.04 or later; Fedora 40 or later). Windows
setup installs Microsoft's WebView2 Runtime if it is missing, which requires
internet access. Linux package managers resolve system GUI dependencies.
The launcher does not install provider CLIs. When a supported desktop app is
missing, it can download or open the app's official installer as described below.
On Linux, Antigravity and Grok Bot desktop commands are detected automatically; select an
installed executable in settings for other or portable desktop apps. Terminal
commands such as `claude`, `codex`, `grok` and `agy` are not treated as desktop apps.

Windows signing service enrollment is pending; Windows installers are currently
unsigned. macOS packages are ad-hoc signed and not notarized. Download the DMG
from GitHub Releases and install or replace the app manually; ad-hoc packages are
not eligible for in-app macOS installation. Developer ID signing and Apple
notarization can be enabled once credentials are configured; see the
[signing setup guide](packaging/desktop/SIGNING.md). A valid Windows signature
does not guarantee that a new download has sufficient SmartScreen reputation.

### Upgrading from code-ai / AI Launcher

The 0.2 series renames the distribution from `ai-code-switcher` to `claude-china`,
the command from `code-ai` to `claudec`, and the desktop app to **Claude China**.
The Python module is now `claude_china` (`python -m claude_china.cli`).

For desktop use, quit the old launcher from its tray menu, remove the old
Python-based **AI Launcher** / **Claude China** desktop shortcut, and install
the native package from GitHub Releases. On macOS the old shortcut is an
AppleScript `.app` on the Desktop; the new app belongs in Applications.

For CLI use, run:

```bash
python -m pip install --upgrade claude-china
```

Configuration now lives in `~/.claudec/`. On first use, missing `config.yaml`
and `desktop.yaml` files are automatically imported from `~/.code-ai/`.
Existing files in the new directory take priority; files are never merged or
overwritten by this import. Old files remain as a backup and are not kept in
sync with subsequent changes. Login credential paths stay unchanged, so no
credentials need to be copied.

New icon and update caches also use `~/.claudec/`. Existing caches and active
update jobs stay in their original locations. On an existing installation,
the launcher also coordinates with the old instance lock to avoid opening
two windows across versions.
You can then remove the old distribution with `python -m pip uninstall ai-code-switcher`.

For existing scripts that still use `code-ai`, upgrade the compatibility package:

```bash
python -m pip install --upgrade ai-code-switcher
```

Starting with `ai-code-switcher` 0.1.24, the old package automatically installs
`claude-china`. Both `code-ai` and `python -m code_ai.cli` forward to the new
CLI and print a deprecation warning to stderr. Arguments, stdout and exit codes
are preserved. Switch scripts to `claudec` when convenient; removing the old
package afterwards leaves the new CLI installed. Internal Python imports should
use `claude_china`. Versions pinned below 0.1.24 retain the old implementation.
See the [compatibility package](https://github.com/invoker-bot/Claude-China/tree/main/compat/ai-code-switcher) for details.

## Quick start

Create a profile interactively, then launch it:

```bash
claudec add
claudec list
claudec show my-claude
claudec run my-claude
```

Arguments after the profile name are forwarded to the underlying CLI:

```bash
claudec run my-claude -p "Review this repository"
claudec run my-codex --model o3
claudec run my-grok --help
```

Useful commands:

```text
claudec list                         List configured profiles
claudec add                          Add a profile interactively
claudec edit <profile> --proxy ...   Edit a profile without losing its saved key
claudec show <profile>               Show profile details with masked credentials
claudec doctor [profile]             Validate local configuration and CLI detection
claudec remove <profile>             Remove a profile
claudec upgrade                      Upgrade installed CLI tools
claudec skills install               Install the CLI delegation skill for a calling agent
claudec --version                    Show the installed version
claudec --help                       Show command help
```

The supported AI CLIs are:

- Claude Code: `@anthropic-ai/claude-code`
- OpenAI Codex: `@openai/codex`
- Grok: `@xai-official/grok`
- Antigravity CLI: native `agy` command, installed by Google's official installer
- DeepSeek Harness: `@deepseek-ai/dsh` (`dsh`)
- Kimi Code CLI: `@moonshot-ai/kimi-code` (`kimi`)
- Qwen Code: `@qwen-code/qwen-code` (`qwen`)
- GLM Coding Plan: Claude Code with a BigModel or Z.ai API key

`claudec upgrade` updates detected installations by default. For npm tools, it
uses the active global npm package when its command matches the one claudec
resolves. Antigravity uses its detected CLI, and ZCode uses the configured
installation directory. Specify tool names to install them for the first time
or to upgrade only those tools. Repeat `--exclude` to skip specific tools.

```bash
claudec upgrade
claudec upgrade claude codex
claudec upgrade --exclude grok --exclude antigravity
claudec upgrade antigravity
claudec upgrade deepseek kimi qwen
claudec upgrade zcode
```

DeepSeek Harness publishes prereleases under the npm `latest` tag. Check the
current Node.js requirement with `npm view @deepseek-ai/dsh@latest engines.node`.
If your Node.js version is incompatible, `claudec upgrade` prints a warning to
stderr, keeps the installed `dsh`, and continues with the other tools. An
explicit request such as `claudec upgrade deepseek` reports the required range
and stops before installing anything. Switch to a compatible Node.js version and
retry the command.

For a first ZCode installation or a new release, claudec builds the standalone
executable from the official stable source using Git, Node.js, and npm. It
checks the executable before installing it to `~/.local/bin`.
Use `ZCODE_DIST_BIN_DIR` to choose a different destination and make sure the
directory is on `PATH` to run the `zcode` command. [Official ZCode releases](https://github.com/zai-org/ZCode/releases)

Antigravity uses Google's native installer and
self-updater, never an npm compatibility package. Every selected CLI is checked
by running its actual `--version` command after installation. npm-backed tools
also compare that version with the package metadata and reject PATH shadowing or
a stale native executable. Upgrades stop before changing packages when a process
is still running from the current installation; close those sessions or background
servers and retry instead of allowing a partial update. `claudec doctor --versions`
checks executable versions for profile clients without upgrading.
For Grok, the upgrade also refreshes the binary in each login profile's
credentials directory. Grok stores a separate binary under `GROK_HOME/bin`, so
updating only the global npm package can leave a login profile running an old
version. The upgrade enables npm install scripts and verifies the actual binary
version in the default home and every login home; an unchanged or missing binary
causes the command to fail. Restart running Grok sessions after upgrading.

For Grok, `claudec run` prefers the official package in the active npm global
prefix, so an older native installation earlier on `PATH` cannot shadow the
package updated by `claudec upgrade`. Native installations remain supported
when the npm package is absent. Login credentials still use the profile's own
`GROK_HOME`.

## Delegate to another CLI

Install the bundled [`claudec-delegate` skill](src/claude_china/skills/claudec-delegate/SKILL.md)
in the **calling agent**. The caller can be a desktop app, editor or terminal
agent that loads skills and can run local commands. The child always runs as
a CLI with an existing `claudec` profile. It needs no skill installation.

**Every `claudec skills call` requests execution without tool approval prompts.**
This includes new and resumed sessions. Children can run commands and change
files without confirmation. **Codex also runs without its sandbox** and can
access files outside the working directory with the caller's OS permissions.
Use external isolation for untrusted tasks or read-only work. See the
[native approval options](src/claude_china/skills/claudec-delegate/references/cli.md#tool-approvals).
These flags apply only to delegated turns. Ordinary `claudec run` commands
and desktop launches keep their existing settings.

1. Install a CLI release that includes `claudec skills`, or run
   `python -m pip install -e .` in this checkout. Check that the caller can
   run `claudec` and the target CLI in its environment.
2. Choose the skills directory the **caller** reads. Run one of the following
   commands per caller and reload its skills or start a new conversation.

   ```sh
   # Codex desktop and CLI, and other agents using ~/.agents/skills
   claudec skills install
   # Claude Code with its standard configuration directory
   claudec skills install --dir "~/.claude/skills"
   # Other callers or a custom profile home
   claudec skills install --dir "/path/to/caller/skills"
   ```

   Each command installs a `claudec-delegate` subdirectory, including the
   [CLI flag and response guide](src/claude_china/skills/claudec-delegate/references/cli.md).
   Repeating the command is safe. To refresh differing bundled files after a
   package upgrade, review local edits first and add `--force`. Other files stay
   in place. See [Codex skill locations](https://developers.openai.com/codex/skills/)
   and [Claude Code skills](https://code.claude.com/docs/en/skills).
3. Run `claudec skills profiles` to find the child's exact profile name and
   CLI type without displaying keys or URLs. If needed, use `claudec add` and
   finish login before delegating. The `configured` and `installed` fields check
   local setup only. Empty login directories fail this check. Antigravity uses
   the native account, so `skills call` checks `agy login --status` before
   sending a task for a login profile. Listing profiles does not check accounts.

For example, ask Codex **“Use $claudec-delegate with my team-review profile
to check the parser tests, then ask that same session for one missing case.”**
In Claude Code, invoke `/claudec-delegate` with the task.

For a Claude Code profile named `team-review`, the equivalent commands are
shown below. The first previews the argument list without contacting a model.
Replace `CHILD_ID` with the `session_id` from the second command.

```sh
claudec skills call team-review -m sonnet --effort high -p "Check the parser tests." --dry-run
claudec skills call team-review -m sonnet --effort high -p "Check the parser tests."
claudec skills call team-review -m sonnet --effort high --session CHILD_ID -p "Give one missing case."
```

Pass the prompt as one argument. For mixed quotes or multiple lines, use
`-p -`, send UTF-8 text through stdin and close it. The skill's
[quoting and encoding examples](src/claude_china/skills/claudec-delegate/references/cli.md#prompt-quoting-and-encoding)
show how to match both ends of the pipe in PowerShell and POSIX shells.
`--dry-run` skips stdin and replaces the prompt with `<prompt>`.

Reuse the same profile and working directory. Prefer an explicit
ID when several agents share the directory. `--continue` selects the latest
session where supported. DeepSeek needs the exact ID. The helper skips
`default_args` and preserves profile authentication, proxy and launcher checks.

### Handle child questions and failures

Each `claudec skills call` turn writes one JSON object to stdout, including
when the child fails. The command consumes the native JSON or JSONL stream.
Capture stdout on nonzero exits too. A dry run only previews arguments.

```json
{
  "status": "needs_input",
  "reply": "Which parser should I check?",
  "session_id": "0526d050-dc9e-46d2-9186-552a5647dfe3",
  "reason": "question",
  "exit_code": 0,
  "error": null
}
```

The parent handles each question. If the task already specifies the YAML
parser, answer directly. If the choice belongs to the user, offer the options
through the parent's own interaction tool or chat and wait for their answer.
Then continue in the same directory with the original profile, child ID and
explicit model and effort. Check the next status and repeat for new questions.
See the [two-way conversation examples](src/claude_china/skills/claudec-delegate/references/cli.md#two-way-conversation)
for handling a choice shared by several children.

```sh
claudec skills call team-review -m sonnet --effort high --session 0526d050-dc9e-46d2-9186-552a5647dfe3 -p "The YAML parser. Continue the review."
```

| `status` | What the caller should do |
| --- | --- |
| `completed` | Read the final answer from `reply`. |
| `needs_input` | Use `reply` as the question. Send the answer in the original session. |
| `blocked` | Check for a policy restriction or interactive prompt that still requires human action. Inspect partial work after an idle timeout. |
| `timeout` | Check for partial changes before resuming. |
| `auth_required` | Check `reason` for missing credentials, a missing login, an expired login or an invalid key. Repair the selected profile before retrying. |
| `quota_exceeded` / `rate_limited` | Check the account's available quota or wait for the rate limit to clear. |
| `failed` | Inspect `reason` and any safe `error` detail. Missing or mismatched session IDs must be resolved before continuing. |

The wrapper exits with 0 for `completed` and `needs_input`, 124 for `timeout`,
and a nonzero code for other failures. The JSON `exit_code` is the child's own
code or `null` if it never ran. Check `status` even if that code is zero.
The ID may be `null` if the child never supplied one. Pause that task and
recover its ID before answering. Never use `--continue` to guess between
parallel tasks. Check authorization even if an approval is phrased as an
ordinary question.

In Windows router mode, each Claude or GLM turn waits up to 20 seconds for
its guard to exit and checks that the network rules have cleared. You can
resume a completed turn immediately. If release cannot be confirmed, the
command returns `blocked` with `router_guard_pending` for an otherwise successful
turn. Keep its reply and session ID. Check the CLI / Playwright guard before
continuing. Repeating the task could duplicate changes.

The default child deadline is 600 seconds. After 180 seconds without output,
the runner stops the child and reports `blocked` with `idle_timeout`. Adjust
these with `--timeout 900 --idle-timeout 300`. Set `--idle-timeout 0` for a
quiet tool while retaining the overall deadline. Make the parent process's
timeout longer to allow startup and cleanup. A stop does not undo edits.
Question detection uses explicit events and common phrasing. Authentication
and quota failures depend on diagnostics from the CLI or provider. Sessions
must have been saved by the child before they can be resumed.

## Profiles and configuration

Profiles are stored in `~/.claudec/config.yaml`. Use API mode when the profile
should provide a token or API key. Use login mode for the CLI's own sign-in.

Example configuration:

```yaml
profiles:
  claude-api:
    name: claude-api
    type: claude
    mode: api
    base_url: https://api.anthropic.com
    token: sk-ant-...
    default_args:
      - --model
      - claude-sonnet-4-5

  codex-api:
    name: codex-api
    type: codex
    mode: api
    base_url: https://api.openai.com/v1
    api_key: sk-...

  codex-login:
    name: codex-login
    type: codex
    mode: login
    credentials_path: ~/.codex-profiles/work
    proxy: http://127.0.0.1:7890

  grok-api:
    name: grok-api
    type: grok
    mode: api
    base_url: https://api.x.ai
    api_key: xai-...

  antigravity-api:
    name: antigravity-api
    type: antigravity
    mode: api
    base_url: ""
    api_key: gemini-...

  antigravity-login:
    name: antigravity-login
    type: antigravity
    mode: login
```

Directory-based login profiles isolate credentials through the CLI's home
environment variable. Antigravity login profiles share the current `agy`
account in the operating-system keyring. API profiles set the selected
provider's endpoint and authentication variables.

Keep tokens and personal configuration out of source control. `claudec show`
masks saved credentials by default; use `--reveal` only when disclosure is
intended. Interactive secret prompts hide input on a terminal. For scripted
creation or editing, pass the secret through standard input rather than command
arguments or shell history:

```bash
printf '%s\n' "$GEMINI_API_KEY" | claudec add \
  --name google --type antigravity --secret-stdin
claudec edit google --default-args "--model your-model"
claudec doctor google --versions
```

Profile mutations use a cross-process read/modify/write transaction. Invalid
provider IDs, authentication modes, URLs, proxies and relative login directories
are rejected instead of being silently reinterpreted.

### DeepSeek, Kimi, Qwen and GLM

Use `claudec add` or **我的终端 → 新增配置** to select a tool. Both entry points
share the key, endpoint, proxy and default arguments. Kimi, Qwen and GLM API
profiles also accept a model override through `claudec add --model`,
`claudec edit --model`, or the **模型** field.

| Profile type | Client | Default API setup |
| --- | --- | --- |
| `deepseek` | [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | DeepSeek API key and the client’s built-in endpoint |
| `kimi` | [Kimi Code CLI](https://github.com/MoonshotAI/kimi-code) | Kimi Code key, `https://api.kimi.com/coding/v1`, `kimi-for-coding` |
| `qwen` | [Qwen Code](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/auth/) | DashScope key, `https://dashscope.aliyuncs.com/compatible-mode/v1`, `qwen3-coder-plus` |
| `glm` | [Claude Code with GLM](https://docs.bigmodel.cn/cn/coding-plan/tool/claude) | BigModel Coding Plan key, `https://open.bigmodel.cn/api/anthropic`, `glm-5.3-flash` |

Choose the base URL and model that match your key for Kimi Platform, Alibaba
Coding Plan or regional endpoints. For a [Z.ai Coding Plan key](https://docs.z.ai/devpack/tool/claude),
set the GLM base URL to `https://api.z.ai/api/anthropic`.

API profiles for these four tools use their own client data directories under
`~/.claudec`. DeepSeek, Kimi and Qwen also support login profiles. Select a
credentials directory, then sign in through the DeepSeek Web UI, Kimi `/login`,
or Qwen `/auth`. DeepSeek opens the Harness Web UI when launched without
arguments. Use `web` before Web options, or select a native profile explicitly.

```bash
printf '%s\n' "$DASHSCOPE_API_KEY" | claudec add --name work-qwen --type qwen --secret-stdin
claudec run work-qwen
claudec run my-deepseek web --no-open
claudec run my-deepseek --profile headless "Summarize this project"
```

### Agent-purge personas

Install [agent-purge](https://zichuanlan.github.io/agent-purge/reference/cli) on
`PATH` and manage its persona library with `claudec agent-purge`. The subcommand
forwards arguments and returns the tool's exit status. `claudec agent-purge web`
opens its local console.

```bash
npm install -g agent-purge
claudec agent-purge ls
claudec agent-purge use <persona-id>
```

Each profile has its own `agent_purge` setting in `~/.claudec/config.yaml`,
which defaults to off. Choose **使用 agent-purge** in the Desktop profile editor
or answer `y` to `Use agent-purge for this profile?` during `claudec add`.
For an existing profile, you can also set `agent_purge: true` in its YAML entry.
Run `claudec run work-qwen` or launch the profile from Desktop to use its saved
setting. The wrapper uses the active persona and mode from agent-purge and passes
through the profile’s credentials, proxy, directory and CLI arguments. Profile
wrapping supports Claude Code, Codex, Grok, Antigravity, Kimi, Qwen and GLM.
DeepSeek Harness profiles use the native `dsh` entry point. For executable-bound
CLI TUN or Claude router protection, turn off agent-purge in the profile before
launching.

### Codex CLI API authentication

Each Codex API profile uses its own `CODEX_HOME` under
`~/.claudec/codex-api/<profile-name-hash>`. Before starting the CLI, the launcher
establishes API-key authentication with `codex login --with-api-key`, passes the
key through standard input, and verifies the selected authentication. A failed
login or verification stops the launch. Command-line launches, desktop launches
and resumed sessions use the same profile authentication.

The isolated home has its own settings, credentials and sessions. Existing
`~/.codex` settings and sessions remain in that directory; put the options needed
by the API profile in its `default_args` or isolated `config.toml`. The desktop
history and usage views include the new profile directory. Renaming an API
profile selects a new directory because the name determines its location.

To check the selected profile without its saved session arguments:

```bash
claudec run --no-default-args codex-api login status
```

The result should report `API key configured` or `Logged in using an API key`,
depending on the Codex version. This confirms the local authentication method;
the server validates the key and API account access when a request is sent. See OpenAI's
[Codex authentication documentation](https://developers.openai.com/codex/auth/).

### Antigravity CLI login and API setup

**Account login.** Use an up-to-date native `agy` with `--settings` and
`login --status` support. In the desktop profile editor, select **Antigravity
CLI → Sign in with agy**. From a terminal, create a separate login profile to
keep any existing API profile intact.

```bash
claudec add --name antigravity-login --type antigravity --mode login
claudec run antigravity-login login --status
# Only if signed out
claudec run antigravity-login login
claudec run antigravity-login
```

Use `claudec run antigravity-login login --no-browser` to open the sign-in
link yourself. Chat defaults such as `--model` are skipped for `login` and
`logout`. If you convert an API profile with `claudec edit NAME --mode login`,
its saved API key and endpoint are removed from that profile.

All Antigravity login profiles use the same signed-in account. You can give
each one different proxy and launch options. Omit `--credentials-path`. A
sign-out through `agy` affects the other login profiles too. Claude China
does not copy OAuth tokens or change your home directory. See Google's
[authentication guide](https://antigravity.google/docs/install/?tab=cli).

Login launches clear inherited Gemini API variables and use a
[session-only settings override](https://antigravity.google/docs/cli/reference/)
to set `modelProvider` to the empty string. This keeps Google sign-in working
even when Gemini API mode is enabled on disk. Inline `--settings` overrides are
preserved. If passing a settings file, include `"modelProvider": ""` in it.

**Gemini API key.** Creating or saving an API profile explicitly enables
`"modelProvider": "gemini"` in `~/.gemini/antigravity-cli/settings.json` while
preserving other settings. To repair that setting without recreating a profile:

```bash
claudec configure antigravity
claudec doctor antigravity-api
```

Existing profiles with `type: antigravity-cli` are automatically migrated to
`type: antigravity`; their endpoints, keys and arguments are preserved. Google's
own `~/.gemini/antigravity-cli/` directory name remains unchanged.

Only setting `GEMINI_API_KEY` is not sufficient. Claude China validates both the
key and this setting before launch, and supplies `GOOGLE_GEMINI_BASE_URL` only
when a custom endpoint is configured. See Google's
[Gemini API documentation](https://antigravity.google/docs/gemini-api/).

Review Google's
[third-party software FAQ](https://antigravity.google/docs/faq/) before wrapping
consumer-plan account sessions. Antigravity session history and usage statistics
are also not claimed in this release; the desktop UI marks those capabilities as
unavailable rather than displaying zero.

### Open Claude Code's login link manually

Claude Code login profiles use manual browser login by default, including
existing profiles that have no `manual_browser_login` setting. You can check
or change **手动打开登录链接** in the desktop profile editor, or run:

```sh
claudec login-browser PROFILE manual
claudec run PROFILE
```

Copy the link shown in the terminal (or press `c` when Claude Code offers it)
and open it in your chosen browser. If Claude Code asks for an authorization
code, paste that code back into the terminal. `claudec login-browser PROFILE
auto` restores automatic opening. This profile setting also suppresses other
browser-opening requests initiated by that Claude Code process; it does not
change the system's default browser. It relies on Claude Code honoring its
`BROWSER` environment variable; the Windows flow has been checked with Claude
Code 2.1.308. The setting does not affect Codex, Grok, or API profiles.

### Default launch arguments

`default_args` can be a YAML list or a single string:

```yaml
profiles:
  claude-api:
    name: claude-api
    type: claude
    default_args: "--model claude-sonnet-4-5"
```

Profile defaults are appended after command-line arguments. This lets a
profile pin a value such as `--model` when the CLI uses the last occurrence of
a flag. Skip profile defaults for one launch with:

```bash
claudec run --no-default-args claude-api --model claude-opus-4-5
```

## Desktop launcher

The standalone desktop launcher provides a graphical interface for Claude,
Codex, [Grok Bot](https://cursor.com/download/bot) and Google Antigravity desktop apps.
Install it from GitHub Releases and open **Claude China**
from the Start Menu, Applications, or your Linux application menu.

```bash
claudec desktop download     # optional: print the Release download URL
```

`claudec desktop install` and `uninstall` are retired and display migration
instructions. The operating system owns installation, shortcuts and removal.

Only one launcher runs per user. Opening the app again restores and brings
the existing window forward. On Windows and macOS, closing the window hides it
in the system tray (the menu bar on macOS).
Click the tray icon or choose **打开 Claude China** to reopen the window;
choose **退出** from the tray menu to exit the launcher completely.
On Linux, closing the window exits the launcher, including on desktops without
a notification tray.

The launcher uses the terracotta **Claude China** mark for its window, shortcut,
tray and footer. The tray/menu-bar and footer marks briefly breathe and turn
when the launcher opens or an action runs, then return to rest. Shortcut and
window-title icons stay static. See the [icon preview](docs/branding/preview.html)
and [asset notes](docs/branding/README.md).

On Windows, the launcher and its shortcuts share a taskbar identity. Icon files
use a content-based filename so new artwork gets a fresh Shell cache entry.
The Windows installer updates the Start Menu shortcut and optional desktop
shortcut. Restart the launcher after upgrading to refresh the taskbar icon.

Desktop settings are stored separately in `~/.claudec/desktop.yaml`. The
launcher can check the system proxy and apply common or per-application
environment variables; per-application values take precedence.

In **设置 → 通用设置**, **自动添加代理环境变量** (off by default,
`auto_proxy_env` in the configuration) reads the current static HTTP proxy on
every launch and supplies both `HTTP_PROXY` and `HTTPS_PROXY`. Lowercase aliases
are kept in sync for clients that prefer them. Explicit common and then per-app
variables override these defaults. The derived address is not saved to disk or
written into the system environment.

Windows reads the enabled Internet Settings HTTP endpoint (including
`http=host:port;https=...` lists); macOS reads the global HTTP host/port from
`scutil --proxy`; Linux uses `http_proxy`/`HTTP_PROXY`, then GNOME's manual HTTP
proxy. HTTP URLs, host/port pairs and IPv6 are supported; a bare HTTP host uses
port 80. PAC-only, SOCKS-only, missing/invalid endpoints and unreadable settings
cancel the launch with an error **before stopping an already running app**.
This validation remains mandatory while auto-add is enabled, even if the
separate proxy-check switch is off or manual variables override the defaults.
GNOME proxies requiring authentication must instead be configured manually with
auto-add disabled.

Environment injection applies to directly launched processes. OS-brokered
activation (including Windows Codex MSIX activation, required for its package
context) may not forward custom variables to the application. The proxy
validation still runs before that activation.

### Environment check and WebRTC repair

For a network routed by the router without a local proxy, choose **设置 → 安全检查
→ 路由器模式**, or run `claudec network-mode router`. First
disable the system proxy and restore existing network guards for the target app
and CLI / Playwright. Managed launches query the exit country through one
independent Cloudflare HTTPS endpoint. Claude/Anthropic services, STUN, UDP and
DNS are not separately probed; browser WebRTC and IP reputation remain unverified. On Windows, managed Claude desktop and Claude CLI launches
also request administrator authorization for a running network guard. It
checks the route periodically and blocks registered Claude and Playwright EXEs
when the check fails or the monitor exits, while keeping the session open.
Failures use a non-modal Windows system notification instead of a dialog. A
Successful network and blocking-rule checks dismiss the notification and remove
only this guard's unchanged filters, automatically restoring application traffic.
On a later managed launch, an inactive blocked guard is also restored automatically
when the current region check allows it; Windows may request administrator
authorization to delete those filters. Failed or unknown checks never bypass the
strict-mode policy. The old process is no longer monitored; start a new managed session for renewed
protection. A crashed monitor cannot recover itself; the next managed launch
performs the same inactive-guard recovery after an allowed check.
Detection is not instantaneous; traffic may escape before the next check. Codex
and Grok receive startup checks only. The [路由器模式配置与测试教程](docs/router-mode.md)
walks through switching from TUN, checking a managed Playwright session,
testing a failure and restoring protection. See also the
[technical details](docs/desktop-safety.md#router-preflight-mode).

**设置 → 安全检查 → 检查环境** queries the public-IP country against the shared
policy and reads local proxy, browser policy and IPv6 settings. It does not
verify browser WebRTC, UDP or DNS exits, Claude-specific split routes or IP
reputation. Cloudflare sees the connecting public IP; ordinary DNS resolution
is still needed to reach it.

On Windows, select an installed app and choose **启用网络防护**. After Windows
administrator authorization, **固定 HTTP 代理** mode permits only TCP to the system HTTP proxy's
fixed IP and port (or localhost). All other outbound connections from the
covered EXEs are blocked, including UDP, IPv6 and direct TCP fallback. WebRTC
stays enabled; communication that cannot use the allowed proxy fails. The guard
does not change browser policies, system proxy settings or global firewall rules.

The guard covers EXEs in the selected installation, including bundled helpers,
for the current Windows user. Its persistent filters and restore metadata are
stored together in WFP; the launcher records enabled intent in
`~/.claudec/desktop.yaml`. Closing the launcher or disconnecting the proxy does
not remove protection. Each protected launch verifies the real filters, binary
paths and proxy endpoint even when region checks are disabled. Changes require
**重新应用网络防护**; an unverified protected launch is cancelled. Proxy environment
variables are pinned and bypass variables removed for protected launches.

For WebRTC UDP, enable TUN in your proxy client first, then select **指定 TUN
隧道（支持 WebRTC UDP）** and the connected adapter in Claude China. TUN routing
and DNS are managed by your proxy client. This mode does not require a system
HTTP proxy. TCP and UDP are restricted to the pinned tunnel GUID/LUID,
interface index and assigned source addresses, for IPv4 and IPv6. Missing or
changed tunnel identity blocks managed launches until protection is reapplied.
Packet-level rules additionally prevent the tunnel's pinned source addresses
from exiting another adapter, including established UDP flows after a route
change. This source-address restriction also applies to other processes using
those addresses.

**只允许 TUN 网络防护** is enabled by default (`safety_require_tun: true` on
Windows). Outside router preflight mode, a launch is cancelled unless the selected app has a verified TUN-mode
guard: no guard, an unverified guard, or fixed-proxy mode all block it. While an
app launched this way is running, the launcher re-verifies the guard every 30
seconds and stops the app with a notice if the tunnel or its rules disappear.
The WFP rules already fail closed, so this watch turns a silent stall into a
visible stop instead of adding a second leak path. Turn the switch off to allow
per-app fixed-proxy mode again; on macOS/Linux the switch is shown but not
enforced.

Choose **CLI / Playwright 浏览器** to protect browsers outside a desktop app's
installation. Standard Playwright caches are discovered automatically,
including `PLAYWRIGHT_BROWSERS_PATH` from common CLI settings. For custom paths,
hermetic (`PLAYWRIGHT_BROWSERS_PATH=0`) installations or browser channels, add
their browser/helper EXE paths explicitly. Registered EXEs are protected
regardless of their parent process; other uses of the same EXE are affected too.
New browser versions require reapplying protection.

`claudec` and terminals/CLI profiles opened by the desktop launcher inject a
Node preload into Playwright's driver, covering local Node/Python bindings.
Unregistered/custom browser EXEs are rejected before spawning. The gate checks
real WFP rules and tunnel identity without elevation. In TUN mode browser
children discard inherited proxy variables and Chromium uses
`--no-proxy-server`. When CLI protection is enabled, the CLI's own proxy
variables are also removed. External
launchers must integrate `desktop.playwright_guard.prepare_environment()` for
this pre-spawn check; registered EXEs remain protected without it. Remote,
WSL/container browsers and arbitrary native launchers are not automatically
covered. Restart existing CLI/browser processes after changing/restoring modes
to refresh launch options, and close managed terminals before uninstalling.

**还原网络防护** works without the proxy or target app being available, removes
only this app's owned filters and preserves other apps' protection. Windows
uninstallation cleans up owned network protection before deleting the launcher;
failed cleanup stops uninstallation. Guard buttons act immediately, independently
of the settings Save/Cancel buttons. Previously recorded browser-policy repairs
remain restorable through **还原浏览器策略**; new protection never writes them.

HTTP mode supports Windows with static HTTP proxy IPs/localhost; TUN mode
supports an explicitly selected connected tunnel. PAC, hostname-based proxy
endpoints and SOCKS-only configurations are not treated as HTTP protection.
Unregistered shared runtimes and tools outside the app installation, delegated
system-service DNS queries, and disclosure of local
adapter addresses through browser APIs are outside its scope. Updates to a new
installation path require reapplying protection before using that path; launching
such a new path outside the launcher is not covered by old executable filters.
Only use a dedicated app installation directory, not a shared runtime directory.

The country check does not test a protected browser's WebRTC route. See
[the native acceptance probe](tools/windows_network_guard_probe.py)
for isolated TCP/UDP, IPv4/IPv6, offline fallback, rollback and restore checks.
The [TUN acceptance probe](tools/windows_tun_guard_probe.py) creates two
disposable Wintun adapters and benchmark/documentation-only routes. It verifies
TCP, real Playwright HTTP and WebRTC UDP, new-browser rejection, IPv4/IPv6 route
fallback, existing UDP flows, disconnection and restoration. Its official
signed Wintun test dependency is not bundled or needed by the app; normal use
relies on the proxy client's existing TUN adapter.

The home window presents application cards with status, launch/restart and stop
controls. **设置** is a main navigation tab alongside **我的应用** and **我的终端**,
with categories for common settings, safety, each application, updates and About.
Switching tabs or categories keeps unsaved drafts in memory, and returning to
Settings restores the last category. **保存设置** applies the current category;
**取消修改** restores its saved values while staying on the page. Application paths
also take effect only after saving, and can be reset to automatic detection. Use the refresh button
to detect newly installed applications. Smaller windows use a scrolling layout
without resizing as fields are added.

Grok Bot has its own launch/restart, stop and settings controls, stored under
`apps.grok-bot`. On Windows, detection checks its registered installation and
`%LOCALAPPDATA%\Programs\Grok Bot\Grok Bot.exe`. On macOS, it finds `Grok Bot.app`
through Spotlight or the Applications folders and launches the bundle executable
directly to pass environment variables. On Linux, it resolves the installed
`grok-bot` desktop command. All platforms also accept a manually selected path.
Grok Bot desktop controls do not manage the separate Grok CLI or its profiles.

Antigravity desktop controls detect `Antigravity.exe`, `Antigravity.app` and the
Linux `Antigravity` command, with manual paths for portable installations. They
launch only the official app and never read its account credentials. Desktop
settings and safety checks are separate from `antigravity` CLI profiles.

### Installing missing desktop apps

When an app is not detected, its card offers **下载并安装** alongside the manual
path selector. Claude China reads the vendor's official download page, selects the
current package for the operating system and x64/ARM64 architecture, and then:

- Downloads direct EXE/DMG/DEB/RPM/AppImage packages with progress and cancellation.
- Opens Claude's official Microsoft Store listing on Windows, and downloads the
  Microsoft Store installer for Codex on Windows.
- Prefers DEB or RPM according to the Linux distribution. Grok Bot also offers
  AppImage through the official page.
- Downloads Antigravity's official Linux archive and opens it for extraction;
  this archive flow is not described as a completed installation.
- Falls back to the official installation page when no supported direct package
  exists or an official direct link rejects the request.

Download and redirect hosts are restricted to an application-specific official
allowlist. Windows installers are started only after a valid Authenticode
signature with an expected publisher is verified. The launcher never silently
accepts an unsigned installer, executes shell text from a download page, or
bypasses a vendor's installation confirmation. macOS and Linux continue through
their normal Gatekeeper, package-manager or archive flows.

Installers are kept under `~/.claudec/app-installers/` so a downloaded package can
also be opened manually. After the vendor installer finishes, use the app's refresh
button to detect it. This feature does not install Claude Code, Codex CLI, Grok CLI,
Antigravity CLI or provider accounts.

### My Terminals

**我的终端**, next to **我的应用**, manages the same CLI profiles as `claudec`,
including DeepSeek Harness, Kimi Code, Qwen Code and GLM. Search or filter
profiles, create supported API or login profiles, edit/rename, copy and delete
them.
Editing leaves an existing key unchanged when the key field is blank; explicitly
clear it to remove it. Stored keys are not returned to the page. Deleting a
profile keeps its project files and login directory. Refresh to load external
CLI edits; an outdated edit/delete is rejected instead of overwriting changes.

Choose a project directory, reopen a recent directory, open it in the system
file manager, or open an ordinary terminal. **启动终端** on a profile starts that
CLI in the selected directory with the saved arguments and environment. The
CLI must already be installed and visible on `PATH`. API/login settings and a
profile's explicit proxy take precedence; automatic system proxy validation and
the desktop safety rules also apply. An invalid proxy or failed strict safety
check prevents the CLI from starting. Ordinary terminals do not apply a profile.

**历史会话** reads the selected profile's local Claude Code, Codex CLI or Grok
CLI history, including sessions started outside the launcher. Search by title
or project and choose **继续会话** to resume the exact conversation. **常用项目**
keeps starred and recent directories ready for **新建会话** with the selected
profile. Missing directories are shown but cannot be launched. Resume repeats
the same environment checks and injection as a new session. For Antigravity,
DeepSeek, Kimi, Qwen and GLM, the workspace provides new-session launch controls.

Windows uses PowerShell, macOS uses Terminal (automation permission may be
required), and Linux uses an installed terminal such as GNOME Terminal, Konsole
or xterm. The shell remains open after the CLI exits. The selected profile is
read and checked again inside the new terminal, so credentials never need to be
written into shell history or temporary launch scripts. Profile variables apply
to that CLI process, not to later commands typed into the remaining shell.
See [terminal behavior and validation](docs/desktop-terminals.md).

## Development

Run the test suite and build the distribution locally with:

```bash
python -m pytest tests/ -q
python -m build
```

To run the desktop UI from source:

```bash
python -m pip install -e ".[desktop]"
claudec desktop run
```

Linux source development also needs PyGObject, GTK 3 and WebKitGTK 4.1. Native
installer builds and release validation are documented in
[packaging/desktop/README.md](packaging/desktop/README.md). Pushing a `v*` tag
builds the desktop packages for GitHub Releases and independently publishes
the CLI distribution to PyPI.

Pushes to `main` and pull requests run cross-platform source tests. Other
ordinary branch pushes do not run GitHub Actions. Release tags trigger automatic
validation and publishing; manual validation and optional dependency-cache
warming remain available. See [CI and dependency caches](docs/ci.md).

## References

Third-party Claude account-safety projects are tracked as git submodules under
[docs/refs](docs/refs/README.md). They are reference material only: clone with
`git clone --recurse-submodules` (or run `git submodule update --init`) to read
them, and note that they are not built, packaged or shipped with this project.

## License

[MIT](LICENSE)
