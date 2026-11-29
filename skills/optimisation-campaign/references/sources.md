# Sources

The method follows the Algorithm Engineering cycle of design, analysis,
implementation and experimental evaluation driven by falsifiable hypotheses
(P. Sanders, "Algorithm Engineering - An Attempt at a Definition", 2009,
`https://doi.org/10.1007/978-3-642-03456-5_22`), as applied to agents by
Agentic Algorithm Engineering (`https://github.com/CHSZLab/AgenticAlgorithmEngineering`,
MIT licence). The campaign rules here are paraphrased from that project's
knowledge-base entries 036, 038, 039, 040 and 044, which report the authors' own
sessions.

A prompt for an agent optimising a Rust crate with Python bindings
(`https://gist.github.com/minimaxir/85f8919bd887fd1d7c7f539952c6dfd1`) supplied the
ban on cache reuse across benchmark iterations, the list of permitted techniques,
repository rules as a check on every change, and quick high-gain ideas first.

Property-based differential tests, mutation testing of the oracle, and the keep
rule over several objectives with the back-to-back gate are additions here.

## Not adopted

- **Running until interrupted.** Campaigns here have a budget and a convergence stop.
- **Contributing learnings to an external repository during the run.** Nothing leaves
  the machine without the user's separate approval.
- **Per-experiment PDF reports.** The ledger holds the same record.
- **A fixed speed-up target that the run must reach.** A target the code cannot
  reach rewards gaming the benchmark; the campaign stops on budget and convergence.
- **Iterating until every reviewing agent is satisfied.** It has no bound.
- **A cold-start check on every experiment.** Inputs dominated by fixed cost and
  JIT warmup fail it without fault, and it cannot tell a pool from cached results;
  the charter's techniques decide legitimacy, and the first-call guard runs only
  where they permit state.
