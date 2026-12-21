# Profiling

Behaviour that is easy to get wrong, checked against the Go 1.27.5 source and its vendored pprof. For a profile from another release, the Go version in the profiled binary decides (`go version -m`), not the local toolchain.

## Capture

- Keep the exact profiled binary and its source for `-list` and `-disasm`; a rebuild is not a substitute. Record sampling rates, completed work, effective `GOMAXPROCS` and CPU quota.
- Importing `net/http/pprof` registers handlers on `http.DefaultServeMux`, and `cmdline` exposes `os.Args`. Give the public server its own mux, and bind the debug server to loopback or an authorised tunnel.
- `allocs` is cumulative since process start; `allocs?seconds=N` gives an interval. `heap?seconds=N&gc=1` ignores `gc`, so for post-GC retention take separate `heap?gc=1` snapshots.
- Block and mutex profiles are empty until the application calls `runtime.SetBlockProfileRate` or `SetMutexProfileFraction`. An empty profile proves nothing until you have checked that.
- A CPU profile of a test binary includes setup and calibration outside the timed region. Capture CPU, memory at `-test.memprofilerate=1`, block, mutex and trace in separate runs.
- `trace.FlightRecorder` suits rare latency incidents: call `WriteTo` on a slow request, with a cooldown. Only one `WriteTo` runs at a time, and `MaxBytes` is a hint, not a bound.

## What the values mean

- **CPU** excludes waiting. Stacks are capped at 64 frames, and `GODEBUG=profstackdepth` does not raise that. `runtime/pprof.lostProfileEvent` means samples were dropped, not application work.
- **Heap and allocs** carry the same four axes. Stacks show where memory was allocated, not what retains it. `runtime.gcAssistAlloc` under `mallocgc` is GC work charged to the allocating goroutine.
- **Block** records a wait when it completes, so an operation still blocked is absent; use a goroutine dump. It does not cover network or file I/O; use a trace.
- **Mutex** charges contention to the `Unlock` that ends the critical section.
- Heap, block and mutex values are already scaled for sampling. Do not multiply them by the rate.
- **goroutineleak** (Go 1.27) finds goroutines blocked on channels, `select` or `sync` primitives that nothing live can reach. A primitive still reachable from a global hides the leak, so an empty result is not proof. Each capture runs a special GC, so do not poll it. `debug=2` dumps all goroutines, leaked or not.

A jump across an upgrade is not by itself a regression: Go 1.22 changed how mutex delay is counted, Go 1.23 deepened non-CPU stacks from 32 to 128 frames, Go 1.25 moved runtime-lock mutex stacks to the end of the critical section, and Go 1.26 made Green Tea the default GC.

## Labels

Only CPU, goroutine and goroutineleak profiles carry labels. Goroutines started inside `pprof.Do` inherit them; an existing worker does not get them by receiving the context. `Do` restores the labels of its input context, not the goroutine's previous ones, so a worker running jobs under per-job contexts must reset them:

```go
func runJob(workerCtx, jobCtx context.Context, kind string, work func(context.Context)) {
	defer pprof.SetGoroutineLabels(workerCtx)
	pprof.Do(jobCtx, pprof.Labels("job", kind), work)
}
```

Keep label values bounded and free of secrets: they appear in traceback headers by default when the main module's `go` line is 1.27 or later (`GODEBUG=tracebacklabels=0` turns this off).

## Reading with `go tool pprof`

- `-focus`, `-ignore`, `-list` and `-peek` take unanchored regexps. `-focus` and `-ignore` also match file and binary paths. Write the package dot as `[.]`, as in `'internal/parser[.]Decode'`.
- `-ignore=runtime` discards every application sample that passes through the runtime. Use `-hide` to tidy a view.
- Focused views keep the whole profile as denominator unless `-relative_percentages` is set. Say which one a figure uses.
- `-tagfocus='op=^(decode|encode)$'` matches the value of one key, and comma-separated parts are ORed. Without a key, parts match `key:value` and are ANDed.
- A missing node does not mean zero work. Use `-trim=false`, or confirm the path with `-peek` or `-traces`.
- `-mean` divides by the first sample axis whatever `-sample_index` is. On a heap profile that is `alloc_objects`, so `-mean -sample_index=inuse_space` is not average live object size.
- For CPU per request, use `-divide_by=<requests> -unit=us`. The result includes background CPU.
- `go tool trace -pprof=net|sync|syscall|sched trace.out` extracts blocking profiles from a trace, but loses event order.

## Comparing profiles

- Two captures of one process: `-base=earlier later`. Independent runs: `-diff_base=baseline candidate`, whose percentages are of the baseline total.
- Read direction from the signed `flat` and `cum` values; the percentages are absolute. Keep negative rows, because they are improvements.
- `-normalize` scales the candidate's total to the baseline's before any filter runs. It does not normalise per request or per cohort, so compute those yourself.
- Merges and diffs add up `Duration`, so take rates from each original capture.
- A merge is a sum, so longer captures dominate. Use equal windows, including for PGO input.
