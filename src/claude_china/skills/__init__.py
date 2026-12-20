"""Install the bundled agent skill into a caller's skills directory."""

from pathlib import Path
from tempfile import NamedTemporaryFile


SKILL_NAME = "claudec-delegate"
SKILL_FILES = ("agents/openai.yaml", "references/cli.md", "SKILL.md")


def install_skill(directory=None, *, force=False):
    parent = Path(directory).expanduser() if directory else Path.home() / ".agents" / "skills"
    target = parent.resolve() / SKILL_NAME
    source = Path(__file__).with_name(SKILL_NAME)
    updates = {}
    # Check the whole bundle before changing any existing files. Keep unrelated
    # user resources, including on --force. Publish the entry point last.
    for name in SKILL_FILES:
        path = target / name
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(f"Refusing to install through a link at {path}")
        content = (source / name).read_bytes()
        if path.exists():
            if path.read_bytes() == content:
                continue
            if not force:
                raise ValueError(f"{path} differs from the bundled skill. Review it before using --force.")
        updates[path] = content
    for path, content in updates.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        stream = NamedTemporaryFile(dir=path.parent, delete=False)
        temp = Path(stream.name)
        try:
            with stream:
                stream.write(content)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    return target
