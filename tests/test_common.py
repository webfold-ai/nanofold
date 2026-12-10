"""Unit tests for the frozen-integrity seal and the token metric."""

import pathlib
import tempfile
import unittest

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
    def test_counts_source_and_skips_tests_and_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "lib.rs").write_text("pub fn one() -> u64 { 1 }", encoding="utf-8")
            tests = root / "tests"
            tests.mkdir()
            (tests / "it.rs").write_text("pub fn counted_as_test() -> u64 { 2 }", encoding="utf-8")
            docs = root / "docs"
            docs.mkdir()
            (docs / "guide.md").write_text("not counted (wrong extension)", encoding="utf-8")
            counts = common.token_counts(root)
            self.assertEqual(counts["files"], 1)
            self.assertEqual(counts["top"][0]["path"], "lib.rs")


if __name__ == "__main__":
    unittest.main()
