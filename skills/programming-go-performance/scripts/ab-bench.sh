#!/usr/bin/env bash
# Compares benchmarks of one Go package in two existing checkouts.
#
# Required:
#   OLD_DIR, NEW_DIR  absolute baseline and candidate checkouts
#   OUT               absolute directory for results; must not exist
#   PKG               one package, such as ./internal/engine
#   BENCH             benchmark regular expression
#   SAMPLES           runs per side, declared in advance; 10 or more to confirm
#   CPU               GOMAXPROCS for the benchmark
#   PGO               off, or an absolute profile path used for both sides
# Optional:
#   BENCHTIME         default 1s
#   TIMEOUT           seconds before a run is killed, default 600
set -euo pipefail

die() { printf 'ab-bench: %s\n' "$*" >&2; exit 1; }

for name in OLD_DIR NEW_DIR OUT PKG BENCH SAMPLES CPU PGO; do
  [[ -n "${!name:-}" ]] || die "$name is required"
done
BENCHTIME="${BENCHTIME:-1s}"
TIMEOUT="${TIMEOUT:-600}"
for name in OLD_DIR NEW_DIR OUT; do
  [[ "${!name}" = /* ]] || die "$name must be an absolute path"
done
for name in SAMPLES CPU TIMEOUT; do
  [[ "${!name}" =~ ^[1-9][0-9]*$ ]] || die "$name must be a positive integer"
done
[[ "$PGO" = off || "$PGO" = /* ]] || die "PGO must be off or an absolute path"
[[ ! -e "$OUT" ]] || die "OUT already exists; remove it or choose another"

old_pkgdir="$(cd "$OLD_DIR" && go list -f '{{.Dir}}' "$PKG")"
new_pkgdir="$(cd "$NEW_DIR" && go list -f '{{.Dir}}' "$PKG")"
[[ -d "$old_pkgdir" && -d "$new_pkgdir" ]] || die "PKG must select exactly one package"
mkdir "$OUT"
trap '[[ -f "$OUT/order.txt" ]] || rm -rf "$OUT"' EXIT
(cd "$OLD_DIR" && go test -c -pgo="$PGO" -o "$OUT/baseline.test" "$PKG")
(cd "$NEW_DIR" && go test -c -pgo="$PGO" -o "$OUT/candidate.test" "$PKG")
for side in baseline candidate; do
  [[ -f "$OUT/$side.test" ]] || die "PKG has no test files in $side"
done

# go test -c does not stamp the VCS revision into the binary.
describe_side() {
  printf '%s: %s\n' "$1" "$2"
  if git -C "$2" rev-parse HEAD 2>/dev/null; then
    git -C "$2" status --porcelain
    git -C "$2" diff HEAD > "$OUT/$1.diff"
  else
    printf 'no git revision\n'
  fi
  (cd "$2" && go env -json GOOS GOARCH GOAMD64 GOARM64 CGO_ENABLED GOFLAGS GOTOOLCHAIN GOWORK)
}

{
  describe_side baseline "$OLD_DIR"
  describe_side candidate "$NEW_DIR"
  printf 'PGO=%s CPU=%s SAMPLES=%s BENCHTIME=%s\n' "$PGO" "$CPU" "$SAMPLES" "$BENCHTIME"
  printf 'GOGC=%s GOMEMLIMIT=%s GODEBUG=%s\n' \
    "${GOGC-<unset>}" "${GOMEMLIMIT-<unset>}" "${GODEBUG-<unset>}"
  go version -m "$OUT/baseline.test" "$OUT/candidate.test"
} > "$OUT/environment.txt"

# The testing package stops its -test.timeout alarm before benchmarks start.
# The run gets its own process group so that stopping it also stops its children.
with_timeout() {
  perl -e '
    my $limit = shift;
    my $pid = fork // die "fork: $!\n";
    if (!$pid) { setpgrp; exec @ARGV or die "exec: $!\n" }
    my $stop = sub { kill "KILL", -$pid; waitpid $pid, 0; die "$_[0]\n" };
    $SIG{ALRM} = sub { $stop->("killed after $limit seconds") };
    $SIG{$_} = sub { $stop->("interrupted") } for qw(INT TERM HUP);
    alarm $limit;
    waitpid $pid, 0;
    exit($? ? 1 : 0);
  ' "$TIMEOUT" "$@"
}

run_one() {
  local side="$1" pkgdir="$2" sample="$3"
  printf '%s %s\n' "$sample" "$side" >> "$OUT/order.txt"
  (cd "$pkgdir" && with_timeout "$OUT/$side.test" \
    -test.run='^$' -test.bench="$BENCH" -test.benchmem \
    -test.benchtime="$BENCHTIME" -test.count=1 -test.cpu="$CPU") \
    >> "$OUT/$side.txt" 2>> "$OUT/$side.stderr.txt" \
    || die "$side run $sample failed; see $OUT/$side.txt and $OUT/$side.stderr.txt"
  grep -q '^Benchmark' "$OUT/$side.txt" || die "no benchmark result in $side: BENCH matched nothing or every match was skipped; see $OUT/$side.txt"
}

for ((i = 1; i <= SAMPLES; i++)); do
  if ((i % 2)); then
    run_one baseline "$old_pkgdir" "$i"
    run_one candidate "$new_pkgdir" "$i"
  else
    run_one candidate "$new_pkgdir" "$i"
    run_one baseline "$old_pkgdir" "$i"
  fi
done

if command -v benchstat >/dev/null 2>&1; then
  benchstat "$OUT/baseline.txt" "$OUT/candidate.txt" | tee "$OUT/benchstat.txt"
else
  printf 'benchstat is not installed; raw output is in %s\n' "$OUT" >&2
fi
