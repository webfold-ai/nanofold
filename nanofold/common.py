"""Shared helpers for the nanofold judges: token metric, hashing, run dirs, reports.

Conventions follow NVlabs/nanolize (Apache-2.0): work lands in a nanolize-runs/
directory outside the checkouts, the token metric counts source files with tests
and non-code excluded (tiktoken cl100k_base, the same encoding nanolize pins), and
the judge decides from its own measurements, never from the author's report.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess

GREEN = 0
RED = 1

# Source extensions counted by the token metric.
SOURCE_EXTENSIONS = {
    ".lean", ".rs", ".py", ".ts", ".tsx", ".js", ".jsx", ".go",
    ".c", ".h", ".hpp", ".cpp", ".ml", ".mli", ".ex", ".exs",
}

# Directory names excluded from the token metric (tests, fixtures, docs,
# examples - nanolize's convention of measuring source, not scaffolding).
EXCLUDED_DIRS = {"tests", "test", "spec", "specs", "fixtures", "docs", "examples", "benches"}

# A checker file emitted by freeze and executed against the rewrite.
SURFACE_CHECK_NAME = "surface_check.lean"

TOKEN_TIMEOUT_SECONDS = 60
PROC_TIMEOUT_BUILD = 3600
PROC_TIMEOUT_EXTRACT = 3600


class JudgeError(RuntimeError):
    """A judge-side fault (bad inputs, tampered frozen dir). Exit code 2."""


def run_dir(repo_name: str, base: str = "nanolize-runs") -> pathlib.Path:
    """The run directory for one repository, outside the checkout."""
    return pathlib.Path(base) / repo_name


def run_cmd(cmd: list[str], cwd: str | None = None, timeout: int = PROC_TIMEOUT_BUILD) -> subprocess.CompletedProcess:
    """One subprocess call with a hard timeout. No retries: the judge measures once."""
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def iter_source_files(root: pathlib.Path) -> list[pathlib.Path]:
    """Source files under root, skipping excluded dirs and common build caches."""
    skip_names = EXCLUDED_DIRS | {".git", ".lake", "target", "node_modules", ".venv", "__pycache__"}
    found: list[pathlib.Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix not in SOURCE_EXTENSIONS:
            continue
        if any(part in skip_names for part in path.relative_to(root).parts[:-1]):
            continue
        found.append(path)
    return found


_ENCODER = None


def _encoder():
    global _ENCODER
    if _ENCODER is None:
        import tiktoken

        _ENCODER = tiktoken.get_encoding("cl100k_base")
    return _ENCODER


def token_counts(root: pathlib.Path) -> dict:
    """Token totals per the nanolize convention: cl100k over source files."""
    enc = _encoder()
    total = 0
    per_file: list[dict] = []
    for path in iter_source_files(root):
        text = path.read_text(encoding="utf-8", errors="ignore")
        count = len(enc.encode(text, disallowed_special=()))
        total += count
        per_file.append({"path": str(path.relative_to(root)), "tokens": count})
    per_file.sort(key=lambda row: row["tokens"], reverse=True)
    return {"total": total, "files": len(per_file), "top": per_file[:10]}


def write_json(path: pathlib.Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def read_json(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def manifest_digest(frozen_dir: pathlib.Path, manifest: dict) -> str:
    """Hash over every frozen file listed in the manifest plus the manifest body.

    freeze records digest_of_record; check recomputes it and fails closed when
    the frozen directory was edited after the freeze.
    """
    digest = hashlib.sha256()
    # digest_of_record is the output of this function: hash the manifest body
    # without it, or freeze and check can never agree.
    body_manifest = {k: v for k, v in manifest.items() if k != "digest_of_record"}
    body = json.dumps(body_manifest, indent=2, sort_keys=True)
    digest.update(body.encode("utf-8"))
    for rel in sorted(manifest.get("files", {}).keys()):
        digest.update(sha256_file(frozen_dir / rel).encode("utf-8"))
    return digest.hexdigest()


def verify_frozen_integrity(frozen_dir: pathlib.Path) -> dict:
    """Recompute the recorded digest; raise JudgeError on any mismatch."""
    manifest = read_json(frozen_dir / "manifest.json")
    recorded = manifest.get("digest_of_record")
    if not recorded:
        raise JudgeError("frozen/manifest.json carries no digest_of_record: not a nanofold freeze")
    current = manifest_digest(frozen_dir, manifest)
    if current != recorded:
        raise JudgeError(
            "frozen directory digest mismatch: frozen/ was edited after the freeze "
            "(the author must never edit frozen/); re-run freeze against the original"
        )
    return manifest


def write_report(path: pathlib.Path, payload: dict) -> int:
    """Write the JSON report and return the judge exit code it carries."""
    verdict = payload.get("verdict", "RED")
    write_json(path, payload)
    return GREEN if verdict == "GREEN" else RED
