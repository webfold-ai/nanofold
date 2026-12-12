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

# Aeneas-generated Lean signatures: `def name ...` in the generated file. Names are
# dotted and fully qualified (`def scalar.u128.checked_add`), so the identifier
# pattern runs past dots the same way LEAN_DECL_RE's does.
AENEAAS_DEF_RE = re.compile(
    r"^\s*def\s+([A-Za-z_][A-Za-z0-9_'!?.]*[A-Za-z0-9_'!?]|[A-Za-z_])",
    re.M,
)

# A leading diagnostic header some Lean versions put on the message's first line,
# e.g. `path:line:col: information: <message>`.
CHECK_HEADER_RE = re.compile(r"^\S+:\d+:\d+:\s+(?:information|info):\s?")

# Axioms the standard kernel introduces on ordinary proofs; they never count as
# new dependencies on a new public declaration.
STANDARD_KERNEL_AXIOMS = ("propext", "Classical.choice", "Quot.sound")


def strip_lean_comments(text: str) -> str:
    """Lean comments removed, line structure preserved.

    Handles `/- ... -/` block comments (nestable), the doc variants `/-- ... -/`
    and `/-! ... -/` (both start with `/-`), and `-- ...` line comments. A block
    comment collapses to one space so the surrounding line structure - which the
    namespace tracker reads - survives. Scanner-grade, not a full lexer: comment
    markers inside string literals are not special-cased.
    """
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("/-", i):
            depth = 1
            i += 2
            while i < n and depth:
                if text.startswith("/-", i):
                    depth += 1
                    i += 2
                elif text.startswith("-/", i):
                    depth -= 1
                    i += 2
                else:
                    i += 1
            out.append(" ")
        elif text.startswith("--", i):
            while i < n and text[i] != "\n":
                i += 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def lean_decls(root: pathlib.Path) -> list[dict]:
    """Public declarations discovered by scan: [{name, kind, file}].

    Comments are stripped before the decl regex runs, so prose inside a doc
    comment that happens to start with `axiom` or `theorem` never becomes a
    phantom declaration.
    `name` is fully qualified by the enclosing `namespace` blocks, because the
    surface checker has to refer to the constant the elaborator knows.
    """
    decls: list[dict] = []
    for path in sorted(root.rglob("*.lean")):
        rel = str(path.relative_to(root))
        if ".lake" in pathlib.PurePath(rel).parts:
            continue
        text = strip_lean_comments(path.read_text(encoding="utf-8", errors="ignore"))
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
    """unsafe / extern / public-fn counts over *.rs (excluding target/).

    The unsafe/extern counts also land per file, so a rewrite that relocates
    unsafe code stays visible in the report even when the totals do not move.
    """
    unsafe = 0
    extern = 0
    pub_fns: set[str] = set()
    per_file: dict[str, dict[str, int]] = {}
    for path in sorted(root.rglob("*.rs")):
        rel = pathlib.PurePath(str(path.relative_to(root)))
        if "target" in rel.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        file_unsafe = len(RUST_UNSAFE_RE.findall(text))
        file_extern = len(RUST_EXTERN_RE.findall(text))
        unsafe += file_unsafe
        extern += file_extern
        pub_fns.update(RUST_PUB_FN_RE.findall(text))
        per_file[str(rel)] = {"unsafe": file_unsafe, "extern": file_extern}
    return {
        "unsafe": unsafe,
        "extern": extern,
        "pub_fns": sorted(pub_fns),
        "per_file": per_file,
    }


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


def normalize_type_text(text: str) -> str:
    """Whitespace-insensitive form of an elaborated type for comparison.

    The pretty-printer may reflow or indent a type; a real statement change
    always reprints differently.
    """
    return " ".join(text.split())


def parse_check_output(elab_output: str, names: list[str]) -> dict[str, str]:
    """The `#check @Name` outputs of a surface checker, keyed by declaration.

    The checker pins one `#check` and one `#print axioms` per declaration, in
    the same order, so the axiom lines delimit the check blocks: the lines
    between one axiom line and the next are the next declaration's printed
    type (long types wrap across lines). A statement with leading implicit or
    instance arguments prints `@Name : ...` under `#check @Name`, so an
    optional leading `@` is accepted before the expected name. A block that
    does not start with the expected declaration name, or a block count that
    disagrees with the pin list, raises ValueError - the caller decides
    whether that is a fault or a finding.
    """
    types: dict[str, str] = {}
    index = 0
    block: list[str] = []
    for line in elab_output.splitlines():
        stripped = line.strip()
        if AXIOMS_DEPENDS_RE.search(stripped) or AXIOMS_NONE_RE.search(stripped):
            if block:
                types[names[index]] = "\n".join(block)
                index += 1
                block = []
            continue
        if not stripped:
            continue
        if index >= len(names) and not block:
            raise ValueError("more #check output than pinned declarations")
        header = CHECK_HEADER_RE.match(stripped)
        if header:
            stripped = stripped[header.end():].strip()
            if not stripped:
                continue
        if not block:
            body = stripped[1:] if stripped.startswith("@") else stripped
            if not body.startswith(names[index]):
                raise ValueError(
                    f"#check output out of order: expected {names[index]}, got {stripped!r}"
                )
        block.append(stripped)
    if block:
        types[names[index]] = "\n".join(block)
        index += 1
    if index != len(names):
        raise ValueError(f"{len(names)} declarations pinned, {index} #check outputs found")
    return types


def unallowed_axioms(axiom_names: list[str], allowed_extra: list[str] | tuple = ()) -> list[str]:
    """Axioms a declaration depends on that are neither standard kernel axioms nor in
    the original's frozen allowlist (sorryAx, native_decide, a corpus axiom the
    original never used)."""
    return sorted(
        (set(axiom_names) - set(STANDARD_KERNEL_AXIOMS)) - set(allowed_extra)
    )


def missing_pub_fns(pub_fns: list[str], lean_defs: set[str]) -> list[str]:
    """Frozen public fns absent from the generated Lean encoding.

    Aeneas qualifies names for nested Rust (module or impl paths become dotted
    Lean names, `scalar.u128.checked_add`), so a public fn counts as present
    when a generated def ends with `.fn` too.
    """
    missing: list[str] = []
    for fn in pub_fns:
        if fn in lean_defs or any(d.endswith("." + fn) for d in lean_defs):
            continue
        missing.append(fn)
    return missing
