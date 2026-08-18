"""
git_sync.py  –  Git sync operations for the inventory repo
"""

import subprocess
import shutil
from pathlib import Path
from dataclasses import dataclass


@dataclass
class SyncResult:
    success:  bool
    message:  str
    detail:   str = ""


def _run(args: list[str], cwd: str) -> tuple[bool, str, str]:
    """Run a git command, return (ok, stdout, stderr)."""
    try:
        r = subprocess.run(
            args, cwd=cwd,
            capture_output=True, text=True, timeout=30
        )
        return r.returncode == 0, r.stdout.strip(), r.stderr.strip()
    except subprocess.TimeoutExpired:
        return False, "", "Git command timed out (30s). Check your internet connection."
    except FileNotFoundError:
        return False, "", "Git is not installed or not on PATH."
    except Exception as e:
        return False, "", str(e)


def is_git_installed() -> bool:
    ok, _, _ = _run(["git", "--version"], cwd=".")
    return ok


def validate_repo(repo_path: str) -> SyncResult:
    """Check that the path exists and is a git repo."""
    p = Path(repo_path)
    if not p.exists():
        return SyncResult(False, "Folder does not exist", f"Path: {repo_path}")
    if not p.is_dir():
        return SyncResult(False, "Path is not a folder", f"Path: {repo_path}")
    if not (p / ".git").exists():
        return SyncResult(False, "Not a Git repository",
                          "This folder has no .git directory.\n"
                          "Clone your GitHub repo here first.")
    # Check there's a remote
    ok, out, err = _run(["git", "remote", "-v"], str(p))
    if not ok or not out.strip():
        return SyncResult(False, "No remote configured",
                          "The repo has no remote (e.g. GitHub).\n"
                          "Add one with: git remote add origin <url>")
    return SyncResult(True, "Repository looks good ✓", out.split("\n")[0])


def get_status(repo_path: str) -> SyncResult:
    """Return a short status string."""
    ok, out, err = _run(["git", "status", "--short"], repo_path)
    if not ok:
        return SyncResult(False, "Could not get status", err)
    if not out:
        return SyncResult(True, "Everything up to date")
    return SyncResult(True, f"{len(out.splitlines())} local change(s)", out)


def sync(repo_path: str, commit_message: str = "Inventory sync") -> SyncResult:
    """
    Full sync: stage all changes → commit (if any) → pull → push
    Returns a SyncResult describing what happened.
    """
    p = str(Path(repo_path))

    # 1. Stage everything
    ok, out, err = _run(["git", "add", "-A"], p)
    if not ok:
        return SyncResult(False, "Failed to stage changes", err)

    # 2. Commit only if there are staged changes
    ok, diff_out, _ = _run(["git", "diff", "--cached", "--name-only"], p)
    committed = False
    if diff_out.strip():
        ok, out, err = _run(["git", "commit", "-m", commit_message], p)
        if not ok:
            return SyncResult(False, "Commit failed", err)
        committed = True

    # 3. Pull (rebase to keep history clean)
    ok, out, err = _run(["git", "pull", "--rebase", "--no-edit"], p)
    if not ok:
        # Try to abort rebase if it got stuck
        _run(["git", "rebase", "--abort"], p)
        return SyncResult(
            False, "Pull failed",
            err + "\n\nThis usually means there are conflicting changes on the "
                  "other machine.\nResolve manually in the repo folder, then sync again."
        )

    # 4. Push
    ok, out, err = _run(["git", "push"], p)
    if not ok:
        # push --set-upstream if it's a new branch
        if "no upstream" in err.lower() or "set-upstream" in err.lower():
            ok2, out2, err2 = _run(
                ["git", "push", "--set-upstream", "origin", "HEAD"], p
            )
            if not ok2:
                return SyncResult(False, "Push failed", err2)
        else:
            return SyncResult(False, "Push failed", err)

    if committed:
        return SyncResult(True, "Synced successfully ✓",
                          f"Committed and pushed your changes.")
    else:
        return SyncResult(True, "Synced successfully ✓",
                          "Pulled latest changes. Nothing new to push.")


def pull_only(repo_path: str) -> SyncResult:
    """Just pull — used on startup auto-sync."""
    ok, out, err = _run(["git", "pull", "--rebase", "--no-edit"], repo_path)
    if not ok:
        _run(["git", "rebase", "--abort"], repo_path)
        return SyncResult(False, "Pull failed", err)
    if "Already up to date" in out or "up to date" in out.lower():
        return SyncResult(True, "Already up to date")
    return SyncResult(True, "Pulled latest changes ✓", out)


def get_last_commit(repo_path: str) -> str:
    """Return a short description of the last commit."""
    ok, out, _ = _run(
        ["git", "log", "-1", "--format=%h  %s  (%cr)"], repo_path
    )
    return out if ok else "—"


def get_remote_url(repo_path: str) -> str:
    ok, out, _ = _run(["git", "remote", "get-url", "origin"], repo_path)
    return out if ok else ""
