from __future__ import annotations

import hashlib
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GitScope:
    repository_root: Path
    base_commit: str
    head_commit: str
    changed_paths: tuple[str, ...]
    diff_fingerprint: str


class GitScopeError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def fingerprint_paths(paths: set[str] | list[str] | tuple[str, ...]) -> str:
    payload = "\n".join(sorted(paths)).encode("utf-8")
    return f"sha256:{hashlib.sha256(payload).hexdigest()}"


def _run_git(
    directory: Path,
    *args: str,
    code: str,
    allow_failure: bool = False,
) -> subprocess.CompletedProcess[bytes]:
    process = subprocess.run(
        ["git", "-C", str(directory), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if process.returncode != 0 and not allow_failure:
        detail = process.stderr.decode("utf-8", errors="replace").strip()
        raise GitScopeError(code, detail or f"git {' '.join(args)} failed")
    return process


def _nul_paths(process: subprocess.CompletedProcess[bytes]) -> set[str]:
    return {
        value.decode("utf-8", errors="surrogateescape")
        for value in process.stdout.split(b"\0")
        if value
    }


def derive_git_scope(test_dir: Path, base_commit: str) -> GitScope:
    root_process = _run_git(
        test_dir,
        "rev-parse",
        "--show-toplevel",
        code="GIT-WORKTREE",
    )
    repository_root = Path(
        root_process.stdout.decode("utf-8", errors="replace").strip()
    ).resolve()

    base_process = _run_git(
        repository_root,
        "rev-parse",
        "--verify",
        "--quiet",
        "--end-of-options",
        f"{base_commit}^{{commit}}",
        code="GIT-BASE-COMMIT",
        allow_failure=True,
    )
    if base_process.returncode != 0:
        raise GitScopeError(
            "GIT-BASE-COMMIT", f"基础提交无法解析: {base_commit}"
        )
    resolved_base = base_process.stdout.decode("utf-8", errors="replace").strip()

    head_process = _run_git(
        repository_root,
        "rev-parse",
        "HEAD",
        code="GIT-HEAD-COMMIT",
    )
    head_commit = head_process.stdout.decode("utf-8", errors="replace").strip()

    changed_paths: set[str] = set()
    commands = (
        ("diff", "--name-only", "-z", "--no-renames", f"{resolved_base}..HEAD", "--"),
        ("diff", "--cached", "--name-only", "-z", "--no-renames", "--"),
        ("diff", "--name-only", "-z", "--no-renames", "--"),
        ("ls-files", "--others", "--exclude-standard", "-z", "--"),
    )
    for command in commands:
        changed_paths.update(
            _nul_paths(
                _run_git(
                    repository_root,
                    *command,
                    code="GIT-SCOPE-DERIVATION",
                )
            )
        )

    ordered_paths = tuple(sorted(changed_paths))
    return GitScope(
        repository_root=repository_root,
        base_commit=resolved_base,
        head_commit=head_commit,
        changed_paths=ordered_paths,
        diff_fingerprint=fingerprint_paths(ordered_paths),
    )
