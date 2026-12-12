---
name: programming-rust
description: Reviews and improves Rust crates, pull requests and designs for soundness, unsafe boundaries, public API and SemVer, Cargo features, errors and panics, async and concurrency, ownership and cloning, and allocation in hot paths. Use when reviewing Rust code, deciding between owned and borrowed types, removing clones, or judging a Rust performance change or benchmark. Not for general simplification or deciding whether an abstraction should exist (jacoelho:programming-simplicity), test design (jacoelho:testing), or a multi-experiment optimisation loop (jacoelho:optimisation-campaign).
argument-hint: "[review | performance] [crate path | diff]"
---

# Programming Rust

Two routes share one order of concern: soundness first, then a correct contract, then speed. A faster version of unsound code is not an improvement, and a performance change that risks soundness is rejected or postponed until a safe version exists.

## Map the crate first

Before judging lines, read `Cargo.toml` (workspace layout, features, `rust-version`, crate type, dependencies), `src/lib.rs` (module visibility, re-exports, public types, traits and errors), and every unsafe site:

```bash
rg 'unsafe|repr\(|extern|Pin<|UnsafeCell|MaybeUninit|ManuallyDrop|transmute|from_raw|into_raw'
```

Note the data flow, ownership boundaries, aliasing invariants and public surface, and judge local code against that shape.
## Review route

Use for a crate, diff or design review. Read [review checks](references/review-checks.md) for what to look for in soundness, public API and SemVer, features, errors and panics, async, resources, macros and wire formats, and for the commands that check each.

For each finding give the location, the mechanism, the consequence, and the smaller or sounder replacement, and say whether the fix is safe now or needs a test first. For unsafe findings also name the invariant, who must uphold it, and how a safe caller could break it. For public API findings say whether the problem is correctness, SemVer, ergonomics or documentation; shrinking or sealing the API usually beats promising compatibility by accident.

Run the checks that fit and say which you did not run.

## Ownership and clones

Signatures, struct fields and `.clone()` calls come up in both routes. Read [ownership and cloning](references/ownership.md) when choosing between owned and borrowed types, removing clones, or reviewing a change that adds lifetimes to remove an allocation.

## Performance route

Use for hot paths, allocation work, benchmark or profile analysis, and unsafe proposed for speed. Read [performance](references/performance.md) for the Rust-specific heuristics, the conditions an unsafe optimisation must meet, and how to compare Criterion runs against noise.

State the contract the change must preserve before tuning: errors, panic behaviour, ownership, determinism, features, `no_std`, MSRV. Label any claim without a benchmark as a hypothesis. When the work becomes a series of experiments against a fixed benchmark, hand it to jacoelho:optimisation-campaign.
