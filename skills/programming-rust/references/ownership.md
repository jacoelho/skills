# Ownership and cloning

## Choosing owned or borrowed

Borrow for read-only, call-scoped access; own when the value is stored, returned, mutated in size, or moved across a thread, task or channel boundary.

| Read-only parameter | Instead of | Owned storage or return |
| --- | --- | --- |
| `&str` | `&String`, `String` | `String` |
| `&[T]` | `&Vec<T>`, `Vec<T>` | `Vec<T>` |
| `&Path` | `&PathBuf`, `PathBuf` | `PathBuf` |
| `Option<&T>` via `opt.as_ref()`, `Option<&str>` via `opt.as_deref()` | `&Option<T>` | `Option<T>` |

- When a function takes ownership anyway, `impl Into<String>` lets callers pass a `&str` or move a `String` without an extra copy. For paths a function only opens or reads, `impl AsRef<Path>` accepts `&str`, `String`, `&Path` and `PathBuf`. Each generic parameter is monomorphised per caller type, so keep the body small or forward to a non-generic inner function.
- Do not take an owned value and clone it inside, or borrow and then clone internally; let the caller decide where the copy happens ([C-CALLER-CONTROL](https://rust-lang.github.io/api-guidelines/flexibility.html#c-caller-control)).
- For text or slices that are built once and then only read, `Box<str>` and `Box<[T]>` drop the spare capacity of `String` and `Vec`; `Arc<str>` and `Arc<[T]>` share them across owners or threads with one pointer indirection. `String::into_boxed_str` and `.into()` convert.

## Struct fields

Default to owned fields (`String`, `Vec<T>`, `PathBuf`). Use borrowed fields only when all four hold:

1. the struct is short-lived, such as a parser view or a per-call context;
2. the lifetime relationships are obvious at the use site;
3. borrowing avoids copies that matter, measured or on a known hot path;
4. the lifetime parameter does not spread to the types and functions that hold the struct.

Use `Cow<'a, str>` only when the API really receives sometimes-borrowed, sometimes-owned data, such as text that is usually passed through and occasionally escaped.

## Removing a clone

Classify each `.clone()`, `.to_string()` and `.to_owned()` first: an intentional ownership boundary, a workaround for a borrow conflict, an unnecessary copy, and hot or cold. Then try these in order and stop at the first clean result:

1. **Delete** the clone when the owned copy is not used as an independent value.
2. **Reorder** reads before the mutation or move that caused the borrow conflict.
3. **Borrow**: change the callee to take `&T`, `&str`, `&[T]`, `&Path` or `Option<&T>`.
4. **Move out**: `std::mem::take`, `Option::take` or `std::mem::replace` when the field is consumed or replaced anyway.
5. **`Cow`**, only when borrowed-or-owned is part of the contract.
6. **Redesign ownership**, only on a hot path where a benchmark shows the simpler steps are not enough.

Usually leave alone:

- `Arc::clone` and `Rc::clone`, which copy a pointer and bump a count, unless a profile shows the refcount traffic;
- clones of small values on cold paths;
- clones that create ownership the code needs: values moved into `thread::spawn` or a task, sent on a channel, cached, stored in a field, or passed to an API that requires `'static`.

## Clippy lints

Defaults below are as of clippy 0.1.99 (Rust 1.99).

| Lint | Catches | Default |
| --- | --- | --- |
| `clippy::ptr_arg` | `&String`, `&Vec`, `&PathBuf` and `Cow` parameters | warn (style group) |
| `clippy::redundant_clone` | a clone of a value that is dropped unused afterwards | off (nursery group) |
| `clippy::needless_pass_by_value` | a parameter taken by value but not consumed | off (pedantic group) |

Enable the two that are off for a review run with `cargo clippy -- -W clippy::redundant_clone -W clippy::needless_pass_by_value`, or persistently under `[lints.clippy]` in `Cargo.toml`. `cargo clippy --explain <lint>` describes each, including its false positives.
