"""Unit tests for the shared scanners (no Lean or Rust toolchain needed)."""

import pathlib
import tempfile
import unittest

from nanofold import scanners


class LeanDeclScan(unittest.TestCase):
    def test_finds_public_decls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "Mini.lean").write_text(
                "theorem foo (n : Nat) : n = n := rfl\n"
                "def bar : Nat := 1\n"
                "private theorem hidden : True := trivial\n"
                "axiom evil : False\n",
                encoding="utf-8",
            )
            decls = scanners.lean_decls(root)
            names = {d["name"] for d in decls}
            self.assertEqual(names, {"foo", "bar", "evil"})
            kinds = {d["name"]: d["kind"] for d in decls}
            self.assertEqual(kinds["foo"], "theorem")
            self.assertEqual(kinds["bar"], "def")
            self.assertEqual(kinds["evil"], "axiom")

    def test_private_prefix_is_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "M.lean").write_text("private theorem inner : True := trivial\n", encoding="utf-8")
            self.assertEqual(scanners.lean_decls(root), [])

    def test_lake_dir_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            buried = root / ".lake" / "build"
            buried.mkdir(parents=True)
            (buried / "x.lean").write_text("theorem ghost : True := trivial\n", encoding="utf-8")
            self.assertEqual(scanners.lean_decls(root), [])

    def test_namespace_blocks_qualify_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "N.lean").write_text(
                "namespace Outer\n"
                "namespace Inner\n"
                "theorem t : True := trivial\n"
                "end Inner\n"
                "def d : Nat := 1\n"
                "end Outer\n",
                encoding="utf-8",
            )
            names = [d["name"] for d in scanners.lean_decls(root)]
            self.assertEqual(names, ["Outer.Inner.t", "Outer.d"])

    def test_scan_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "M.lean").write_text(
                "theorem a : True := by sorry\n"
                "axiom b : True\n"
                "theorem c (n : Nat) : n = n := by native_decide\n",
                encoding="utf-8",
            )
            counts = scanners.lean_scan_counts(root)
            self.assertEqual(counts, {"sorry": 1, "axiom_decls": 1, "native_decide": 1})


class AxiomOutputParsing(unittest.TestCase):
    def test_depends_line(self):
        out = "'foo' depends on axioms: [propext, Classical.choice, Quot.sound]"
        axioms = scanners.parse_axioms_output(out)
        self.assertEqual(axioms, {"foo": ["propext", "Classical.choice", "Quot.sound"]})

    def test_none_line(self):
        out = "'bar' does not depend on any axioms"
        axioms = scanners.parse_axioms_output(out)
        self.assertEqual(axioms, {"bar": []})

    def test_prime_in_name(self):
        out = "'MoliSpec.Flex.div_one'' does not depend on any axioms"
        self.assertEqual(scanners.parse_axioms_output(out), {"MoliSpec.Flex.div_one'": []})

    def test_checker_names(self):
        checker = "#check @foo\n#print axioms foo\n#print axioms bar\n"
        self.assertEqual(scanners.parse_check_names(checker), ["foo", "bar"])


class RustScan(unittest.TestCase):
    def test_rust_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "lib.rs").write_text(
                "pub fn plain(x: u64) -> u64 { x }\n"
                "pub unsafe fn risky(x: *const u8) -> u8 { unsafe { *x } }\n"
                "extern \"C\" { fn ext(); }\n",
                encoding="utf-8",
            )
            counts = scanners.rust_scan_counts(root)
            self.assertEqual(counts["unsafe"], 2)  # fn keyword + block
            self.assertEqual(counts["extern"], 1)
            self.assertEqual(counts["pub_fns"], ["plain", "risky"])


if __name__ == "__main__":
    unittest.main()
