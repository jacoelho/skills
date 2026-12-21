---
name: programming-go-performance
description: Investigate, measure or review Go performance, including slow code, regressions, allocations, memory growth, goroutine leaks, benchmarks, pprof profiles and traces. Use before changing Go code for speed or memory, and when judging an optimisation proposal, even an unmeasured one. Not for a campaign of many experiments (jacoelho:optimisation-campaign).
---

# Go Performance

Prioritise correctness, then simplicity, then performance. "No change justified" and "inconclusive" are valid results. Reading code can identify a cost mechanism; only measurement establishes a speedup.

Run small reviews and single experiments in the main session. When repeated benchmark runs or profile output would flood it, delegate to the `jacoelho:programming-go-performance` subagent. Its description lists what the brief must contain.

Read [profiling](references/profiling.md) before capturing, comparing or interpreting a profile.

## Limits

Performance work alone does not authorise changing public contracts, dependencies, the toolchain version, production instrumentation, or process-wide runtime settings such as `GOGC`, CPU affinity or machine configuration. Do not install tools or access production without permission. Use a separate worktree for disposable experiments, and respect project restrictions on `unsafe`, reflection and assembly.

## Investigate

1. State the operation, workload and objective. CPU, throughput, latency, allocation rate, live heap and peak memory are different objectives. Set the smallest useful improvement and the regression guardrails before the confirmatory run.
2. Form a hypothesis: the current cost, the mechanism, an alternative explanation, and a workload likely to lose. Prefer removing work or improving the algorithm to adding pools, caches, goroutines or compiler-specific code.
3. Run the smallest experiment that separates the explanations.
4. Stop when the question is answered, the budget is spent, or reliable measurement is unavailable.

## Measure

- Define one operation and keep it unchanged across revisions. The benchmark checks its fixture and result. Measure construction, warm execution and reset separately when the lifecycle matters.
- Measure the target, a representative caller, and an opposing case. For anything reused or pooled, run a large input followed by small ones and check what memory stays reachable.
- Apply the same harness, fixtures and PGO input to both sides. Changing `b.N` to `b.Loop`, the toolchain, or `default.pgo` is a separate experiment.
- Reserve the machine: no concurrent benchmarks, builds, race tests or profilers, including those of other agents. Never take timings from race, profiling or `-N -l` builds.
- Parallel `ns/op` is not request latency. For a latency objective, measure the distribution under a stated arrival rate; a closed-loop client sends less work when the server stalls and hides the delay.
- `testing.AllocsPerRun` sets `GOMAXPROCS` to 1, so it does not certify concurrent behaviour.
- Record settings from an allowlist, not a full environment dump, which can hold credentials.

[`scripts/ab-bench.sh`](scripts/ab-bench.sh) compares one package in two existing checkouts: it builds both test binaries first, alternates the order of the sides, keeps raw output and environment, and runs `benchstat` when installed. Its header comment lists the variables to set; read the rest only if a run fails.

Grade every quantitative result:

- **Confirmatory:** a sample count declared in advance, at least 10 per side, completed, with benchstat's effect size, interval and p-value per workload. For objectives benchstat does not measure, it means the evidence the objective needs: latency distributions under the stated load, repeated peak-memory captures, or a deterministic allocation budget.
- **Screening-grade:** anything else. It can reject a candidate or justify a confirmatory run. It cannot justify acceptance or a "no regression" claim.

A non-significant result is not proof of equivalence. Do not pick the best run, drop inconvenient outliers, or add samples until significance appears. After searching many candidates, confirm the winner on fresh runs.

Accept a change when behaviour holds, the threshold is met at confirmatory grade, opposing cases stay within guardrails, and the gain justifies the complexity.

## Traps in common optimisations

- **Bounds checks:** `go test -run='^$' -gcflags='-d=ssa/check_bce/debug=1' <pkg>` lists the checks that remain, not what they cost. `b = b[:len(a)]` checks `cap(b)`, not `len(b)`, so it can expose bytes past `len(b)` instead of panicking. An early `_ = s[n-1]` moves the panic before any partial write, and panics when `n` is 0.
- **`io.Copy` fast paths:** a wrapper that embeds or delegates `WriterTo` or `ReaderFrom` bypasses its own `Read` or `Write`, so counting, limits and transforms stop applying.
- **`net.Buffers`:** `writev` is used only for the standard library's own connection types. A TLS connection, or a wrapper that embeds `net.Conn` or holds the connection in a field, gets one `Write` per piece, which can cost more than joining. A wrapper that embeds `*net.TCPConn` still gets `writev`, so its own `Write` is bypassed.
- **Append-style functions:** benchmark a reused `dst` and a nil `dst`. Whether an exported API takes caller storage is decided with `jacoelho:programming-go-api-design`.
- **Pools and caches:** require a measured allocation or retention problem, a full reset, no alias surviving `Put`, and a policy for oversized objects. A cap per object does not bound the pool.
- **`unsafe`:** requires exhausted safer candidates, a material measured gain, and a written lifetime and aliasing argument. A benchmark cannot establish memory safety.
- **Layout changes:** without hardware counters, report "layout hypothesis with measured effect", not "fewer cache misses".

## Report

Lead with the decision or the remaining uncertainty. For each finding give the location, mechanism, workload, trade-offs and disposition, and separate measured results from hypotheses. For each number give absolute baseline and candidate values, sample count, uncertainty, grade, commands and raw output path. Include rejected and inconclusive experiments, checks not run, and the limits of the claim: a microbenchmark win is not a production claim.
