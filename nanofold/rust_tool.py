"""rust-nanolizer: the frozen-check judge for Rust crates through Charon and Aeneas.

freeze  - runs the extraction pipeline on the ORIGINAL crate
          (`charon cargo --preset=aeneas`, then `aeneas -backend lean`),
          saves the LLBC and the generated Lean encoding as frozen artifacts,
          inventories and hashes the test files, counts unsafe/extern blocks,
          and counts tokens.
check   - re-runs the pipeline on the REWRITE (it must extract cleanly), diffs
          the public-function set from the generated Lean, requires the carried
          test files byte-identical and green, rejects new unsafe/extern, and
          reports the token delta.

Charon reads a crate's own Charon.toml (exclusions and narrowed scope), so
unsupported code is handled the way the lean-squad workflow handles it: carried
over unchanged (`carry=` / `untested=keep` in nanolize terms).
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

from nanofold import common, scanners


def _extract(crate: pathlib.Path, work: pathlib.Path) -> dict:
    """One extraction pass. Returns {llbc, lean_files} paths under work/."""
    llbc_candidates = sorted(crate.glob("*.llbc"))
    llbc_before = {p.name: p.stat().st_mtime for p in llbc_candidates}

    charon = common.run_cmd(["charon", "cargo", "--preset=aeneas"], cwd=str(crate),
                            timeout=common.PROC_TIMEOUT_EXTRACT)
    if charon.returncode != 0:
        raise RuntimeError(f"charon failed rc={charon.returncode}: {charon.stderr[-4000:]}")

    llbc_candidates = sorted(crate.glob("*.llbc"))
    if not llbc_candidates:
        raise RuntimeError("charon produced no .llbc file in the crate root")
    llbc = max(llbc_candidates, key=lambda p: (p.name not in llbc_before, p.stat().st_mtime, p.name))

    aeneas = common.run_cmd(["aeneas", "-backend", "lean", str(llbc)], cwd=str(crate),
                            timeout=common.PROC_TIMEOUT_EXTRACT)
    if aeneas.returncode != 0:
        raise RuntimeError(f"aeneas failed rc={aeneas.returncode}: {aeneas.stderr[-4000:]}")

    lean_files = sorted(crate.glob("*.lean"))
    if not lean_files:
        raise RuntimeError("aeneas generated no Lean files in the crate root")

    return {"llbc": llbc, "lean_files": lean_files}


def _test_inventory(crate: pathlib.Path) -> list[dict]:
    """The test files the rewrite must carry byte-identically."""
    inventory: list[dict] = []
    for path in sorted(crate.rglob("*.rs")):
        rel = pathlib.PurePath(str(path.relative_to(crate)))
        if "target" in rel.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "#[test]" in text or "#[cfg(test)]" in text:
            inventory.append({"path": str(path.relative_to(crate)),
                              "sha256": common.sha256_file(path)})
    return inventory


def freeze(crate: pathlib.Path, out: pathlib.Path) -> int:
    crate = crate.resolve()
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    try:
        extracted = _extract(crate, out)
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"freeze: RED: extraction failed: {exc}")
        return common.RED

    frozen_files: dict[str, str] = {}
    for src in [extracted["llbc"], *extracted["lean_files"]]:
        rel = src.name
        (out / rel).write_bytes(src.read_bytes())
        frozen_files[rel] = common.sha256_file(out / rel)

    counts = scanners.rust_scan_counts(crate)
    tests = _test_inventory(crate)

    # House-basis token metric: the vocabulary is learned from the original's
    # source and frozen with the manifest (no third-party tokenizer).
    training_text = common.collect_source_text(crate)
    (out / common.TRAINING_NAME).write_text(training_text, encoding="utf-8")
    original_tokens = common.count_tokens(training_text, training_text, out)

    frozen_files[common.TRAINING_NAME] = common.sha256_file(out / common.TRAINING_NAME)

    manifest = {
        "tool": "rust-nanolizer",
        "version": "0.1.0",
        "crate": crate.name,
        "pub_fns": counts["pub_fns"],
        "scans": {"unsafe": counts["unsafe"], "extern": counts["extern"]},
        "tests": tests,
        "metric": {
            "tool": "webfold-tokencount",
            "basis": "webfold-ai/tokenizer over apeiron v0.1.0 + wirefold v0.1.1 (tags)",
            "original_tokens": original_tokens,
        },
        "tokens": {"total": original_tokens, "files": len(common.iter_source_files(crate))},
        "files": frozen_files,
    }
    manifest["digest_of_record"] = common.manifest_digest(out, manifest)
    common.write_json(out / "manifest.json", manifest)

    print(f"freeze: GREEN: {len(counts['pub_fns'])} public fns, {len(tests)} test files, "
          f"LLBC {extracted['llbc'].stat().st_size} bytes, "
          f"{len(extracted['lean_files'])} Lean files generated, tokens {original_tokens} (house metric)")
    return common.GREEN


def check(rewrite: pathlib.Path, frozen_dir: pathlib.Path, report_path: pathlib.Path | None) -> int:
    rewrite = rewrite.resolve()
    frozen_dir = frozen_dir.resolve()
    findings: list[dict] = []

    try:
        manifest = common.verify_frozen_integrity(frozen_dir)
    except common.JudgeError as exc:
        print(f"check: judge fault: {exc}")
        return 2

    # 1. The carried test files must be byte-identical (the author may not
    #    weaken the oracle).
    current_tests = {t["path"]: t["sha256"] for t in _test_inventory(rewrite)}
    for t in manifest["tests"]:
        if current_tests.get(t["path"]) != t["sha256"]:
            findings.append({
                "rule": "test_file_tampered",
                "detail": f"{t['path']} missing or changed since the freeze",
            })

    # 2. The pipeline must extract the rewrite cleanly.
    lean_defs: set[str] = set()
    try:
        with tempfile_dir() as scratch:
            extracted = _extract(rewrite, scratch)
            for lean_file in extracted["lean_files"]:
                lean_defs.update(scanners.AENEAAS_DEF_RE.findall(
                    lean_file.read_text(encoding="utf-8", errors="ignore")))
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        findings.append({"rule": "extraction", "detail": f"pipeline failed: {exc}"})

    # 3. Every frozen public fn must still appear in the generated Lean.
    if lean_defs:
        missing = sorted(set(manifest["pub_fns"]) - lean_defs)
        if missing:
            findings.append({
                "rule": "public_surface",
                "detail": f"public fns absent from the rewrite's generated Lean: {missing[:20]}",
            })

    # 4. The rewrite's test suite must pass.
    cargo_test = common.run_cmd(["cargo", "test"], cwd=str(rewrite))
    if cargo_test.returncode != 0:
        findings.append({"rule": "cargo_test", "detail": f"cargo test rc={cargo_test.returncode}"})

    # 5. No new unsafe / extern (baseline counters: the Rust oracle does not
    #    surface additions to carried unsafe code; LLBC safety info is the
    #    kernel-level refinement for a later version).
    counts = scanners.rust_scan_counts(rewrite)
    for key in ("unsafe", "extern"):
        if counts[key] > manifest["scans"].get(key, 0):
            findings.append({
                "rule": f"scan_{key}",
                "detail": f"baseline {manifest['scans'].get(key, 0)} -> now {counts[key]}",
            })

    # Token metric under the frozen vocabulary (house basis; no fallback).
    training_text = (frozen_dir / common.TRAINING_NAME).read_text(encoding="utf-8")
    rewrite_text = common.collect_source_text(rewrite)
    try:
        with tempfile_dir() as tok_scratch:
            rewrite_tokens = common.count_tokens(training_text, rewrite_text, tok_scratch)
    except common.JudgeError as exc:
        findings.append({"rule": "metric", "detail": str(exc)})
        rewrite_tokens = -1

    original_tokens = manifest["tokens"]["total"]
    verdict = "GREEN" if not findings else "RED"
    report = {
        "tool": "rust-nanolizer",
        "verdict": verdict,
        "findings": findings,
        "tokens": {
            "original": original_tokens,
            "rewrite": rewrite_tokens,
            "delta": rewrite_tokens - original_tokens if rewrite_tokens >= 0 else None,
            "metric": "webfold-tokencount (vocabulary learned from the original)",
        },
        "pub_fns_original": len(manifest["pub_fns"]),
        "pub_fns_rewrite_generated": len(lean_defs),
    }
    if report_path:
        common.write_json(pathlib.Path(report_path), report)
    if rewrite_tokens >= 0:
        print(f"check: {verdict}: {len(findings)} findings, "
              f"tokens {original_tokens} -> {rewrite_tokens} "
              f"({report['tokens']['delta']:+d}, house metric)")
    else:
        print(f"check: {verdict}: {len(findings)} findings, token metric unavailable")
    return common.GREEN if verdict == "GREEN" else common.RED


class tempfile_dir:
    """Context manager over tempfile.TemporaryDirectory, imported lazily."""

    def __enter__(self):
        import tempfile

        self._ctx = tempfile.TemporaryDirectory(prefix="nanofold-rust-")
        return pathlib.Path(self._ctx.__enter__())

    def __exit__(self, *exc):
        return self._ctx.__exit__(*exc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rust-nanolizer", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_freeze = sub.add_parser("freeze", help="freeze the ORIGINAL crate's checks")
    p_freeze.add_argument("crate", type=pathlib.Path)
    p_freeze.add_argument("--out", type=pathlib.Path, required=True)

    p_check = sub.add_parser("check", help="judge a REWRITE against a frozen directory")
    p_check.add_argument("rewrite", type=pathlib.Path)
    p_check.add_argument("--frozen", type=pathlib.Path, required=True)
    p_check.add_argument("--report", type=pathlib.Path, default=None)

    args = parser.parse_args(argv)
    try:
        if args.command == "freeze":
            return freeze(args.crate, args.out)
        return check(args.rewrite, args.frozen, args.report)
    except common.JudgeError as exc:
        print(f"nanofold: judge fault: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
