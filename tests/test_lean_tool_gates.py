"""Unit tests for the lean-nanolizer gates: the statement-type pin (P3) and
the new-public-declaration axiom guard (P7). No Lean toolchain needed."""

import unittest

from nanofold import lean_tool, scanners


class StatementTypePin(unittest.TestCase):
    FROZEN = {
        "double": "double : Nat → Nat",
        "add_comm_nat": "add_comm_nat : ∀ (a b : Nat), a + b = b + a",
    }

    def test_identical_types_are_green(self):
        self.assertEqual(lean_tool.diff_statement_types(self.FROZEN, dict(self.FROZEN)), [])

    def test_whitespace_reflow_is_not_a_change(self):
        current = {
            "double": "double : Nat →\n  Nat",
            "add_comm_nat": "add_comm_nat : ∀ (a b : Nat),\n a + b = b + a",
        }
        self.assertEqual(lean_tool.diff_statement_types(self.FROZEN, current), [])

    def test_weakened_statement_is_red(self):
        # The attack the pin exists for: same name, weakened conclusion.
        current = {
            "double": "double : Nat → Nat",
            "add_comm_nat": "add_comm_nat : ∀ (a b : Nat), True",
        }
        findings = lean_tool.diff_statement_types(self.FROZEN, current)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["rule"], "statement_type_changed")
        self.assertEqual(findings[0]["decl"], "add_comm_nat")

    def test_retyped_statement_is_red(self):
        current = {"double": "double : Nat → Int", "add_comm_nat": self.FROZEN["add_comm_nat"]}
        findings = lean_tool.diff_statement_types(self.FROZEN, current)
        self.assertEqual([f["decl"] for f in findings], ["double"])
        self.assertEqual(findings[0]["frozen"], "double : Nat → Nat")
        self.assertEqual(findings[0]["current"], "double : Nat → Int")

    def test_missing_declaration_is_red(self):
        findings = lean_tool.diff_statement_types(
            self.FROZEN, {"double": "double : Nat → Nat"})
        self.assertEqual([f["decl"] for f in findings], ["add_comm_nat"])
        self.assertEqual(findings[0]["rule"], "statement_type_changed")

    def test_parser_and_diff_agree_on_a_realistic_run(self):
        # A weakened rewrite prints its own (wrong) type; the pin catches it
        # even though `#check` and `#print axioms` both succeed.
        out = (
            "double : Nat → Nat\n"
            "'double' does not depend on any axioms\n"
            "add_comm_nat : ∀ (a b : Nat), True\n"
            "'add_comm_nat' does not depend on any axioms\n"
        )
        types = scanners.parse_check_output(out, ["double", "add_comm_nat"])
        findings = lean_tool.diff_statement_types(self.FROZEN, types)
        self.assertEqual([f["decl"] for f in findings], ["add_comm_nat"])


class NewPublicAxiomGuard(unittest.TestCase):
    def test_sorry_in_new_public_decl_is_blocking(self):
        findings = lean_tool.new_public_axiom_findings({"sneaky": ["sorryAx"]}, ["sneaky"])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["rule"], "new_public_axioms")
        self.assertNotIn("severity", findings[0])  # no severity = blocking (RED)

    def test_native_decide_is_forbidden_too(self):
        findings = lean_tool.new_public_axiom_findings({"fast": ["Lean.ofReduceBool"]}, ["fast"])
        self.assertEqual(
            findings[0]["detail"], "new public declaration depends on ['Lean.ofReduceBool']")

    def test_clean_new_decl_passes(self):
        self.assertEqual(lean_tool.new_public_axiom_findings({"helper": []}, ["helper"]), [])

    def test_standard_axioms_pass(self):
        findings = lean_tool.new_public_axiom_findings(
            {"t": ["propext", "Quot.sound"]}, ["t"])
        self.assertEqual(findings, [])

    def test_unreported_decl_is_blocking(self):
        # Fail closed: a name the guard asked about with no output is a violation.
        findings = lean_tool.new_public_axiom_findings({}, ["ghost"])
        self.assertEqual([f["rule"] for f in findings], ["new_public_axioms"])

    def test_only_new_decls_are_guarded(self):
        # Frozen declarations are judged by the axiom diff, not by this guard.
        findings = lean_tool.new_public_axiom_findings({"old_thing": ["sorryAx"]}, [])
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
