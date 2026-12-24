# RLT-AVNT-001D — Query reporting completeness

## Purpose

Register finding RLT-AVNT-001B-F01, its cause, the expected behavior and the acceptance criteria before any implementation change. The work builds on Ayoub Issa's avntSD: its explicit query phases, exact SMT records and replaceable solver interface are what make this gap measurable and the correction small.

## Scope

Covers the `solverQueries` ledger returned by `SymbolicVerifier` and emitted by `verify`. F01 concerns evidence completeness. No incorrect verdict has been established. Verdicts, classifications, SMT text, solver calls, path identities, source locations and report fields stay as they are.

## Baselines

| Role | Commit | `src/main` relationship |
|---|---|---|
| Original finding baseline | `e29f929c7b0a7949401f5c41cb658eefb3dd10a2` | Reference |
| Implementation baseline (upstream `main` on 24 December 2026) | `51723831c330b2b4d1d8ca600667e2aa2b88a7ec` | Same `src`, `tests` and `scripts` trees |

Upstream advanced by six commits that change continuous integration, Maven packaging and the README. F01 is therefore still present at the implementation baseline.

## Finding and cause

001B captured 33 typed solver invocations while the reports listed 26. The seven others were successful `WHEN` feasibility queries whose predicates matched their independent references.

In the unchanged `verifyTyped`, the `WHEN` query runs before the ledger list is created, and its record is written only when the answer is `UNSAT`. A `SAT` answer continues without a record. Reading the other return paths and driving them with a scripted solver shows the same loss elsewhere:

| Class | Return path on the original implementation | Lost records |
|---|---|---|
| S1 | Typed return property, `WHEN` satisfiable (F01 as captured) | `WHEN` |
| S2 | Typed `AT: entry`; typed with no analyzable return path; untyped `AT: entry` naming a non-parameter; untyped with no analyzable return path; each after a satisfiable `WHEN` | `WHEN` |
| S3 | Typed `WHEN` answered `UNKNOWN`, `TIMEOUT`, `UNAVAILABLE` or `ERROR` | `WHEN` |
| S4 | Typed encoding rejected after queries already ran | Whole ledger, including `WHEN` |

S1 and S2 are successful `WHEN` queries. S4 also contains them. S3 is an adjacent gap in the same ledger: the untyped path already records undecided `WHEN` answers. All four are in scope because one shared ledger covers them. S3 and S4 extend the literal wording of F01, and a reviewer may ask for them to be separated.

## Expected behavior

1. Each query passed to the solver by one verification yields one ledger record with its phase, path, status and exact text, in execution order.
2. A `WHEN` record has path `entry`, matching the existing `UNSAT` and untyped records.
3. A return before any solver call keeps an empty ledger.
4. Every other result field keeps its value, including `solverStatus`, `solverTimeMs`, `solverVersion` and `smtQuery`.

Item 4 leaves one existing difference in place: the typed path excludes `WHEN` time from `solverTimeMs`, while the untyped path includes it. It is noted for upstream and left unchanged here.

## Acceptance criteria

The [runner](rlt-avnt-query-reporting.py) holds the expected phases and original ledger lengths for 34 scripted return paths, issued by the [probe](rlt-avnt-query-ledger-probe.java).

| Check | Criterion |
|---|---|
| D1 | Original: 33 captured, 26 reported, seven `WHEN` records absent; 10/10, 33 predicate equivalences, three mutations detected |
| D2 | Candidate: 10/10 cases, 33 predicate equivalences, three mutations detected |
| D3 | Candidate: 33 captured, 33 reported, exact ordered text and status agreement, no missing or duplicate record |
| D4 | Solver input byte-identical between original and candidate |
| D5 | Original scripted return paths show exactly the registered gaps |
| D6 | Candidate reports every received query on all 34 return paths |
| D7 | All result fields other than the ledger equal on all 34 return paths |
| D8 | Omitted, duplicated, altered-text, altered-status and reordered ledgers detected |
| D9 | Candidate copies that omit, duplicate or alter the typed `WHEN` record are detected by the probe and by the upstream regression test |
| D10 | Upstream regression test fails on the original and passes on the candidate |
| D11 | JSON, SARIF and text output and exit status agree on upstream examples with real, unknown and timed-out solvers, apart from restored records |
| U1 | All registered upstream regression stages pass |
| U2 | Native build, ASan/UBSan and Valgrind pass where supported |
| L1 | 001C Lean relationships reconfirmed on the 001C pins |

The 34 paths include a satisfiable `WHEN`, an unsatisfiable `WHEN`, undecided `WHEN` answers, multiple returns, early violation, signed overflow and late encoding rejection.

## Registered amendments

- **A1.** The 001B harness checks for the original commit. The runner loads that file unmodified, verifies its SHA-256 `1fcb3dce9f4c46f2ad3770d79b1b5b67791c93d2ed15bab15dae13e802c0ea2c`, and replaces only its `PIN` value in memory with the commit under test. Predicates, verdicts and comparisons stay as registered in 001B.
- **A2.** The 001B harness tolerates one absent successful `WHEN` record per case. The runner adds the strict comparison of D3.

- **A3.** Added after the first developer run, which passed D1 to D10 and then stopped with an exception in D11. The runner's time normalization wrote a value that is invalid JSON. It now writes `0`. A JVM banner line is also filtered from one diagnostic. Expected values and the implementation are unchanged, and the first run is kept in the evidence package.

- **A4.** Added after the second developer run, where D11 failed. The one unexpected difference was `irSha256`. The frontend serializes AVIR map keys in an order that varies between JVM processes, so the original implementation also differs from itself; 001B recorded the same behavior. The runner now verifies each reported digest against the AVIR file that was used, then compares the decoded AVIR with sorted keys. The second run is kept.
- **A5.** The first upstream regression runs of both commits failed the same six stages because `libz3`, which upstream CI installs as `libz3-dev`, was absent from the developer environment. It was installed and both commits were run again. The first runs are kept.

- **A6.** The second upstream regression runs of both commits failed the same two native replay stages because the Clang sanitizer runtime, `libclang-rt-18-dev`, was absent. It was installed and both commits were run a third time. The second runs are kept.

Later amendments are to be appended here with their reason. Failed runs are to be kept.

## Developer results

Developer execution on 24 December 2026, x86-64 Linux, OpenJDK 21.0.13.1, Clang 18.1.3, Z3 4.8.12, GCC 13.3.0, Valgrind 3.22.0. Independent acceptance is a separate step and has yet to run.

- Candidate commit `bf70997e3e9b2603e1a37f7ccc368dfaa12ec7a1`, tree `cce5639a0bf3ab5fa2487c11f58bf9022acd6e00`. It is one commit on upstream `51723831c330b2b4d1d8ca600667e2aa2b88a7ec` and contains no research files.
- Registration commit `2df832a6ef861ef3c3cc2f1bfe5cbb7da5411ce8` precedes it.

| Check | Result |
|---|---|
| D1 to D11 | PASS on the third run, after amendments A3 and A4 |
| Captured and reported queries | Original 33 and 26; candidate 33 and 33 |
| Scripted return paths with a complete ledger | Original 10 of 34; candidate 34 of 34 |
| Command-line differential | 72 runs, 36 JSON findings, 24 restored records, no other difference |
| U1 | 49 of 49 stages PASS on the original and the candidate, on the third run, after amendments A5 and A6 |
| U2 | Native build and tests, ASan/UBSan and Valgrind PASS on both |
| L1 | NOT_RUN: Lean 4.21.0 and the sealed 001B archive were unavailable to the developer run |
| Maven `verify` | NOT_RUN: plugins were unavailable offline |

D4 shows that the candidate sends the same 33 queries as the original in this environment. The [acceptance procedure](RLT_AVNT_001D_ACCEPTANCE.md) compares them with the sealed 001B queries and repeats 001C.

## Limitations

Predicate equivalence uses the same Z3 that avntSD calls. The scripted solver tests reporting behavior and carries no semantic evidence. The counts describe the registered cases, and wider language coverage remains open. Loop, bit-vector and external-engine commands have separate reports and are outside this study. Upstream acceptance is a separate decision by its author.

## Validation

With Java 21, Clang, Z3 and Python 3, in an isolated environment:

```sh
python3 rlt-avnt-query-reporting.py --baseline /path/original --candidate /path/candidate \
  --harness rlt-avnt-correspondence.py --out /path/new-evidence
```

Both checkouts must be clean, and the output directory must be new.

## References

- [001B correspondence](RLT_AVNT_CORRESPONDENCE.md)
- [001C Lean correspondence](RLT_AVNT_LEAN_CORRESPONDENCE.md)
- [Symbolic verification](docs/specification/SYMBOLIC_VERIFICATION.md)
- [Contribution guide](CONTRIBUTING.md)
