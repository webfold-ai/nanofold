# One Charon + Aeneas extraction pass, bounded, with receipts.
#
# Usage: charon_extract.sh <crate-dir> <out-dir>
#
# Runs `charon cargo --preset=aeneas` and `aeneas -backend lean` inside the
# crate directory, then copies every produced artifact (.llbc, generated Lean)
# into the output directory. Charon reads the crate's own Charon.toml, so
# exclusions and narrowed scope apply exactly as configured there.
#
# Exact artifact names follow the Charon/Aeneas versions in use (the team's
# pinned install); adjust the two `cp` lines if a version renames its outputs.
set -euo pipefail

CRATE="$1"
OUT="$2"

mkdir -p "$OUT"

cd "$CRATE"

timeout 1800 charon cargo --preset=aeneas

LLBC="$(ls -t *.llbc | head -1)"
test -n "$LLBC"

timeout 1800 aeneas -backend lean "$LLBC"

cp "$LLBC" "$OUT/"
for f in *.lean; do
    test -f "$f" && cp "$f" "$OUT/"
done

echo "charon_extract: artifacts in $OUT:"
ls -la "$OUT"
