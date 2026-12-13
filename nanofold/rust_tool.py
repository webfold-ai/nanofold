"""rust-nanolizer: the frozen-check judge for Rust crates through Charon and Aeneas.

freeze  - pins the Rust toolchain (rustc release/commit/host, cargo, charon and
          aeneas versions) in the manifest, inventories and hashes the test
          files, counts unsafe/extern blocks (totals and per file), counts the
          crate's SOURCE tokens with the house token counter, then runs the
          extraction pipeline (`charon cargo --preset=aeneas`, then
          `aeneas -backend lean`) on a scratch COPY of the crate and saves the
          LLBC and the generated Lean encoding as frozen artifacts.
check   - re-runs the pipeline on a scratch COPY of the REWRITE (it must
          extract cleanly, and at least one Lean definition must come out of
          it: `extraction_empty` otherwise), diffs the public-function set
          from the generated Lean (dotted, fully qualified names accepted for
          nested Rust), requires the carried test files byte-identical, runs
          `cargo test` in an isolated scratch copy with a scratch
          --target-dir (the rewrite tree is neither read for stale build
          artifacts nor written to), rejects new unsafe/extern (the per-file
          table in the report makes relocation visible), and reports the
          token delta from source-only text.

The token metric counts source text collected BEFORE any extraction (P5):
Charon and Aeneas write generated Lean into whatever tree they run in, so the
pipeline runs on a scratch copy and the metric never sees generated output.
The crate tree is byte-identical after freeze and after check.

Charon reads a crate's own Charon.toml (exclusions and narrowed scope), so
unsupported code is handled the way the lean-squad workflow handles it: carried
over unchanged (`carry=` / `untested=keep` in nanolize terms).
"""

from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys

from nanofold import common, scanners

_COPY_IGNORE = shutil.ignore_patterns("target", ".git", ".lake")


def _copy_tree(src: pathlib.Path, dst: pathlib.Path) -> pathlib.Path:
    """A scratch copy of a crate tree without build artifacts and git data.

    The pipeline and cargo run in copies like nanolize runs them: the real
    tree is never written to, and no stale in-tree target/ is ever read.
    """
    shutil.copytree(src, dst, ignore=_COPY_IGNORE)
    return dst


def _extract(crate: pathlib.Path, work: pathlib.Path) -> dict:
    """One extraction pass on a scratch COPY of the crate.

    Returns {llbc, lean_files} paths under work/artifacts/. Charon and Aeneas
    write the .llbc and the generated .lean files into the tree they run in,
    so they run in work/crate-copy, the artifacts are moved to work/artifacts
    immediately, and the copy is deleted: the real crate tree stays clean.
    """
    copy_root = work / "crate-copy"
    artifacts = work / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    try:
        _copy_tree(crate, copy_root)

        charon = common.run_cmd(["charon", "cargo", "--preset=aeneas"], cwd=str(copy_root),
                                timeout=common.PROC_TIMEOUT_EXTRACT)
        if charon.returncode != 0:
            raise RuntimeError(f"charon failed rc={charon.returncode}: {charon.stderr[-4000:]}")

        # A fresh copy carries no stale artifacts: whatever .llbc is there now
        # came from this run (one for a single-crate extraction).
        llbc_candidates = sorted(copy_root.glob("*.llbc"))
        if not llbc_candidates:
            raise RuntimeError("charon produced no .llbc file in the crate copy")
        llbc = llbc_candidates[0]

        aeneas = common.run_cmd(["aeneas", "-backend", "lean", str(llbc)], cwd=str(copy_root),
                                timeout=common.PROC_TIMEOUT_EXTRACT)
        if aeneas.returncode != 0:
            raise RuntimeError(f"aeneas failed rc={aeneas.returncode}: {aeneas.stderr[-4000:]}")

        lean_files = sorted(copy_root.glob("*.lean"))
        if not lean_files:
            raise RuntimeError("aeneas generated no Lean files in the crate copy")

        (artifacts / "llbc").mkdir(exist_ok=True)
        (artifacts / "lean").mkdir(exist_ok=True)
        moved_llbc = artifacts / "llbc" / llbc.name
        shutil.move(str(llbc), str(moved_llbc))
        moved_lean: list[pathlib.Path] = []
        for lean_file in lean_files:
            moved = artifacts / "lean" / lean_file.name
            shutil.move(str(lean_file), str(moved))
            moved_lean.append(moved)

        return {"llbc": moved_llbc, "lean_files": moved_lean}
    finally:
        shutil.rmtree(copy_root, ignore_errors=True)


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


def _run_cargo_test_isolated(rewrite: pathlib.Path) -> tuple[object, str]:
    """`cargo test` in a scratch copy with a scratch --target-dir (P10).

    Returns (completed process or None, detail). The rewrite tree is neither
    read for stale in-tree target/ artifacts nor written to: cargo never sees
    the real tree, only the copy, and builds into scratch/cargo-target.
    """
    try:
        with tempfile_dir() as scratch:
            test_copy = _copy_tree(rewrite, pathlib.Path(scratch) / "crate-copy")
            target_dir = pathlib.Path(scratch) / "cargo-target"
            target_dir.mkdir()
            proc = common.run_cmd(["cargo", "test", "--target-dir", str(target_dir)],
                                  cwd=str(test_copy))
            return proc, ""
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"cargo test failed to run: {exc}"


def freeze(crate: pathlib.Path, out: pathlib.Path) -> int:
    crate = crate.resolve()
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    # The toolchain pin comes first: a failed probe is a judge fault (exit 2).
    toolchain = common.rust_toolchain_info(crate)

    counts = scanners.rust_scan_counts(crate)
    tests = _test_inventory(crate)

    # House-basis token metric over the SOURCE, counted before any extraction
    # (no third-party tokenizer). The vocabulary is learned from the original's
    # source and frozen with the manifest. The counter's work files go to a
    # scratch dir; the frozen dir carries only the files the manifest hashes.
    training_text = common.collect_source_text(crate)
    with tempfile_dir() as tok_scratch:
        original_tokens = common.count_tokens(training_text, training_text, tok_scratch)

    frozen_files: dict[str, str] = {}
    llbc_bytes = 0
    lean_count = 0
    try:
        with tempfile_dir() as scratch:
            extracted = _extract(crate, pathlib.Path(scratch))
            (out / "llbc").mkdir(parents=True, exist_ok=True)
            (out / "lean").mkdir(parents=True, exist_ok=True)
            llbc = extracted["llbc"]
            llbc_bytes = llbc.stat().st_size
            lean_count = len(extracted["lean_files"])
            rel = f"llbc/{llbc.name}"
            (out / rel).write_bytes(llbc.read_bytes())
            frozen_files[rel] = common.sha256_file(out / rel)
            for lean_file in extracted["lean_files"]:
                rel = f"lean/{lean_file.name}"
                (out / rel).write_bytes(lean_file.read_bytes())
                frozen_files[rel] = common.sha256_file(out / rel)
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"freeze: RED: extraction failed: {exc}")
        return common.RED

    (out / common.TRAINING_NAME).write_text(training_text, encoding="utf-8")
    frozen_files[common.TRAINING_NAME] = common.sha256_file(out / common.TRAINING_NAME)

    manifest = {
        "tool": "rust-nanolizer",
        "version": "0.2.0",
        "crate": crate.name,
        "pub_fns": counts["pub_fns"],
        "scans": {
            "unsafe": counts["unsafe"],
            "extern": counts["extern"],
            "per_file": counts["per_file"],
        },
        "tests": tests,
        "toolchain": toolchain,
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
          f"LLBC {llbc_bytes} bytes, "
          f"{lean_count} Lean files generated, "
          f"tokens {original_tokens} (house metric, source-only)")
    return common.GREEN


def check(rewrite: pathlib.Path, frozen_dir: pathlib.Path, report_path: pathlib.Path | None,
          allow_toolchain_drift: bool = False) -> int:
    rewrite = rewrite.resolve()
    frozen_dir = frozen_dir.resolve()
    findings: list[dict] = []

    try:
        manifest = common.verify_frozen_integrity(frozen_dir)
    except common.JudgeError as exc:
        print(f"check: judge fault: {exc}")
        return 2

    # The toolchain pin (P4): a drifted toolchain is a judge fault, not a
    # finding, unless --allow-toolchain-drift was passed explicitly.
    frozen_toolchain = manifest.get("toolchain")
    if frozen_toolchain is None:
        findings.append({
            "rule": "toolchain_unpinned",
            "severity": "info",
            "detail": "the frozen manifest records no toolchain pin (frozen before P4)",
        })
    else:
        live_toolchain = common.rust_toolchain_info(rewrite)
        drift = common.toolchain_drift(frozen_toolchain, live_toolchain)
        if drift:
            detail = "; ".join(
                f"{key}: frozen {frozen_toolchain[key]!r} vs live {live_toolchain.get(key)!r}"
                for key in drift
            )
            if not allow_toolchain_drift:
                print(f"check: judge fault: the live toolchain drifted from the frozen pin: {detail}")
                return 2
            findings.append({
                "rule": "toolchain_drift",
                "severity": "info",
                "detail": f"toolchain drifted from the frozen pin (proceeding): {detail}",
            })

    # The rewrite's source text, collected BEFORE any extraction: the token
    # metric is source-only (P5). The pipeline runs on a scratch copy, so this
    # is the rewrite's whole counted text either way - the order is the rule.
    rewrite_text = common.collect_source_text(rewrite)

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
    extracted_cleanly = False
    try:
        with tempfile_dir() as scratch:
            extracted = _extract(rewrite, pathlib.Path(scratch))
            extracted_cleanly = True
            for lean_file in extracted["lean_files"]:
                lean_defs.update(scanners.AENEAAS_DEF_RE.findall(
                    lean_file.read_text(encoding="utf-8", errors="ignore")))
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        findings.append({"rule": "extraction", "detail": f"pipeline failed: {exc}"})

    # 3. Extraction that succeeds but produces nothing proves nothing (P8).
    if extracted_cleanly and not lean_defs:
        findings.append({
            "rule": "extraction_empty",
            "detail": "extraction succeeded but produced no Lean definitions",
        })

    # 4. Every frozen public fn must still appear in the generated Lean.
    #    Aeneas qualifies nested names (`scalar.u128.checked_add`), so the
    #    match accepts a dotted full name ending in the public fn's name.
    if lean_defs:
        missing = scanners.missing_pub_fns(manifest["pub_fns"], lean_defs)
        if missing:
            findings.append({
                "rule": "public_surface",
                "detail": f"public fns absent from the rewrite's generated Lean: {missing[:20]}",
            })

    # 5. The rewrite's test suite must pass - isolated (P10): cargo runs in a
    #    scratch copy of the rewrite with a scratch --target-dir, so a stale
    #    in-tree target/ can neither serve old artifacts nor gain new ones.
    cargo_test, cargo_error = _run_cargo_test_isolated(rewrite)
    if cargo_test is None:
        findings.append({"rule": "cargo_test", "detail": cargo_error})
    elif cargo_test.returncode != 0:
        findings.append({
            "rule": "cargo_test",
            "detail": f"cargo test rc={cargo_test.returncode}: {cargo_test.stderr[-2000:]}",
        })

    # 6. No new unsafe / extern (baseline counters: the Rust oracle does not
    #    surface additions to carried unsafe code; LLBC safety info is the
    #    kernel-level refinement for a later version). The per-file table in
    #    the report keeps relocation visible (P7).
    counts = scanners.rust_scan_counts(rewrite)
    for key in ("unsafe", "extern"):
        if counts[key] > manifest["scans"].get(key, 0):
            findings.append({
                "rule": f"scan_{key}",
                "detail": f"baseline {manifest['scans'].get(key, 0)} -> now {counts[key]}",
            })

    # Token metric under the frozen vocabulary (house basis; no fallback).
    training_text = (frozen_dir / common.TRAINING_NAME).read_text(encoding="utf-8")
    try:
        with tempfile_dir() as tok_scratch:
            rewrite_tokens = common.count_tokens(training_text, rewrite_text, tok_scratch)
    except common.JudgeError as exc:
        findings.append({"rule": "metric", "detail": str(exc)})
        rewrite_tokens = -1

    original_tokens = manifest["tokens"]["total"]
    verdict = "GREEN" if not any(f.get("severity") != "info" for f in findings) else "RED"
    report = {
        "tool": "rust-nanolizer",
        "verdict": verdict,
        "findings": findings,
        "tokens": {
            "original": original_tokens,
            "rewrite": rewrite_tokens,
            "delta": rewrite_tokens - original_tokens if rewrite_tokens >= 0 else None,
            "metric": "webfold-tokencount (vocabulary learned from the original, source-only)",
        },
        "pub_fns_original": len(manifest["pub_fns"]),
        "pub_fns_rewrite_generated": len(lean_defs),
        "scans": {
            "unsafe": counts["unsafe"],
            "extern": counts["extern"],
            "per_file": counts["per_file"],
            "baseline": {
                "unsafe": manifest["scans"].get("unsafe", 0),
                "extern": manifest["scans"].get("extern", 0),
                "per_file": manifest["scans"].get("per_file", {}),
            },
        },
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
    p_check.add_argument("--allow-toolchain-drift", action="store_true",
                         help="proceed (with an info finding) when the live toolchain "
                              "differs from the frozen pin")

    args = parser.parse_args(argv)
    try:
        if args.command == "freeze":
            return freeze(args.crate, args.out)
        return check(args.rewrite, args.frozen, args.report,
                     allow_toolchain_drift=args.allow_toolchain_drift)
    except common.JudgeError as exc:
        print(f"nanofold: judge fault: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
