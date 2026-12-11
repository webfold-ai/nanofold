/-
A tiny corpus for the lean-nanolizer round-trip: three public declarations,
core Lean only (no Mathlib), no axiom dependence beyond what the elaborator
records at freeze time.
-/

def double (n : Nat) : Nat := n + n

theorem double_double (n : Nat) : double (double n) = 4 * n := by
  unfold double
  omega

theorem add_comm_nat (a b : Nat) : a + b = b + a := Nat.add_comm a b
