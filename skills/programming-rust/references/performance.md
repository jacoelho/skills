# Rust performance

## Heuristics

- Remove `.clone()`, `.to_string()`, `.collect()` and temporary `Vec` or `String` construction inside hot loops; iterate instead of materialising when the result is consumed once. See [ownership and cloning](ownership.md).
- Reserve with `with_capacity` or `reserve` when the size is known or bounded. Use `try_reserve` when allocation failure is part of the library contract.
- Prefer contiguous storage and indexes to pointer graphs (`Box`, `Rc`, `Arc` nodes) when stable addresses and shared identity are not required. Split hot fields from cold diagnostic data such as spans and source text.
- Keep regex compilation, parsing, normalisation, path canonicalisation and config lookup out of repeated paths: compile once and pass the compiled value in.
- Prefer caller-owned state or immutable compiled state plus per-call scratch to global caches behind locks. Reuse a scratch buffer only when its owner is obvious, reentrancy is preserved, and the retained capacity is intended.
- Async: per-call `Box<dyn Future>` or `BoxFuture`, per-call `spawn`, channels used as function calls, and locks held across `.await` each cost allocation or contention.
- Generics versus `dyn`: concrete or generic code suits measured inner loops; `dyn` suits many call sites on cold paths, where monomorphisation inflates compile time and binary size.
- Changing the hasher, collection, allocator, or adopting an arena, `SmallVec`, `ArrayVec` or interning needs a benchmark on representative inputs.
- Type layout is unspecified without an explicit `repr`; check sizes with `std::mem::size_of` and do not depend on field order.
- A performance change must not narrow `no_std`, `alloc`-only, MSRV, feature or SemVer promises, or change panic or allocation behaviour that callers rely on.

## Unsafe for speed

Consider `unsafe`, `MaybeUninit`, `Vec::set_len`, `get_unchecked`, raw pointers, explicit SIMD or FFI only after the safe alternatives are measured and found insufficient. The proposal must give the invariant, who upholds it, why safe callers cannot violate it, the benchmark showing the gain, and a Miri or fuzz plan for the new unsafe code. Bounds checks the optimiser cannot remove can often be hoisted with an up-front slice or length assertion instead.

## Measuring

`cargo bench` builds with the `bench` profile, which inherits `release` ([Cargo profiles](https://doc.rust-lang.org/cargo/reference/profiles.html)). For a single change with Criterion:

```bash
cargo bench --bench <name> -- --save-baseline before   # on the base revision
cargo bench --bench <name> -- --baseline before        # on the change
```

`--save-baseline <name>` stores results under that name, overwriting it; `--baseline <name>` compares against it without overwriting and fails if a benchmark is missing. Criterion reports a change only when it is statistically significant and larger than its configurable noise threshold; before trusting a small difference, run the base revision twice against itself and treat any change smaller than that spread as noise. Pin the machine state across runs: same power source, no other heavy processes.

`critcmp before after` tabulates saved baselines side by side (`cargo install critcmp`). It reads Criterion's undocumented internal files and can break across Criterion versions, so check its output against Criterion's own report.

For allocation counts, profiles and code size, use tools the project already has or the risk justifies: dhat or heaptrack for allocations, perf, Instruments or a flamegraph for CPU, cargo-bloat for code size.
For a campaign of many experiments against one benchmark, the method (charter, noise calibration, keep or discard, held-out confirmation) belongs to jacoelho:optimisation-campaign.
