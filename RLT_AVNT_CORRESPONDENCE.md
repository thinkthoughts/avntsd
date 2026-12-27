# RLT-AVNT-001B — Registered source, AVIR and SMT correspondence study

## Purpose

Extend avntSD's existing typed frontend and symbolic verification tests with an independently specified, bounded correspondence experiment. A correct solver verdict alone does not prove that the formula sent to it represents the source property. We appreciate the existing inspect interface, source/IR/rule digests, explicit query phases, bounded exploration and fail-closed behavior; the harness uses those interfaces without modifying production code.

## Scope

Pinned upstream source: `e29f929c7b0a7949401f5c41cb658eefb3dd10a2`. Explicit LP64 C++17 scalar subset: one 32-bit int or unsigned int parameter, single return expressions or one conditional, arithmetic by small constants, entry preconditions and return properties. The cases and expected predicates are registered in [the harness](rlt-avnt-correspondence.py). No claim of full language correspondence, universal analyzer soundness, performance, independent kernel verification, or security certification.

## Specification

Four separately visible checks are required:

1. **Source to AVIR:** inspect the actual Clang-derived AVIR; check parameter and return types, reachable CFG paths and exact normalized operations against the registered synthetic source. Check source hash and compiler profile. For the IR-only mutation, retain the original source record and deliberately edit only the returned expression.
2. **Representation to reported obligation:** wrap the real Z3 executable transparently, preserving every SMT-LIB input, output and exit code. Compare reported query phase, path, SMT bytes and status with the actual wire record. Compare source, rule and IR digests to the bytes used. Independently replay captured scripts.
3. **Predicate correspondence:** derive a reference bit-vector predicate for each feasibility, signed-overflow and counterexample query directly from the registered source and property. Check satisfiability of the exclusive-or of the actual and reference assertions over all 2^32 possible parameter values. UNSAT means the two predicates coincide under the fixed-width model. This is stronger than agreement in the SAT/UNSAT label of each query. It is still conditional on the shared Z3 semantics.
4. **Control behavior:** source, rule and IR-only mutations that preserve the same violation verdict must produce SAT when their actual counterexample predicate is compared with the original registered predicate; they must also agree with their own independently predicted changed predicate. Record a witness for each detected correspondence change.

### Registered cases

| Case | Expected avntSD outcome | Purpose |
|---|---|---|
| signed-verified | VERIFIED | Bounded signed increment and true return contract |
| signed-violation | VIOLATION | Informative counterexample region, x in [4,8] |
| source-mutant | VIOLATION | Change increment from one to two; counterexample region expands to [3,8] |
| rule-mutant | VIOLATION | Change bound from four to five; counterexample region shrinks to [5,8] |
| ir-mutant | VIOLATION | Change only AVIR increment; detect divergence despite original source hash and unchanged verdict |
| signed-overflow | VIOLATION / CPP_UNDEFINED_BEHAVIOR | Overflow exactly at maximum signed int in the nonnegative domain |
| unsigned-wrap | VIOLATION | Unsigned successor violates strict growth at maximum unsigned int only |
| branch-verified | VERIFIED | Two distinct feasible paths and their respective obligations |
| vacuous-when | INCONCLUSIVE | Contradictory entry condition must not produce a proof |
| unsupported-division | Diagnostic rejection | Unsupported expression must not reach a successful solver result |

The registration predicts 33 real typed solver invocations across the nine analyzable cases. The division case must be rejected without a solver invocation.

### Report coverage observation

The pinned typed verifier obtains a solver result for entry precondition feasibility before populating its return-path query list. Inspection of the code suggests a *successful* WHEN feasibility query can be absent from the final report even though it was executed. The harness records any such omission separately and confirms the real query from wire evidence. This is a candidate evidence-completeness diagnostic, not a finding that an invalid theorem was accepted. Unexpected missing queries, altered bytes or statuses, unsupported envelopes, solver unknown/timeouts, and SAT equivalence mismatches are failures. An omitted successful WHEN query is explicitly counted and cannot be described as fully reported coverage.

## Limitations

The external reference predicates are independently authored but checked by Z3, the same solver used by avntSD. The scope is selected, acyclic return properties. There is no native execution of C++ test functions or source vulnerability probe. The research harness is separate from avntSD's regression plan. The unsupported case is an existing declared boundary, not a proposed vulnerability. Controls mutate only synthetic source, rule or AVIR inputs.

## Validation

Run from a clean independent pinned upstream checkout with Java 21, Clang, Z3 and Python 3 installed. Use an isolated, non-root environment without network access when executing the analyzer. Output must not exist before the run:

```sh
python3 rlt-avnt-correspondence.py /path/to/pinned-avntsd /path/to/new-evidence-directory
```

The harness preserves each command, stdout, stderr, exit code, source, rule, normalized AVIR, wire SMT, reported result, reformulated equivalent-predicate queries, mismatch witnesses, and a SHA-256 artifact inventory in the generated report. Failures are retained and subsequent cases are attempted. The registered candidate was syntax-checked and its SMT envelope/status helpers exercised. The first VPS run, R1 correction and sealed R1 acceptance are recorded below. The preceding [001A acceptance](RLT_AVNT_COMPONENT_EVIDENCE.md) provides the toolchain baseline but does not establish these additional correspondence claims.

### First VPS trial and R1 research harness correction

The first trial at research candidate `5c5430b58ab8611d8075307a49d0742729bbed19` reported 2 PASS and 8 FAIL. Seven cases stopped at the research harness's reported-path comparator. The IR mutation case then had no successful baseline AVIR to consume. The contradictory WHEN and unsupported division controls matched their expected dispositions.

Reading the pinned upstream `SymbolicVerifier.walk` reveals that it records a path element as block ID plus `@L` plus the terminator line. Our first comparator built bare block IDs. R1 constructs the line-qualified path independently from AVIR, compares the complete label (including the source line), and prints both actual and expected strings on a future mismatch. The failed-case accounting is also corrected to retain the number of captured wire files and reported query records; omission classification is restricted to fully checked cases. The first trial's aggregate of one query reflected validated cases only, not total real solver traffic.

No expected predicates, verdicts, registered mutation targets, upstream code or upstream tests were relaxed. This correction is to the research harness; it does not establish any new upstream defect or claim that all of the remaining checks will pass. Preserve the first trial's logs and run R1 in a new workspace at the same source and container pins.

### Sealed independent VPS acceptance — 23 December 2026

R1 at research candidate `1a57bdf709c6200037e80688c179e5c065e5765d` completed with exit 0 on the VPS under the previously accepted non-networked R1 container image. The upstream source remained pinned and unchanged. The supplied terminal transcript documents the following verified assertions:

| Check | Result |
|---|---:|
| Registered cases | 10/10 PASS |
| Actual typed wire queries | 33 |
| Captured query vs independently derived predicate XOR checks | 33 UNSAT |
| Same-verdict source, rule and IR-only changes detected | 3/3 SAT against original predicate |
| Query records in emitted reports | 26 |
| Successful WHEN feasibility queries not included in the report | 7 |
| Original and R1 artifact manifests | Checked |

The first trial remains preserved (2 PASS, 8 FAIL); R1 corrected the research comparator without changing upstream code or any registered mathematical expectation.

The seven successful WHEN feasibility checks were executed and their captured predicates matched the independent reference. Their absence from the emitted report is a reproduced evidence-completeness finding, designated **RLT-AVNT-001B-F01**. It does not establish an invalid VERIFIED result. A possible upstream follow-up would retain successful precondition feasibility records alongside the typed return-path query ledger and test report coverage against the real solver invocations. No product behavior change or upstream communication has been made.

**VPS evidence provenance**

- Upstream: `e29f929c7b0a7949401f5c41cb658eefb3dd10a2`
- Research: `1a57bdf709c6200037e80688c179e5c065e5765d`
- Container image: `sha256:4ac8402d61f4703782aff03448551c3aef938104548df5878bd2ef2cee568d8c`
- VPS archive: `rlt-avnt-001b-acceptance-20261223T194707Z.tar.gz`
- Reported archive SHA-256: `bac8f5a5f04a8d8e239554fb176c3a9c77439cf9faa5afdf981b1c250cdacccc`

The archive remains on the VPS. The supplied sealing transcript verifies both generated report inventories and a new aggregate SHA-256 manifest, including the 33 equivalence checks and three mutation witnesses. The archive bytes have not been imported here; this is the reported VPS acceptance, not an independent archive-import or author acceptance claim.

**Disposition:** RLT-AVNT-001B R1 PASS for the registered bounded study, with the separately reported F01 gap. The next proposed milestone is to translate the exact captured formula predicates into an independently checked Lean representation, treating SMT-to-Lean translation correspondence and proof acceptance as separate obligations. Z3 agreement alone does not certify that translation or the general analyzer.

## References

- [IR format](docs/reference/IR_FORMAT.md)
- [Rule language](docs/reference/RULE_LANGUAGE.md)
- [Test strategy](docs/project/TEST_STRATEGY.md)
- [Contribution guide](CONTRIBUTING.md)
- [RLT research roadmap](https://github.com/thinkthoughts/avntsd/blob/rlt-avnt-001-roadmap/RLT-AVNT-001-ROADMAP.md)

## Public evidence addendum — 2026-12-27

The original sealed archive is now available in the fork's [RLT-AVNT-001 evidence v1 release](https://github.com/thinkthoughts/avntsd/releases/tag/rlt-avnt-001-evidence-v1). This supersedes the earlier availability statement without changing the historical acceptance results or the original sealed bytes.

- [Download rlt-avnt-001b-acceptance-20261223T194707Z.tar.gz](https://github.com/thinkthoughts/avntsd/releases/download/rlt-avnt-001-evidence-v1/rlt-avnt-001b-acceptance-20261223T194707Z.tar.gz)
- SHA-256: `bac8f5a5f04a8d8e239554fb176c3a9c77439cf9faa5afdf981b1c250cdacccc`
- [Release checksums](https://github.com/thinkthoughts/avntsd/releases/download/rlt-avnt-001-evidence-v1/SHA256SUMS)

Dan Hawkley's VPS publication transcript reports `PUBLIC ASSETS VERIFIED`: anonymous downloads matched both original archive digests and all internal manifests. This establishes public availability and byte integrity, not a new execution or blanket verification of the analyzer.
