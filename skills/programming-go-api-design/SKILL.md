---
name: programming-go-api-design
description: Design, review or evolve Go APIs that other packages depend on, including package boundaries, exported signatures, constructors, options, interfaces, errors, ownership, streaming, compatibility, and the JSON encoding of exported types. Use when a change adds or alters an exported identifier or a serialised type, or when judging whether a change breaks callers. Not for internal helpers, simplification (jacoelho:programming-simplicity) or speed (jacoelho:programming-go-performance).
---

# Go API Design

Applies to exported and cross-package surfaces, and to the JSON encoding of exported types, for a new API, a review of an existing one, or a change to one. Scale the work to the surface: a small addition needs one caller example, a short contract and a focused check.

Challenge a proposed API with evidence, including one the user proposed. "No API change justified" is a valid outcome. A review changes no repository files unless changes are requested; put its probes in a scratch copy.

## Design

1. **Establish the constraints.** Read the callers, tests and `go.mod`. Use only APIs available in the module's Go version, and do not raise that version, add dependencies or install a toolchain to make an example compile. For an existing API, separate behaviour that is promised from behaviour that is accidental or unknown, and state which compatibility must hold.
2. **Write the callers before the internals.** From an importing package, write the ordinary task, one composition or extension, and one failure or lifecycle path. Include imports, error handling, cleanup and conversions, so the example shows the API's full cost.
3. **Choose the smallest boundary that serves those callers.** Where there is a real trade-off, compare the candidates on the same caller examples, and include keeping the current API when changing one. Defer what can be added later without breaking callers.
4. **Write the contract as doc comments.** Settle what applies, and state what is deliberately unspecified:
   - zero, nil and empty values, defaults, and whether an explicit zero differs from unset
   - ownership, aliasing and how long results stay valid, choosing between owned results, borrowed views, caller-supplied storage and explicit cloning
   - state after a failure, partial output, and which errors callers can inspect
   - who closes resources, what cancellation can stop, and which calls may run concurrently

   A long explanation of exceptions is a sign to change the design.
5. **Probe the design** with the checks below that match its risks, and revise it where one fails.
6. **Compile the caller examples** from an external test package. A stub proves the shape, not the behaviour, so turn the contract into tests once the implementation exists. When cost decides between designs, measure it with `jacoelho:programming-go-performance`.

## Probes

- **Composition:** does a policy set on the outer call, such as strict validation or a work limit, still hold inside a custom handler or nested call? Copying a budget into each nested call resets it.
- **Configuration:** which setting wins between defaults, caller options and nested overrides? Run a sibling call afterwards to show that an override did not leak.
- **Completion:** does the call consume the whole input or one item? Try trailing data, a second value and truncated input. On a stream that stays open, EOF may never arrive.
- **Entry points:** do the bytes, reader and reusable forms agree on the same input, apart from documented differences?
- **Ownership:** keep a result, then advance or reset its producer. Derive two values from one base that has spare slice capacity, change one, and check the other.
- **Caller mistakes:** what happens after a skipped final error check, a missed close, a reused builder or an early exit from iteration? Prefer a signature that prevents the mistake, then a runtime check, then documentation.
- **Wire format:** for any change to a serialised type, its tags, its marshalers or the JSON package, compare the encoded bytes of zero, nil, empty and populated values before and after, and decode output written by the old code with the new. Moving to `encoding/json/v2` changes output: nil slices and maps become `[]` and `{}`, byte arrays become base64, HTML characters are not escaped, map order varies without `json.Deterministic(true)`, and `omitempty` keeps zero numbers and `false` (`omitzero` drops them). Decoding matches names case-sensitively and rejects duplicate names and invalid UTF-8. `time.Duration` is an error without a custom marshaler or v1's `FormatDurationAsNano(true)`. Where clients depend on the current behaviour, stay on v1 or pass v1's `DefaultOptionsV1()` to v2.
- **Compatibility:** compile existing caller code unchanged, including function values, interface satisfaction, struct literals, embedding and comparisons. Adding a variadic parameter keeps calls compiling but breaks assignment to a function type. Check changed defaults, ordering, error identity and nil versus empty separately, because the compiler cannot.

## Report

Lead with the decision and the caller example. Then give the signatures with their contracts, the rejected alternative when one mattered, the compatibility effect, the commands run with their results, and what remains unverified.

For a review, give each finding the symbol and location, a concrete caller scenario, the contract it breaks or the burden it adds, the smallest correction, and whether the evidence was compiled, tested, documented or inferred. Missing documentation is a contract gap, not a runtime defect. Order findings by their effect on callers, and leave out matters of taste.
