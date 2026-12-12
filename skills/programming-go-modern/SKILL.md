---
name: programming-go-modern
description: Writes and reviews Go 1.27 with the language features and standard-library APIs it adds, and applies the `go fix` modernizers safely. Use when writing or reviewing Go code, modernising idioms, or choosing between an old and a new API, such as `encoding/json` and `encoding/json/v2`, a third-party UUID library and `uuid`, or `errors.As` and `errors.AsType`. Not for exported API design (jacoelho:programming-go-api-design) or performance (jacoelho:programming-go-performance).
argument-hint: "[package pattern | file]"
---

# Modern Go

Target Go 1.27: write `go 1.27` in a new `go.mod`, and use any feature up to 1.27. When an existing application module declares an older version, raise it to 1.27 as its own change before using newer features. A library's `go` line is the minimum its consumers must run, so keep it unless asked to raise it, and use only features up to it. `go fix` and the compiler gate features on the `go` line, not on the installed toolchain.

## Apply the mechanical rewrites with `go fix`

`go fix` runs the modernizers, among them `any`, `minmax`, `rangeint`, `forvar`, `stringscut`, `stringscutprefix`, `stringsseq`, `slicescontains`, `slicessort`, `slicesbackward`, `mapsloop`, `atomictypes`, `embedlit`, `testingcontext`, `waitgroupgo`, `omitzero`, `newexpr`, `errorsastype` and `reflecttypefor`. `go tool fix help` lists them all, and `go tool fix help <name>` explains one.

1. Preview with `go fix -diff <packages>`. It exits non-zero when the diff is not empty.
2. Limit it to the packages the task touches. Modernising untouched code inside a feature change is churn; do it as its own change when asked.
3. Review the diff against the next section before applying. Select analyzers with `-NAME`, or exclude one with `-NAME=false`.
4. Apply with `go fix <packages>`, then build and run the tests.

## Decide what the tools leave to you

- **JSON output changes.** `omitzero` omits the zero value, or what `IsZero()` reports, so an empty non-nil slice is still written; v1 `omitempty` omits empty slices and maps but never a struct, so a zero `time.Time` is still written. Use `omitzero` for struct-typed fields such as `time.Time`, and keep `omitempty` where an empty collection must be omitted or clients depend on the current output.
- **`encoding/json/v2` for new wire formats.** v1 is now implemented on v2 with its behaviour preserved, and needs no migration. v2 differs where clients notice: it writes nil slices and maps as `[]` and `{}` instead of `null`, matches member names case-sensitively, and rejects duplicate names and invalid UTF-8. Use v2 when the format is new; keep v1 where existing clients depend on its output. Stream with `MarshalWrite` and `UnmarshalRead`, and implement `MarshalerTo` and `UnmarshalerFrom` against `encoding/json/jsontext` for custom encodings.
- **`SplitSeq` and `FieldsSeq`** fit a single range over the parts. Keep `Split` when the result is indexed, measured with `len`, or used twice.
- **Range over an int** with `for i := range n`. Over a slice, `for i := range s` is the idiom, not `range len(s)`.
- **Loop variables** are per-iteration, so `v := v` copies are dead code.
- **`time` channels** are always unbuffered and their timers are collected without `Stop`, so `time.Tick` is safe. Use `time.NewTicker` only when the code must stop or reset the ticker.
- **`b.Loop`** runs the benchmark function once per measurement instead of once per `b.N` probe, excludes setup before the loop from timing, and keeps the loop body's results alive. `go fix` does not rewrite `b.N` loops; do it by hand when editing a benchmark.
- **`t.Context`** is cancelled just before cleanup functions run, so a cleanup that needs a live context must create its own.
- **HTTP/1 `Response.Body.Close`** drains unread content up to a limit so the connection can be reused. Drop manual `io.Copy(io.Discard, resp.Body)` before `Close` unless the body may exceed that limit.
- **Generic methods** may declare their own type parameters, but an interface method cannot, and a generic method cannot satisfy one. Use them for transformations on a concrete type, such as `func (b Box[T]) Map[U any](f func(T) U) Box[U]`, not to shape an interface.

## Recent features

These are the features most likely to be missing from what you already know. Check a symbol with `go doc <pkg>.<Symbol>`.

| Version | Feature |
|---|---|
| 1.23 | range over functions and the `iter` package; `maps.Keys`, `maps.Values`, `slices.Collect`, `slices.Sorted`, `slices.Backward`; `unique.Make` |
| 1.24 | generic type aliases; `os.Root` for directory-confined file access; `weak.Pointer`; `runtime.AddCleanup` in place of `runtime.SetFinalizer`; `crypto/rand.Text`; `t.Context`, `b.Loop`; `strings.SplitSeq`, `strings.FieldsSeq` and their `bytes` forms; the `omitzero` tag option |
| 1.25 | `testing/synctest.Test` for tests of time and concurrency with a fake clock; `sync.WaitGroup.Go` |
| 1.26 | `new(expr)`, as in `new(30)` for an `*int`; `errors.AsType[T](err)` in place of `errors.As` with a target variable; `slog.NewMultiHandler`; `reflect.Type.Fields`, `Methods`, `Ins`, `Outs` and `reflect.Value.Fields`, `Methods` as iterators; `T.ArtifactDir` for test output files; `bytes.Buffer.Peek` |
| 1.27 | generic methods; promoted fields as struct literal keys, as in `Outer{A: 1}` for a field of an embedded struct; `encoding/json/v2` and `encoding/json/jsontext`; the `uuid` package (`uuid.New`, `NewV4`, `NewV7`, `Parse`) in place of third-party UUID libraries; `strings.CutLast`, `bytes.CutLast`; `httptest.NewTestServer`, an in-memory server for use inside `synctest.Test`; `synctest.Sleep`; `math/rand/v2` `(*Rand).N`; `url.URL.Clone`, `url.Values.Clone`; `hash/maphash.Hasher`; `big.Int.Divide` with a rounding mode; the `goroutineleak` profile in `runtime/pprof` and `/debug/pprof/goroutineleak` |
