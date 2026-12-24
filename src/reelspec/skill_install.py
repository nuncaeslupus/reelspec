"""`reelspec setup --skill`: copy the packaged skill where agents look for skills.

`~/.agents/skills/` is the folder several agents share; the agents of `OWN` read their own
folder instead, used when the agent is on this computer. A copy carries `STAMP`, the hash of
what was installed, so an update replaces reelspec's own copy and leaves one the user changed
(or made) as it is, unless `force`.
"""

import hashlib
import shutil
import tempfile
from pathlib import Path

SHARED = ".agents"
OWN = (".claude",)
STAMP = ".reelspec-installed"
LEFT_OUT = shutil.ignore_patterns("evals", "__pycache__", STAMP)


def _digest(folder: Path) -> str:
    """The hash of every file's path and bytes, but for the stamp."""
    digest = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and p.name != STAMP):
        name, data = path.relative_to(folder).as_posix(), path.read_bytes()
        digest.update(f"{name}\0{len(data)}\0".encode() + data)
    return digest.hexdigest()


def _changed(folder: Path) -> bool:
    """The copy at `folder` is not the one an install left there."""
    stamp = folder / STAMP
    return not stamp.is_file() or stamp.read_text(encoding="utf-8").strip() != _digest(folder)


def _install(skill: Path, target: Path, force: bool) -> str:
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        return f"{target} is a link or a file, not reelspec's own copy; left as it is."
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".reelspec-") as tmp:
        new, old = Path(tmp) / "new", Path(tmp) / "old"
        shutil.copytree(skill, new, ignore=LEFT_OUT)
        digest = _digest(new)
        if target.is_dir() and _digest(target) == digest:
            return f"The skill is already up to date in {target}."
        if target.is_dir() and _changed(target) and not force:
            return (
                f"The skill in {target} was changed by hand, so it was left as it is. "
                "`reelspec setup --skill --force` replaces it."
            )
        (new / STAMP).write_text(digest + "\n", encoding="utf-8")
        if target.is_dir():
            target.rename(old)  # gone with the temporary folder
        new.rename(target)
    return f"The skill is installed in {target}."


def install(skill: Path, home: Path, force: bool = False) -> list[str]:
    """Copy the folder `skill` for the agents of `home`; what happened in each place."""
    folders = [SHARED, *(name for name in OWN if (home / name).is_dir())]
    return [_install(skill, home / name / "skills" / "reelspec", force) for name in folders]
