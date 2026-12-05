# Go optimisation decisions and rejection criteria

These are prompts for experiments, not a catalogue of mandatory rewrites. Source
keys refer to `sources.md`. Preserve project restrictions even when an alternative
might be faster.

## Remove work before changing representation

Inspect repeated traversal, parsing, normalisation, formatting, sorting, copying,
and allocation. Prefer a simpler algorithm or deleting duplicate work when the
contract permits it. Check whether an existing fast path or admitted/precomputed
value already solves the problem.

Static configuration can sometimes be prepared once. Per-input validity, admission,
authorisation, length limits, overflow handling, cancellation and external state
cannot be assumed static. Preserve error ordering and recovery behaviour when they
are part of the contract. “The common input is valid” does not justify skipping checks.

For compile-once/run-many work, define total cost as `construction + N * execution`.
When a change adds preparation cost `D` and saves `S` per operation, its simple CPU
break-even requires `N > D/S`, for positive `D` and `S`. Include retained memory and
expected reuse before recommending it. Measure cold creation, warm execution, reset,
and a realistic mixed lifetime separately.

Algorithmic wins require workload evidence too: a hash index may help a large set
while losing to a linear scan for tiny sets. Test size, key distribution, misses,
construction, and storage overhead. Locate any crossover size by measurement.

## Data layout, identity and pointer density

Consider flat slices or indices when traversal or GC work is material, ownership is
clear, and identity/mutation semantics permit it. Verify bounds, sentinel conventions,
index-width overflow, invalidation on rebuild, and all construction paths. Account
for additional indexed loads, copied values, and whole-buffer retention.

Hot/cold splitting is useful only when the hot path avoids enough cold data to pay
for the added representation. “Immutable engine plus goroutine-confined session” is
a useful candidate, not a mandatory redesign. Prove publication is safe and prevent
accidental concurrent session use. Do not expose mutable engine internals through
returned slices or maps.

The GC guide explicitly treats pointer reduction and field layout as targeted,
implementation-sensitive techniques. Use live/scannable memory and GC measurements
before making code less strongly typed with indices. Do not automatically reorder
structs or pack fields merely to reduce `Sizeof`. [S5]

Do not claim “fewer cache misses” from a CPU profile alone. Without appropriate
hardware-counter or equivalent evidence, say “layout hypothesis, with measured
end-to-end effect” rather than inventing a microarchitectural explanation.

## Allocation rate is not retention

For every reuse proposal, document who owns the backing memory, who may retain a
view, when mutation is allowed, and when the storage may be recycled. A slice capacity
limit can constrain append aliasing without releasing the original allocation.

Preallocate from known, validated bounds or measured distributions. Do not use an
untrusted length as an unchecked allocation hint. For scratch buffers and session
maps, run large-then-small inputs and measure what remains reachable after reset.

For exclusively owned pointer-bearing scratch, clear previously populated elements
before shrinking the visible length. `s = s[:0]` is not element clearing. Clear stale
references only within the actual ownership contract; do not mutate aliased storage.
Resetting a byte buffer's length does not mean releasing its backing capacity or
wiping sensitive contents. Follow the application's separate secret-handling policy.

Cloning a small substring or byte view may let a large backing allocation die and
may avoid unsafe aliasing. Judge the allocation against retained memory and lifetime,
not against an unconditional zero-allocation target.

Zero allocation is an explicit workload/API budget, not a synonym for efficient.
Heap allocations, allocation bytes, retained capacity, GC scanning, copying, and
peak process memory can move in different directions.

Go maps do not shrink: `delete` and `clear` keep the table's memory, so a reused
map sized by one large input retains that size. Replace it when retained memory
matters more than reallocation.

Interning with `unique.Make` (Go 1.23) can collapse repeated equal values to one
copy and make comparison a pointer compare, provided callers keep the
`unique.Handle` rather than the value. A cache that must not keep entries alive can
hold `weak.Pointer` values and remove dead entries with `runtime.AddCleanup` (Go
1.24). The rules for weak pointers and cleanups, on reachability, concurrency and
nil values, are in the `weak` and `runtime.AddCleanup` documentation; build the
cache from those, not from a summary.

Gate interning and weak caches like a pool: measure duplication or retention first,
then confirm retained memory, or the count of duplicate values, falls and lookups do
not cost more than they save. Neither gives a deterministic eviction time. [S12,
S13, S14]

## Copy elimination

Remove a copy before reaching for unsafe code. Each candidate below hands the caller
a view or moves data without an intermediate buffer, so it needs the ownership record
from "Allocation rate is not retention".

- Return a subslice or borrowed view instead of a copy when the lifetime can be
  stated, as `bufio.Reader.Peek` (until the next read) and `bufio.Scanner.Bytes`
  (until the next `Scan`) do. A small view of a large buffer keeps the whole
  buffer reachable.
- Let `io.Copy` reach a type that implements `io.WriterTo` or `io.ReaderFrom`, so it
  skips its own intermediate buffer; the method may still buffer internally. For
  some file and socket pairs, the standard library then uses an OS zero-copy call
  such as `sendfile` or `splice`. A wrapper that delegates these methods, or embeds
  a file or connection that has them, bypasses its own `Read` or `Write`, so
  counting, limits and transforms in those methods stop applying. Confirm the path
  with allocation and syscall measurement on the target OS rather than assuming it.
  [S10]
- Write scattered output with `net.Buffers` instead of joining the pieces first. Its
  `WriteTo` uses `writev` only on supported platforms and when the destination is
  one of the standard library's connection types; any other writer, such as a TLS
  connection or a counting wrapper, gets one `Write` per piece, which can cost more
  than joining. Measure on the actual writer. `WriteTo` also modifies the value it
  writes from; read its documentation before reusing one. [S11]

## Caller-supplied storage

An append-style function, `AppendX(dst []byte, ...) []byte`, writes into storage the
caller provides and lets a caller reuse one buffer across calls. Inside a hot path,
prefer the standard library's append forms over building a value and copying it:
`strconv.Append*`, `utf8.AppendRune`, the `binary.BigEndian` and
`binary.LittleEndian` append methods such as `AppendUint32`, `hash.Hash.Sum(b)`,
and `encoding.BinaryAppender`/`TextAppender` (Go 1.24) [S12]. `fmt.Appendf` and
`binary.Append` take `any`, so their arguments can still allocate.

Check the contract: the result may alias `dst`; callers must use the returned slice;
the contract states what `dst` holds after an error; and a `dst` without enough
capacity still allocates. Benchmark both a reused `dst` and a nil `dst`. The reused
case shows the saving; the nil case catches a regression for callers that keep no
buffer. Add the large-then-small run when `dst` is retained.

Whether an exported API should take caller-supplied storage is an API design decision
owned by `jacoelho:programming-go-api-design`. Bring it this measurement as evidence.

## sync.Pool gate

Start with local values or explicitly owned per-session scratch. Introduce a pool
only when an allocation/reuse bottleneck is measured and sharing is warranted.
A pool is not an ownership protocol, a lifecycle callback mechanism, or a hard
aggregate memory bound.

Before acceptance, establish a safe miss path; a complete reset protocol; exclusive
ownership while borrowed; no aliases surviving `Put`; no double return; safe handling
of error paths; and an explicit oversize policy. Measure reset work, cold and warm
behaviour, concurrency, GC activity, and large-then-small memory retention.

A per-object capacity cap does not impose a total pool bound. Resource admission
requiring a hard maximum needs a separate explicit mechanism. Do not put connections
or other resources requiring deterministic closure in a pool that may discard them.
Do not test correctness by assuming a specific object will survive, or be removed
by, a particular GC count.

## Compiler-sensitive hypotheses

Interfaces, type parameters, closures, and `defer` are not self-evident hot-path
problems. Identify the call site and actual allocation/dispatch/inlining behaviour.
A `string`/`[]byte` conversion is not automatically a heap allocation: optimised
contexts exist, so inspect the installed compiler's output. Treat historical wiki
implementation details as leads, not current universal guarantees. [S7]

Use narrowly scoped diagnostics, for example:

```bash
go test -run='^$' -gcflags='-m=2' ./internal/engine 2> escape.txt
# Inspect only the relevant production functions and their benchmark call sites.
```

The package is illustrative; select the actual target. Test code, sinks, changed
inlining conditions and callers can change escape decisions. Corroborate a reported
escape with measured allocation behaviour and lifetime. Do not derive an exact
allocations/op count by counting compiler messages. [S8]

Corroborate bounds-check diagnostics with measurement, as for escape analysis. To
see which checks remain in a hot loop, run it on the package that holds the hot
caller, since inlining changes which checks remain:

```bash
go test -run='^$' -gcflags='-d=ssa/check_bce/debug=1' ./internal/engine 2> bce.txt
```

`go tool compile -d=ssa/help` lists the SSA debug flags the installed toolchain
supports.

Rewrites that let the compiler prove an index in range, each with its condition:

- Range over the slice, `for i := range s`, when the loop bound always equals
  `len(s)`.
- Reslice a second slice to the first's length, `b = b[:len(a)]`, then index both
  inside `range a`. One check remains at the reslice. It checks against `cap(b)`,
  not `len(b)`, so use it only when `len(b) >= len(a)` is already guaranteed;
  otherwise the loop reads or writes past `len(b)` instead of panicking.
- Mask an index into a fixed-size array, `t[i&0xff]` on a `[256]T`. This needs a
  constant mask smaller than the array length, and must not hide an out-of-range
  index the contract rejects.
- Convert to an array pointer, `p := (*[4]byte)(b)`, then use constant indexes. One
  check remains at the conversion, which panics when `len(b) < 4`.
- Touch the highest index first, `_ = b[3]`, before reading `b[0]` to `b[3]`. It
  panics on input shorter than 4 bytes before any work, as described below.
- Guard with an unsigned comparison, `if uint(i) < uint(len(s))`, which also
  rejects negative `i`.

Which checks a rewrite removes depends on the compiler version; rerun the diagnostic
after a toolchain upgrade.

An early `_ = s[n-1]` moves the panic earlier: it fires before any partial write,
and it panics when `n` is 0 even if the loop would not have run. Preserve the panic
or error contract. Keep such a change only when the benchmark moves; the diagnostic
shows where checks are, not what they cost.

Inspect generated code only when it answers a specific remaining question. Do not
add `//go:noinline`, disable bounds checks, build with `-N -l`, or introduce assembly
and then claim a normal production comparison. Diagnostic builds are not acceptance
builds. Do not infer target-architecture performance from a development laptop.

Make hot code concrete only when that both simplifies it and has a demonstrated
benefit; useful interfaces and generic implementations stay otherwise.
Respect explicit no-reflection or dependency constraints independently of speed.

## Concurrency and external bottlenecks

Adding goroutines, sharding locks, atomics, or batching needs an explicit contention
or latency hypothesis. Preserve ordering, fairness where contractual, cancellation,
backpressure, bounded queueing and shutdown. Check the opposing workload: one worker,
low traffic, high contention, slow consumers, or a skewed key distribution.

A throughput increase can conceal worse tail latency, more in-flight work, or larger
memory peaks. Include these guardrails when relevant. Keep goroutine creation and
pooling behaviour representative; do not hide per-request startup outside timing.
Never use race-detector timings for an optimisation claim.

When CPU is low and requests are slow, inspect scheduling, locks, queueing, syscalls,
and dependencies before rewriting the CPU hot path. Capture actual GOMAXPROCS and
container quotas: runtime defaults are toolchain/environment-sensitive. [S9]

## GC settings and PGO are separate experiments

Use allocation rate, live/scannable heap, GC CPU and latency evidence before changing
GC settings. `GOGC` and `GOMEMLIMIT` trade resources; a soft Go-runtime memory limit is
not a hard RSS or cgroup limit. Do not disguise unbounded retention by disabling GC
or increasing memory budgets. Never change library callers' global runtime settings
as an incidental optimisation. [S5]

PGO is a legitimate compiler-level candidate for CPU-bound applications. Keep its
profile representative of the deployed application, not just the edited microbenchmark.
Record the profile's provenance, revision and identity, and validate on independent
representative workloads rather than only the training workload. [S6]

Run source changes and PGO changes as separate comparisons or an explicit matrix.
Check automatic `default.pgo` discovery. Do not claim generic library-wide gains from
one application's profile or assume a stale profile is either useless or guaranteed
to remain effective. Evaluate the actual target build. [S6]

## Unsafe proposals

Respect project and task restrictions on unsafe code. Introducing it requires
exhausted safer candidates, a material measured benefit, a documented
lifetime/aliasing and concurrency argument, and supported-platform checks. No
zero-copy view may outlive its source or observe a supposedly immutable string
being mutated through recycled storage. A benchmark cannot establish memory safety.

Convert with `unsafe.String`, `unsafe.StringData`, `unsafe.Slice` and
`unsafe.SliceData` (`unsafe.Slice` since Go 1.17, the others since Go 1.20), not the
deprecated `reflect.StringHeader` and `reflect.SliceHeader`. After `unsafe.String(p,
n)`, the bytes must never change for the string's lifetime, including through a pool
or reused buffer. Bytes reached through `unsafe.StringData` must never be modified
either. [S15]
