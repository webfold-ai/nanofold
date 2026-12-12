"""Unit tests for the frozen-integrity seal and the house-basis token metric."""

import pathlib
import tempfile
import unittest
from unittest import mock

from nanofold import common


class FrozenIntegrity(unittest.TestCase):
    def _make_frozen(self, root: pathlib.Path) -> pathlib.Path:
        frozen = root / "frozen"
        frozen.mkdir()
        (frozen / "surface_check.lean").write_text("#check @foo\n", encoding="utf-8")
        (frozen / "axioms.json").write_text('{"foo": []}\n', encoding="utf-8")
        manifest = {"files": {"surface_check.lean": "x", "axioms.json": "x"}, "decls": []}
        # Fill the file digests the way freeze does.
        manifest["files"] = {
            rel: common.sha256_file(frozen / rel)
            for rel in ("surface_check.lean", "axioms.json")
        }
        manifest["digest_of_record"] = common.manifest_digest(frozen, manifest)
        common.write_json(frozen / "manifest.json", manifest)
        return frozen

    def test_untouched_frozen_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            frozen = self._make_frozen(pathlib.Path(tmp))
            manifest = common.verify_frozen_integrity(frozen)
            self.assertIn("decls", manifest)

    def test_tampered_frozen_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            frozen = self._make_frozen(pathlib.Path(tmp))
            (frozen / "axioms.json").write_text('{"foo": ["cheat"]}\n', encoding="utf-8")
            with self.assertRaises(common.JudgeError):
                common.verify_frozen_integrity(frozen)

    def test_missing_digest_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            frozen = pathlib.Path(tmp) / "frozen"
            frozen.mkdir()
            common.write_json(frozen / "manifest.json", {"files": {}})
            with self.assertRaises(common.JudgeError):
                common.verify_frozen_integrity(frozen)


class TokenMetric(unittest.TestCase):
    def test_collects_source_and_skips_tests_and_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "lib.rs").write_text("pub fn one() -> u64 { 1 }", encoding="utf-8")
            tests = root / "tests"
            tests.mkdir()
            (tests / "it.rs").write_text("pub fn counted_as_test() -> u64 { 2 }", encoding="utf-8")
            docs = root / "docs"
            docs.mkdir()
            (docs / "guide.md").write_text("not counted (wrong extension)", encoding="utf-8")
            text = common.collect_source_text(root)
            self.assertIn("pub fn one", text)
            self.assertNotIn("counted_as_test", text)

    def test_missing_house_counter_is_a_judge_fault(self):
        # The metric is the house basis: no third-party fallback exists, so a
        # missing binary is a loud judge fault, never a silent substitution.
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(common, "TOKENIZER_BIN", "definitely-not-a-binary-xyz"):
                with self.assertRaises(common.JudgeError):
                    common.count_tokens("training text", "target text", pathlib.Path(tmp))

    def test_counter_failure_is_a_judge_fault(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = pathlib.Path(tmp) / "fake-tokencount"
            fake_bin.write_text("#!/bin/sh\necho bad >&2\nexit 3\n", encoding="utf-8")
            fake_bin.chmod(0o755)
            with mock.patch.object(common, "TOKENIZER_BIN", str(fake_bin)):
                with self.assertRaises(common.JudgeError):
                    common.count_tokens("training text", "target text", pathlib.Path(tmp) / "work")


class ToolchainPin(unittest.TestCase):
    """The P4 pin helpers: probe failure is a fault, drift is a list of keys."""

    def test_lean_info_hashes_the_pin_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "lean-toolchain").write_text("leanprover/lean4:v4.15.0\n", encoding="utf-8")
            with mock.patch.object(common, "probe_cmd", return_value="Lean (version 4.15.0)"):
                info = common.lean_toolchain_info(root)
            self.assertEqual(info["lean_version"], "Lean (version 4.15.0)")
            self.assertEqual(info["lean_toolchain_sha256"],
                             common.sha256_file(root / "lean-toolchain"))

    def test_lean_info_without_pin_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(common, "probe_cmd", return_value="Lean (version 4.15.0)"):
                info = common.lean_toolchain_info(pathlib.Path(tmp))
            self.assertIsNone(info["lean_toolchain_sha256"])

    def test_rust_info_parses_rustc_verbose(self):
        verbose = (
            "rustc 1.96.0 (ac68faa20 2026-05-25)\n"
            "binary: rustc\n"
            "commit-hash: ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96\n"
            "commit-date: 2026-05-25\n"
            "host: x86_64-unknown-linux-gnu\n"
            "release: 1.96.0\n"
        )

        def fake_probe(cmd, cwd=None):
            if cmd[:2] == ["rustc", "-vV"]:
                return verbose
            return " ".join(cmd) + " 1.2.3"

        with mock.patch.object(common, "probe_cmd", side_effect=fake_probe):
            info = common.rust_toolchain_info(pathlib.Path("."))
        self.assertEqual(info["rustc_release"], "1.96.0")
        self.assertEqual(info["rustc_commit_hash"], "ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96")
        self.assertEqual(info["rustc_host"], "x86_64-unknown-linux-gnu")
        self.assertEqual(info["cargo_version"], "cargo --version 1.2.3")
        self.assertEqual(info["charon_version"], "charon version 1.2.3")
        self.assertEqual(info["aeneas_version"], "aeneas -version 1.2.3")

    def test_probe_failure_is_a_judge_fault(self):
        failing = mock.Mock(returncode=3, stderr="boom")
        with mock.patch.object(common, "run_cmd", return_value=failing):
            with self.assertRaises(common.JudgeError):
                common.probe_cmd(["lean", "--version"])

    def test_probe_crash_is_a_judge_fault(self):
        with mock.patch.object(common, "run_cmd", side_effect=OSError("no such file")):
            with self.assertRaises(common.JudgeError):
                common.probe_cmd(["charon", "version"])

    def test_toolchain_drift_lists_changed_keys(self):
        frozen = {"lean_version": "4.15.0", "lean_toolchain_sha256": "abc"}
        live = {"lean_version": "4.30.0", "lean_toolchain_sha256": "abc"}
        self.assertEqual(common.toolchain_drift(frozen, live), ["lean_version"])
        self.assertEqual(common.toolchain_drift(frozen, dict(frozen)), [])
        # A key the live probe lost entirely counts as drift.
        self.assertEqual(common.toolchain_drift(frozen, {}), sorted(frozen))


if __name__ == "__main__":
    unittest.main()
