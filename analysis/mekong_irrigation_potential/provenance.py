"""Provenance helpers: record exactly which code produced a run.

Every run config written by the pipeline gets a ``provenance`` block from
:func:`provenance`, so results can be traced back at revision time.
"""

import platform
import subprocess
from datetime import datetime, timezone
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Stage packages whose checkout state we record.
STAGE_PACKAGES = ["geoaquacrop_preprocess", "geoaquacrop_simulate"]


def git_state(path):
    """Return commit hash, branch and dirty flag of the git checkout containing ``path``."""
    def git(*args):
        return subprocess.run(["git", "-C", str(path), *args],
                              capture_output=True, text=True).stdout.strip()

    commit = git("rev-parse", "--verify", "--quiet", "HEAD")
    if not commit:
        return {"commit": None, "note": "no git commit found (no commits yet, or installed from PyPI)"}
    return {
        "commit": commit,
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "dirty": bool(git("status", "--porcelain", "--untracked-files=no")),
    }


def provenance():
    """Collect versions and git commits of the study repo, stage packages and AquaCrop."""
    info = {
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "host": platform.node(),
        "python": platform.python_version(),
        "study_repo": git_state(REPO_ROOT),
        "aquacrop_version": version("aquacrop"),
    }
    for name in STAGE_PACKAGES:
        module_dir = Path(import_module(name).__file__).parent
        info[name] = {"version": version(name), "path": str(module_dir),
                      **git_state(module_dir)}
    return info


if __name__ == "__main__":
    import json
    print(json.dumps(provenance(), indent=2))
