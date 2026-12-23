# RLT-AVNT-001C — Lean predicate correspondence registration

## Purpose

Independently check the selected source-to-SMT correspondence results of [001B](RLT_AVNT_CORRESPONDENCE.md) using Lean's fixed-width bit-vector semantics, rather than another invocation of Z3. Preserve the distinction between a successful formal proof, correctness of the external SMT-to-Lean translation, and the original source-to-AVIR correspondence.

## Scope

Input is the exact sealed VPS archive `rlt-avnt-001b-acceptance-20261223T194707Z.tar.gz`, SHA-256 `bac8f5a5f04a8d8e239554fb176c3a9c77439cf9faa5afdf981b1c250cdacccc`. The archive must match both its aggregate manifest and the generated report artifact inventories. R1 contains 33 typed QF_BV queries, 18 unique actual/reference predicate pairs, and 10 unique independently specified reference predicates for one 32-bit input. Unsupported source has no SMT query. The seven executed but unreported successful precondition checks are included from the captured solver stream, rather than excluded because they are missing from the report ledger.

Upstream source is fixed at `e29f929c7b0a7949401f5c41cb658eefb3dd10a2`; 001B research candidate is `1a57bdf709c6200037e80688c179e5c065e5765d`. No source program, upstream tool or 001B evidence is edited.

## Specification

The [replay harness](rlt-avnt-lean-check.py) verifies the archive SHA-256, complete aggregate manifest, both report inventories and R1 pins; maps each captured invocation to its reference predicate; deduplicates exact normalized actual/reference pairs; and produces a typed Lean source file and reviewable correspondence map. It parses the exact captured assertion, not an independently reconstructed approximation of the analyzer's script. The whitelist covers the observed constants, single 32-bit variable, Boolean connectives, equality/distinctness, signed and unsigned comparisons, addition/subtraction and extraction of bit 31. Unsupported symbols, widths, terms or script commands fail closed.

| Registered check | Expected outcome |
|---|---|
| Archive and both inventories | Exact hash agreement |
| Parser/SMT envelope negative controls | 10 rejected |
| Unique predicates | 18, covering all 33 captured queries |
| Lean equivalences | 18 universal Boolean equalities, each quantified over a 32-bit input |
| Reference-translation cross-checks | 10 equalities against separately authored Lean reference expressions |
| Mutation witnesses | 3 closed Lean inequality theorems: source change at x=3, rule change at x=4, IR-only change at x=3 |
| False universal equalities | 3 separate Lean compilations rejected with counterexample diagnostics |
| Axiom audit | Every named theorem audited; no unregistered axiom or sorry admitted |

The first 18 theorems compare the translated actual assertion with the manually authored Lean reference for that particular predicate. The ten additional theorems compare translation of the registered SMT reference with those manually authored Lean expressions. Every captured query is mapped to one of the 18 proofs with its hash, case, phase and reporting status. Deduplication does not claim 33 distinct theorems. The three separate mutation witness theorems establish that the changed predicate disagrees with the baseline on a fixed input; merely failing a proof attempt would not establish this distinction.

## Limitations and trust boundary

The proof batch pins Lean 4.21.0 and uses `Std.Tactic.BVDecide`, reflexivity where possible, and kernel-reduced `decide` for closed witnesses. `bv_decide` uses SAT proof reflection, checking LRAT evidence through Lean and trusting compiled reduction via `Lean.ofReduceBool` in this toolchain. The allowed axiom inventory is explicitly limited to `propext`, `Classical.choice`, `Quot.sound`, and `Lean.ofReduceBool`; the actual inventory is retained per named theorem. See the [Lean 4.12 release notes on bv_decide](https://lean-lang.org/doc/reference/latest/find/?domain=Verso.Genre.Manual.section&name=The-Lean-Language-Reference--Release-Notes--Lean-4___12___0-_LPAR_2024-10-01_RPAR_--Library). This is complementary Lean checking, not an axiom-free, compiler-independent proof or a second Lean kernel replay.

The external Python parser and mapping to Lean are not mechanically verified. Their fixed supported subset, ten independent reference expressions, parser controls and emitted translation map permit review, but do not certify the translator. Acceptance does not prove general C++ or avntSD semantics, missing report fields, or universal correctness of the analyzer. No Z3 execution is needed in 001C.

## Validation

On a machine with the accepted archive, Python 3 and the already-installed Lean 4.21.0 toolchain:

```sh
python3 rlt-avnt-lean-check.py /path/to/sealed-001b.tar.gz /path/to/new-output \
  elan run leanprover/lean4:v4.21.0 lean
```

The output directory must not already exist. The harness emits Lean source, compiled positive module, console logs, command records, 33-row wire-to-proof map, translation map, false-equality control source and result/axiom inventory. A missing theorem, unexpected axiom, unrecognized operator, differing archive hash, positive proof failure, or missing counterexample diagnostic prevents PASS. The parser and envelope controls and helper syntax have been checked locally; full Lean compilation and sealed archive import are pending on the VPS.

## References

- [RLT-AVNT-001A evidence](RLT_AVNT_COMPONENT_EVIDENCE.md)
- [RLT-AVNT-001B correspondence](RLT_AVNT_CORRESPONDENCE.md)
- [Lean 4.21.0 BitVec definitions](https://github.com/leanprover/lean4/blob/v4.21.0/src/Init/Data/BitVec/Basic.lean)
- [Lean 4.21.0 normalization](https://github.com/leanprover/lean4/blob/v4.21.0/src/Std/Tactic/BVDecide/Normalize/BitVec.lean)
