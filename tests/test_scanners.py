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

    def test_lake_dir_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            buried = root / ".lake" / "build"
            buried.mkdir(parents=True)
            (buried / "x.lean").write_text("theorem ghost : True := trivial\n", encoding="utf-8")
            self.assertEqual(scanners.lean_decls(root), [])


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


class CheckOutputParsing(unittest.TestCase):
    """The `#check @Name` outputs of a surface checker, delimited by axiom lines."""

    def test_unprefixed_blocks(self):
        # The exact shape `lake env lean` prints on the pinned toolchain:
        # one type line per #check, one axiom line per #print axioms, in order.
        out = (
            "double : Nat → Nat\n"
            "'double' does not depend on any axioms\n"
            "double_double : ∀ (n : Nat), double (double n) = 4 * n\n"
            "'double_double' depends on axioms: [propext, Quot.sound]\n"
            "add_comm_nat : ∀ (a b : Nat), a + b = b + a\n"
            "'add_comm_nat' does not depend on any axioms\n"
        )
        types = scanners.parse_check_output(out, ["double", "double_double", "add_comm_nat"])
        self.assertEqual(types["double"], "double : Nat → Nat")
        self.assertIn("∀ (n : Nat)", types["double_double"])
        self.assertEqual(len(types), 3)

    def test_prefixed_and_wrapped_blocks(self):
        # A toolchain that prefixes diagnostics with a position, and a type
        # that wraps onto a second line.
        out = (
            "probe.lean:3:0: information: double : Nat →\n"
            "  Nat\n"
            "\n"
            "'double' does not depend on any axioms\n"
            "probe.lean:5:0: information: double_double : Nat → Nat\n"
            "\n"
            "'double_double' depends on axioms: [propext]\n"
        )
        types = scanners.parse_check_output(out, ["double", "double_double"])
        self.assertEqual(types["double"], "double : Nat →\nNat")
        self.assertEqual(types["double_double"], "double_double : Nat → Nat")
        self.assertEqual(
            scanners.normalize_type_text(types["double"]), "double : Nat → Nat")

    def test_leading_at_sign_accepted(self):
        # A statement with leading implicit arguments prints `@Name : ...`
        # under `#check @Name`; the parser must accept the `@` (F2).
        out = (
            "@poly : {α : Type} → α → α\n"
            "'poly' does not depend on any axioms\n"
            "plain : Nat\n"
            "'plain' does not depend on any axioms\n"
        )
        types = scanners.parse_check_output(out, ["poly", "plain"])
        self.assertEqual(types["poly"], "@poly : {α : Type} → α → α")
        self.assertEqual(types["plain"], "plain : Nat")

    def test_empty_pin_list_is_clean(self):
        self.assertEqual(scanners.parse_check_output("", []), {})
        self.assertEqual(scanners.parse_check_output("\n\n", []), {})

    def test_out_of_order_raises(self):
        out = "'foo' does not depend on any axioms\nbar : Nat\n"
        with self.assertRaises(ValueError):
            scanners.parse_check_output(out, ["foo", "bar"])

    def test_missing_blocks_raise(self):
        out = "foo : Nat → Nat\n'foo' does not depend on any axioms\n"
        with self.assertRaises(ValueError):
            scanners.parse_check_output(out, ["foo", "bar"])

    def test_extra_output_raises(self):
        out = "foo : Nat → Nat\n'foo' does not depend on any axioms\nstray line\n"
        with self.assertRaises(ValueError):
            scanners.parse_check_output(out, ["foo"])


class DottedAeneasDefs(unittest.TestCase):
    """Comments never produce phantom declarations (F1)."""

    def test_strips_nested_block_and_line_comments(self):
        text = (
            "/- outer /- inner -/ still outer -/\n"
            "theorem kept : True := trivial -- axiom ghost : False\n"
        )
        stripped = scanners.strip_lean_comments(text)
        self.assertIn("theorem kept", stripped)
        self.assertNotIn("ghost", stripped)
        self.assertNotIn("inner", stripped)
        # The `-- axiom ghost` tail never yields a declaration.
        self.assertEqual(scanners.parse_check_names(stripped), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "C.lean").write_text(text, encoding="utf-8")
            self.assertEqual(
                [d["name"] for d in scanners.lean_decls(root)], ["kept"])

    def test_docstring_prose_axiom_is_not_a_decl(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "A.lean").write_text(
                "/-\n"
                "Audit notes, wrapped over several lines.\n"
                "axiom dependencies holds for every item below.\n"
                "-/\n"
                "/-! Module doc: axiom foo : False lives in prose. -/\n"
                "/-- Doc comment: axiom bar sneaks in here. -/\n"
                "theorem real : True := trivial\n",
                encoding="utf-8",
            )
            self.assertEqual(scanners.lean_decls(root), [{"name": "real", "kind": "theorem", "file": "A.lean"}])

    def test_decl_after_comment_block_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "B.lean").write_text(
                "/- a comment /- nested -/ more -/\n"
                "def after_comment : Nat := 1\n",
                encoding="utf-8",
            )
            names = [d["name"] for d in scanners.lean_decls(root)]
            self.assertEqual(names, ["after_comment"])


class DottedAeneasDefs(unittest.TestCase):
    """Aeneas emits fully qualified dotted names; the regex follows them (F5)."""

    def test_dotted_names_captured_whole(self):
        text = (
            "def scalar.u128.checked_add (a : Nat) : Nat := a\n"
            "def Foo.bar : Nat := 1\n"
            "def plain : Nat := 2\n"
        )
        self.assertEqual(
            scanners.AENEAAS_DEF_RE.findall(text),
            ["scalar.u128.checked_add", "Foo.bar", "plain"],
        )

    def test_missing_pub_fns_accepts_dotted_full_names(self):
        lean_defs = {"scalar.u128.checked_add", "scalar.u128.wrapping_mul", "top"}
        self.assertEqual(
            scanners.missing_pub_fns(["checked_add", "wrapping_mul", "top", "gone"], lean_defs),
            ["gone"],
        )
        self.assertEqual(scanners.missing_pub_fns([], lean_defs), [])


class UnallowedAxioms(unittest.TestCase):
    """New-public guard: anything outside the kernel set and the frozen allowlist."""

    def test_kernel_trio_never_flagged(self):
        self.assertEqual(
            scanners.unallowed_axioms(["propext", "Classical.choice", "Quot.sound"]), [])

    def test_sorry_native_decide_and_new_axioms_flagged(self):
        self.assertEqual(
            scanners.unallowed_axioms(["sorryAx"]), ["sorryAx"])
        self.assertEqual(
            scanners.unallowed_axioms(["Lean.ofReduceBool"]), ["Lean.ofReduceBool"])
        self.assertEqual(
            scanners.unallowed_axioms(["cheat"]), ["cheat"])

    def test_frozen_allowlist_clears_corpus_axioms(self):
        self.assertEqual(
            scanners.unallowed_axioms(["cheat", "propext"], allowed_extra=["cheat"]), [])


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

    def test_per_file_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "lib.rs").write_text("unsafe { 1 }\n", encoding="utf-8")
            (src / "other.rs").write_text("pub fn clean() {}\n", encoding="utf-8")
            counts = scanners.rust_scan_counts(root)
            self.assertEqual(
                counts["per_file"],
                {"src/lib.rs": {"unsafe": 1, "extern": 0},
                 "src/other.rs": {"unsafe": 0, "extern": 0}},
            )

    def test_target_dir_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            buried = root / "target" / "debug"
            buried.mkdir(parents=True)
            (buried / "generated.rs").write_text("unsafe { 1 }\n", encoding="utf-8")
            counts = scanners.rust_scan_counts(root)
            self.assertEqual(counts["unsafe"], 0)
            self.assertEqual(counts["per_file"], {})


if __name__ == "__main__":
    unittest.main()
