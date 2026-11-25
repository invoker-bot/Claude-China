"""Build and install ZCode's standalone CLI from its official stable release."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen

from .config_paths import settings_lock
from .desktop.update_install import file_digest, write_json
from .providers import ZCODE_CLI
from .upgrades import version_from_output


REPOSITORY = "https://github.com/zai-org/ZCode.git"
RELEASE_API = "https://api.github.com/repos/zai-org/ZCode/releases/latest"
CLI_PACKAGE = Path("apps/zcode-cli/packages/cli")
RELEASE_TAG = re.compile(r"v\d+\.\d+\.\d+")


def _latest_tag():
    request = Request(RELEASE_API, headers={"User-Agent": "Claude-China",
                                           "Accept": "application/vnd.github+json"})
    try:
        with urlopen(request, timeout=20) as response:
            release = json.load(response)
        tag = release.get("tag_name", "")
        if release.get("prerelease") or release.get("draft") or not RELEASE_TAG.fullmatch(tag):
            raise ValueError()
        return tag
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        raise RuntimeError("Could not verify the latest stable ZCode release on GitHub.") from exc


def _destination(env):
    value = env.get("ZCODE_DIST_BIN_DIR")
    directory = Path(value).expanduser() if value else Path.home() / ".local" / "bin"
    executable = ZCODE_CLI.command + (".exe" if sys.platform == "win32" else "")
    return directory.resolve() / executable


def zcode_is_installed(env):
    return _destination(env).is_file()


def _run(argv, env, cwd=None, capture=False):
    return subprocess.run(argv, cwd=cwd, env=env, check=True, timeout=30 if capture else 1200,
                          capture_output=capture, text=capture, encoding="utf-8" if capture else None)


def _binary_version(binary, env):
    return version_from_output(_run([str(binary), "--version"], env, capture=True).stdout)


def _build(source, tag, env):
    npx_name = "npx.cmd" if sys.platform == "win32" else "npx"
    git, node, npx = (shutil.which(name, path=env.get("PATH")) for name in ("git", "node", npx_name))
    if not all((git, node, npx)):
        raise RuntimeError("Building ZCode CLI requires Git, Node.js and npm on PATH.")
    build_env = dict(env, CI="true", HUSKY="0", ELECTRON_SKIP_BINARY_DOWNLOAD="1")
    host = _run([node, "-p", "process.platform + '-' + process.arch"], build_env, capture=True).stdout.strip()
    match = re.fullmatch(r"(win32|darwin|linux)-(x64|arm64)", host)
    if not match:
        raise RuntimeError("The active Node.js platform is unsupported by the ZCode CLI build.")
    platform, arch = match.groups()
    target = ("win" if platform == "win32" else platform) + "-" + arch
    artifact = f"zcode-windows-{arch}.exe" if platform == "win32" else f"zcode-{target}"

    _run([git, "-c", "core.longpaths=true", "clone", "--depth", "1", "--branch", tag,
          "--single-branch", REPOSITORY, str(source)], build_env)
    package = json.loads((source / "package.json").read_text(encoding="utf-8"))
    manager = re.fullmatch(r"(pnpm@\d+\.\d+\.\d+)(?:\+sha\w+\.[0-9a-fA-F]+)?", package.get("packageManager", ""))
    if package.get("version") != tag[1:] or not manager:
        raise RuntimeError(f"ZCode {tag} does not provide the expected release and pinned pnpm version.")
    pnpm = [npx, "--yes", manager[1]]
    _run(pnpm + ["install", "--frozen-lockfile", "--prefer-offline", "--network-concurrency=8"], build_env, cwd=source)
    _run(pnpm + ["run", "build:sea:prepare"], build_env, cwd=source)
    _run([node, str(CLI_PACKAGE / "scripts/build-sea.mjs"), "--target", target], build_env, cwd=source)
    version = json.loads((source / "apps/zcode-cli/package.json").read_text(encoding="utf-8")).get("version", "")
    if not isinstance(version, str) or version_from_output(version) != version:
        raise RuntimeError("ZCode's CLI runtime version is missing from the build metadata.")
    return source / CLI_PACKAGE / "dist" / artifact, version


def _current_version(destination, receipt, tag, env):
    try:
        installed = json.loads(receipt.read_text(encoding="utf-8"))
        if installed.get("tag") == tag and installed.get("sha256") == file_digest(destination):
            version = _binary_version(destination, env)
            if version == installed.get("version"):
                return version
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        pass
    return None


def _install(binary, destination, expected, env):
    with tempfile.NamedTemporaryFile(prefix=".zcode-staged-", suffix=destination.suffix,
                                     dir=destination.parent, delete=False) as stream:
        staged = Path(stream.name)
    try:
        shutil.copyfile(binary, staged)
        staged.chmod(0o755)
        actual = _binary_version(staged, env)
        if actual != expected:
            raise RuntimeError(f"Built ZCode CLI reports {actual or 'no version'}; expected {expected}.")
        digest = file_digest(staged)
        try:
            staged.replace(destination)
        except PermissionError as exc:
            raise RuntimeError("Could not replace ZCode CLI. Close running ZCode sessions and check the installation directory.") from exc
        return digest
    finally:
        staged.unlink(missing_ok=True)


def upgrade_zcode(env):
    tag = _latest_tag()
    destination = _destination(env)
    receipt = destination.with_name(".zcode-release.json")
    try:
        with settings_lock(receipt):
            version = _current_version(destination, receipt, tag, env)
            if version is None:
                print(f"Building ZCode CLI from official release {tag}...", flush=True)
                with tempfile.TemporaryDirectory(prefix="claudec-zcode-") as directory:
                    # pnpm's workspace filters need the full path, including when Windows TEMP uses an 8.3 alias.
                    source = Path(directory).resolve() / "source"
                    binary, version = _build(source, tag, env)
                    sha256 = _install(binary, destination, version, env)
                    write_json(receipt, {"tag": tag, "version": version, "sha256": sha256})
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"ZCode CLI upgrade failed during {Path(exc.cmd[0]).name} (exit {exc.returncode}).") from exc
    except (OSError, ValueError, TypeError, AttributeError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"Could not build or install ZCode CLI {tag} at {destination}.") from exc
    return f"{version} ({tag}) at {destination}"
