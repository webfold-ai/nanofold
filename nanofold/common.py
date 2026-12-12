"""Shared helpers for the nanofold judges: house-basis token metric, hashing,
run dirs, reports, toolchain pins.

Conventions follow NVlabs/nanolize (Apache-2.0): work lands in a nanolize-runs/
directory outside the checkouts, and the judge decides from its own
measurements, never from the author's report.

Two things come from the house basis instead of third parties:

- The token metric counts with the house token counter (nanofold/tools/tokencount,
  a thin bin over webfold-ai/tokenizer, which stands on apeiron v0.1.0 and
  wirefold v0.1.1 by tag). The vocabulary is learned from the original's source;
  both freeze and check re-derive it from the same frozen training file, so the
  rewrite is measured in the original's units. There is no third-party tokenizer
  in the metric.
- The Lean oracle is the kernel itself (see lean_tool); no text-pattern gate
  stands between the author and the elaborator.

The toolchain pins (lean_tool/rust_tool) record what each track freezes under -
the lean-toolchain file digest and `lean --version` on the Lean track, the
rustc/cargo/charon/aeneas versions on the Rust track - and check fails closed
when the live toolchain no longer matches the frozen pin.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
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

# The frozen training corpus for the token metric.
TRAINING_NAME = "training.txt"

# The house token counter binary (override the name with WEBFOLD_TOKENCOUNT).
TOKENIZER_BIN = os.environ.get("WEBFOLD_TOKENCOUNT", "webfold-tokencount")

PROC_TIMEOUT_BUILD = 3600
PROC_TIMEOUT_EXTRACT = 3600
PROC_TIMEOUT_TOKENS = 600
PROC_TIMEOUT_PROBE = 60


class JudgeError(RuntimeError):
    """A judge-side fault (bad inputs, tampered frozen dir, missing house tool). Exit code 2."""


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


def collect_source_text(root: pathlib.Path) -> str:
    """The training/counting corpus: every counted source file, in sorted path order."""
    parts: list[str] = []
    for path in iter_source_files(root):
        parts.append(path.read_text(encoding="utf-8", errors="ignore"))
    return "\n".join(parts)


def count_tokens(training_text: str, target_text: str, work_dir: pathlib.Path) -> int:
    """One token count under the vocabulary learned from training_text.

    Shells out to the house token counter (TOKENIZER_BIN). A missing binary or
    a failed run is a judge fault: the metric is the house basis, and there is
    no third-party fallback to quietly substitute.
    """
    if shutil.which(TOKENIZER_BIN) is None:
        raise JudgeError(
            f"the house token counter ({TOKENIZER_BIN}) is not on PATH - build it from "
            "nanofold/tools/tokencount on the verification host (cargo build --release) "
            "and put the binary on PATH; the metric has no third-party fallback"
        )
    work_dir.mkdir(parents=True, exist_ok=True)
    train_file = work_dir / "training-corpus.txt"
    target_file = work_dir / "count-target.txt"
    train_file.write_text(training_text, encoding="utf-8")
    target_file.write_text(target_text, encoding="utf-8")
    proc = run_cmd([TOKENIZER_BIN, str(train_file), str(target_file)],
                   cwd=str(work_dir), timeout=PROC_TIMEOUT_TOKENS)
    if proc.returncode != 0:
        raise JudgeError(f"{TOKENIZER_BIN} failed rc={proc.returncode}: {proc.stderr[-2000:]}")
    try:
        return int(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise JudgeError(f"{TOKENIZER_BIN} printed no count: {proc.stdout[-500:]!r}") from exc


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
    # The recorded digest is not part of the body it authenticates: freeze
    # computes it before it exists, so verify must hash the same body.
    body = {key: value for key, value in manifest.items() if key != "digest_of_record"}
    digest.update(json.dumps(body, indent=2, sort_keys=True).encode("utf-8"))
    for rel in sorted(manifest.get("files", {}).keys()):
        digest.update(sha256_file(frozen_dir / rel).encode("utf-8"))
    return digest.hexdigest()


def verify_frozen_integrity(frozen_dir: pathlib.Path) -> dict:
    """Recompute the recorded digest; raise JudgeError on any mismatch."""
    manifest_path = frozen_dir / "manifest.json"
    if not manifest_path.is_file():
        raise JudgeError(f"no manifest at {manifest_path}: not a nanofold frozen directory")
    manifest = read_json(manifest_path)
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


def probe_cmd(cmd: list[str], cwd: str | None = None) -> str:
    """One toolchain version probe: stripped stdout. A failed probe is a judge fault."""
    try:
        proc = run_cmd(cmd, cwd=cwd, timeout=PROC_TIMEOUT_PROBE)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise JudgeError(f"toolchain probe failed ({' '.join(cmd)}): {exc}") from exc
    if proc.returncode != 0:
        raise JudgeError(
            f"toolchain probe failed ({' '.join(cmd)}) rc={proc.returncode}: {proc.stderr[-500:]}"
        )
    return proc.stdout.strip()


def lean_toolchain_info(project: pathlib.Path) -> dict:
    """What the Lean track pins: the lean-toolchain file digest + `lean --version`.

    The probe runs in the project directory, so elan resolves the same pinned
    toolchain the build itself uses.
    """
    info = {"lean_version": probe_cmd(["lean", "--version"], cwd=str(project))}
    pin = project / "lean-toolchain"
    info["lean_toolchain_sha256"] = sha256_file(pin) if pin.is_file() else None
    return info


def rust_toolchain_info(crate: pathlib.Path) -> dict:
    """What the Rust track pins: rustc release/commit/host, cargo, charon, aeneas.

    The probes run in the crate directory, so rustup resolves the same
    toolchain a build there would use.
    """
    pairs: dict[str, str] = {}
    for line in probe_cmd(["rustc", "-vV"], cwd=str(crate)).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            pairs[key.strip()] = value.strip()
    return {
        "rustc_release": pairs.get("release"),
        "rustc_commit_hash": pairs.get("commit-hash"),
        "rustc_host": pairs.get("host"),
        "cargo_version": probe_cmd(["cargo", "--version"], cwd=str(crate)),
        "charon_version": probe_cmd(["charon", "version"], cwd=str(crate)),
        "aeneas_version": probe_cmd(["aeneas", "-version"], cwd=str(crate)),
    }


def toolchain_drift(frozen: dict, live: dict) -> list[str]:
    """The pin keys whose recorded value no longer matches the live probe (sorted)."""
    return sorted(key for key in frozen if frozen[key] != live.get(key))


def write_report(path: pathlib.Path, payload: dict) -> int:
    """Write the JSON report and return the judge exit code it carries."""
    verdict = payload.get("verdict", "RED")
    write_json(path, payload)
    return GREEN if verdict == "GREEN" else RED
