"""Text scanners shared by the judges: declaration discovery and Rust surface counts.

The Lean side has NO text-pattern gate: the frozen statement set is discovered by
scanning declarations, and every behavioural check runs through the elaborator and
the kernel (see lean_tool). The Rust side keeps two baseline counters (unsafe and
extern blocks) because the Rust oracle - clean re-extraction, generated signatures,
carried test files - does not surface additions to carried unsafe code; the
kernel-level refinement is to read safety from the LLBC in a later version.
"""

from __future__ import annotations

import pathlib
import re

# Lean public declarations: theorem, lemma, def, abbrev, instance, axiom, opaque.
# A `private` prefix makes the declaration non-public and out of scope for the
# frozen statement set.
LEAN_DECL_RE = re.compile(
    r"^[ \t]*(?P<mods>(?:(?:private|protected|partial|noncomputable|unsafe|scoped)\s+)*)"
    r"(theorem|lemma|def|abbrev|instance|axiom|opaque)\s+"
    r"([A-Za-z_][A-Za-z0-9_'!?.]*[A-Za-z0-9_'!?]|[A-Za-z_])",
)

LEAN_PRIVATE_RE = re.compile(r"^[ \t]*private\b")

# Namespace blocks qualify the declarations inside them: `namespace Foo` ... `end Foo`.
LEAN_NAMESPACE_RE = re.compile(r"^[ \t]*namespace\s+([A-Za-z_][A-Za-z0-9_'!?.]*)")
LEAN_END_RE = re.compile(r"^[ \t]*end(?:\s+([A-Za-z_][A-Za-z0-9_'!?.]*))?\s*$")

# Rust surfaces the Rust judge counts.
RUST_UNSAFE_RE = re.compile(r"\bunsafe\b")
RUST_EXTERN_RE = re.compile(r"\bextern\s+(?:\"C\"|\"Rust\"|\"C-unwind\")")
RUST_PUB_FN_RE = re.compile(
    r"^\s*pub\s+(?:(?:safe|unsafe|async|const|extern(?:\s+\"[^\"]*\")?)\s+)*fn\s+([A-Za-z_][A-Za-z0-9_]*)",
    re.M,
)

# Aeneas-generated Lean signatures: `def name ...` in the generated file.
AENEAAS_DEF_RE = re.compile(r"^\s*def\s+([A-Za-z_][A-Za-z0-9_'!]*)", re.M)


def lean_decls(root: pathlib.Path) -> list[dict]:
    """Public declarations discovered by scan: [{name, kind, file}].

    `name` is fully qualified by the enclosing `namespace` blocks, because the
    surface checker has to refer to the constant the elaborator knows.
    """
    decls: list[dict] = []
    for path in sorted(root.rglob("*.lean")):
        rel = str(path.relative_to(root))
        if ".lake" in pathlib.PurePath(rel).parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        namespace: list[str] = []
        for line in text.splitlines():
            ns_match = LEAN_NAMESPACE_RE.match(line)
            if ns_match:
                namespace.extend(ns_match.group(1).split("."))
                continue
            end_match = LEAN_END_RE.match(line)
            if end_match:
                popped = end_match.group(1)
                count = len(popped.split(".")) if popped else 1
                for _ in range(min(count, len(namespace))):
                    namespace.pop()
                continue
            match = LEAN_DECL_RE.match(line)
            if not match:
                continue
            # The modifier prefix is part of the match, so read `private` from
            # there (the text before the match is just the preceding newline).
            if "private" in match.group("mods").split():
                continue
            name = match.group(3)
            if namespace:
                name = ".".join(namespace + [name])
            decls.append({"name": name, "kind": match.group(2), "file": rel})
    return decls


def rust_scan_counts(root: pathlib.Path) -> dict:
    """unsafe / extern / public-fn counts over *.rs (excluding target/)."""
    unsafe = 0
    extern = 0
    pub_fns: set[str] = set()
    for path in sorted(root.rglob("*.rs")):
        rel = pathlib.PurePath(str(path.relative_to(root)))
        if "target" in rel.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        unsafe += len(RUST_UNSAFE_RE.findall(text))
        extern += len(RUST_EXTERN_RE.findall(text))
        pub_fns.update(RUST_PUB_FN_RE.findall(text))
    return {"unsafe": unsafe, "extern": extern, "pub_fns": sorted(pub_fns)}


# --- Lean elaborator output parsing -------------------------------------------

AXIOMS_DEPENDS_RE = re.compile(r"'(.*)' depends on axioms: \[(.*)\]")
AXIOMS_NONE_RE = re.compile(r"'(.*)' does not depend on any axioms")


def parse_axioms_output(elab_output: str) -> dict[str, list[str]]:
    """Parse `#print axioms` lines into {decl: [axiom, ...]}.

    A declaration that prints "does not depend on any axioms" maps to [].
    The kernel reports every axiom a proof leans on, so this one map is the
    whole behavioural oracle for the Lean judge: a new `sorry` shows as
    sorryAx, a `native_decide` shows as Lean.ofReduceBool, and any other new
    axiom dependence shows by name.
    """
    axioms: dict[str, list[str]] = {}
    for match in AXIOMS_DEPENDS_RE.finditer(elab_output):
        names = [n.strip() for n in match.group(2).split(",") if n.strip()]
        axioms[match.group(1)] = names
    for match in AXIOMS_NONE_RE.finditer(elab_output):
        axioms.setdefault(match.group(1), [])
    return axioms


def parse_check_names(checker_text: str) -> list[str]:
    """The declaration names a surface checker file pins, in order."""
    names: list[str] = []
    for line in checker_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#print axioms "):
            names.append(stripped[len("#print axioms "):].strip())
    return names
