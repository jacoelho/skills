# Review checks

Primary sources: [Rust API Guidelines checklist](https://rust-lang.github.io/api-guidelines/checklist.html), [Cargo SemVer compatibility](https://doc.rust-lang.org/cargo/reference/semver.html), [Cargo features](https://doc.rust-lang.org/cargo/reference/features.html), [unsafe keyword](https://doc.rust-lang.org/reference/unsafe-keyword.html), [behaviour considered undefined](https://doc.rust-lang.org/reference/behavior-considered-undefined.html). Cite them when a finding rests on a language or Cargo rule.

## Soundness and unsafe

- A safe function through which a safe caller can reach undefined behaviour is unsound, whatever the docs say. The fix is a type or check that closes the path, or marking the function `unsafe` with a `# Safety` section.
- Each `unsafe` block, `unsafe fn`, `unsafe impl`, FFI boundary, `Pin` projection, `repr` reliance, raw pointer and union needs a stated invariant and a local argument that it holds.
- `unsafe impl Send` or `Sync`, and interior mutability behind unsafe, are where data races hide.
- `Drop` that can block, panic, re-enter user code, or depend on fallible cleanup.

## Public API and SemVer

- Public fields, exposed implementation types, and public dependencies in signatures commit the crate to them.
- SemVer hazards: removed or moved public items, changed trait bounds, new required parameters, new variants on a non-`#[non_exhaustive]` enum, new fields on an exhaustive struct, feature-gated items that change, layout that callers can observe, an unplanned `rust-version` bump.
- Traits: missing sealing where downstream impls are not meant, blanket impls that block future impls, traits that are not dyn-compatible where `dyn` is needed.
- Boolean or `Option` fields that encode a state machine belong in an enum.

## Features

- Features must be additive: enabling one may add API, not change existing behaviour.
- An optional dependency becomes an implicit feature with the dependency's name unless a feature refers to it with `dep:`.
- Check that `no_std` and default-features builds still compile and that each feature is documented.

## Errors and panics

- Library code that panics on input the caller controls, or whose `unwrap`, `expect`, indexing, arithmetic overflow or conversion panics are undocumented (`# Panics`).
- Errors that drop their source, flatten typed context into strings, or leave partial failure unclear.

## Async and concurrency

- Blocking calls in async code, locks held across `.await`, futures that are not cancellation-safe where callers `select!` on them, hidden coupling to one runtime, wrong `Send` or `Sync` bounds.

## Resources

- Files, sockets, handles, mmap regions, FFI allocations, tasks and timers with no clear owner or release path.

## Macros and wire formats

- Macros with poor hygiene, surprising syntax, bad spans or weak diagnostics; proc macros that do I/O.
- Serde or other wire formats that are part of the public contract: renamed fields, changed enum tagging, or new required fields break existing data.

## Tests that matter for Rust

Doctests on public items, compile-fail tests for API misuse that must not compile, feature combinations, documented panic and error contracts, and Miri runs over unsafe code.

## Commands

| Check | Command | Notes |
| --- | --- | --- |
| Format | `cargo fmt --check` | |
| Lints | `cargo clippy --workspace --all-targets --all-features` | `--all-features` fails on crates with mutually exclusive features; use `cargo hack` or one run per feature set instead. |
| Tests | `cargo test --workspace --all-features` | Includes doctests for library targets; `cargo test --doc` runs only doctests. |
| Feature matrix | `cargo hack check --feature-powerset --no-dev-deps` | Optional tool: `cargo +stable install cargo-hack --locked`. Add `--depth 2` when the powerset is large; `--each-feature` checks one feature at a time. |
| MSRV | `cargo hack check --rust-version` | Runs `cargo check` through `rustup run` with the toolchain named by `package.rust-version`. |
| SemVer | `cargo semver-checks` | Optional tool: `cargo install cargo-semver-checks --locked`. Compares the public API with the latest release on crates.io. Back every SemVer claim in a review with it or with the Cargo SemVer reference. |
| Undefined behaviour | `rustup toolchain install nightly --component miri`, then `cargo +nightly miri test` | Interprets the tests and reports UB it observes on the paths they run. Slow; filter with `cargo +nightly miri test <name>`. Miri has no access to most FFI and platform APIs, so tests that call them fail under it. |
