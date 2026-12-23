# RLT-AVNT-001 — Collaborative Research Roadmap

**Status:** Proposed collaboration · 23 December 2026  
**Starting point:** avntSD 3.2.4 as described in the README at [e29f929](https://github.com/ayoubissa344-ship-it/avntsd/commit/e29f929c7b0a7949401f5c41cb658eefb3dd10a2).  
**Upstream:** [Ayoub Issa / avntSD](https://github.com/ayoubissa344-ship-it/avntsd)  
**Research partner proposing this work:** [Reading Level Test (RLT) / Dan Hawkley](https://rlt-fro.now) · [RLT-RV](https://github.com/thinkthoughts/rlt-rv) · [RLT kernel](https://github.com/thinkthoughts/rlt)

## Appreciation and invitation

Ayoub, congratulations on avntSD 3.2.4. We appreciate the independent software engineering effort behind this project and would welcome an opportunity to develop complementary verification research with you. We take the project's documented architecture and stated capability boundaries as the starting point for collaboration, not as claims that need to be defended before we can work together.

Several aspects of your work stand out:

- **Semantics before verdicts.** The Clang AST, typed AVIR, control-flow graph, abstract heap, and fixed-width SMT model give us an unusually useful sequence of representations in which to study correspondence.
- **Explicit limits.** Your distinction between supported source semantics, bounded exploration, unsupported constructs, and inconclusive outcomes is much more useful for research than a single security score.
- **Invariants as research objects.** The separation of candidate loop invariants from discharged initiation, preservation, and exit obligations creates a natural bridge to independently checked mathematics.
- **Evidence-oriented engineering.** Structured JSON and SARIF reports, counterexample evidence, source provenance, manifest contracts, and reproducible packaging are foundations for reciprocal verification.
- **Test discipline.** The [test strategy](docs/project/TEST_STRATEGY.md) separates unit, domain, frontend, integration, differential, metamorphic, regression, and negative evidence, and explicitly distinguishes a test's assertions from broader accuracy claims.
- **Engineering extensibility.** Documented frontend and solver interfaces, optional native acceleration, and explicit execution boundaries suggest useful avenues for experimentation without replacing avntSD's core.

These observations are based on the repository documentation and describe what impresses us about the design. RLT has not yet run the suite, inspected every implementation path, or independently certified the release. The intention is to build on the project, crediting its author, rather than duplicate it or require Ayoub to adopt RLT.

## Shared research question

Can an independently replayable record connect an intended program property to the actual source, the semantic representation used by the analyzer, the solver proposition, and the resulting verification evidence?

RLT's four-layer distinction offers a complementary way to organize that question:

| RLT layer | avntSD application |
|---|---|
| Convention | C17/C++17 subset, LP64 target, integer and memory semantics, assumptions and verification rules |
| Written expression | Source, property specification, Clang AST and normalized AVIR, with identifiable transformations |
| Proved relationship | The precise SMT obligation and its bounded conclusion; selected relationships may also receive Lean proofs |
| Physical record | Pinned source and tool versions, command, machine/resource details, results, logs, hashes and replay |

A solver result establishes only the exact obligation under its declared semantics. Agreement across solvers does not by itself establish source-to-obligation correspondence. An artifact digest identifies bytes; it does not establish the truth of a claim.

## Proposed pilot sequence

All milestones below are prospective and can be revised together. No dates, implementation commitments, or endorsement are attributed to Ayoub.

| Milestone | Joint objective | Proposed deliverable / acceptance condition |
|---|---|---|
| **001A — Shared baseline** | Reproduce the documented workflow at a mutually agreed immutable revision; record JDK, Clang, Z3, platform, capabilities and selected test results. | A scoped replay archive with commands, logs, exit codes, skipped/incomplete stages and hashes; discrepancies retained rather than averaged away. |
| **001B — Semantic correspondence** | Trace a small set of supported scalar C/C++ examples from source through typed AVIR and SMT, recording target semantics, assumptions, property, path bounds and expected outcome. | A source-to-obligation map, positive and negative controls, and documented treatment of unsupported input. Each case has an independently derived expected result. |
| **001C — Complementary formal verification** | Co-design a narrow Lean formalization of selected fixed-width arithmetic or loop obligations with explicit preconditions; explore a second solver or existing external-engine interface where meaningful. | Kernel-checked proof(s) of precisely mapped claims, plus counterexamples or limitations for failed correspondence. Solver agreement, Lean acceptance and source correspondence reported separately. |
| **001D — Reciprocal replay** | Explore a small RLT-RV adapter for avntSD evidence through its existing reporting interfaces, with an isolated RLT-SDK replay option. | Independently produced archives imported and reconciled against pinned claims, inputs and checks. Failures, uncertainty, unsupported semantics and timeouts cannot become PASS. No native execution of untrusted source without external isolation. |
| **001E — Joint publication (optional)** | Review findings together, identify upstream-ready improvements and choose what to publish. | A scoped report distinguishing baseline reproduction, independently checked claims, open gaps, and any accepted corrections; author review and attribution before representing this as joint work. |

### Suggested first cases

Start with intentionally small, synthetic, non-security-sensitive examples in the project's declared supported subset:

1. Fixed-width integer operations and signed/unsigned conversions, with explicit overflow preconditions.
2. Simple acyclic conditionals with a known valid property and a deliberately invalid counterpart.
3. A canonical loop candidate, separating its proposed invariant from initiation, preservation and exit obligations.
4. A small local object/member alias example, distinguishing a precise represented effect from an explicitly unknown effect.
5. An unsupported construct or intentionally incomplete run, confirming uncertainty remains visible in its machine-readable report and strict exit policy.

The initial study is about correspondence and evidence behavior, not vulnerability-discovery rates, completeness over C++, or claims of security certification. Any real vulnerability information would be handled privately through upstream's [security policy](SECURITY.md) before public disclosure.

## How we propose to work together

- **Ayoub / avntSD:** if interested, suggest the most representative supported examples, desired research priorities, expected semantics, and preferred integration interfaces. Continue to own upstream architecture and release decisions.
- **RLT:** supply a separate, reproducible evidence harness, independently authored controls, selected formalizations and reconciliation records; report both successful and unresolved checks.
- **Together (by agreement):** select the initial scope and acceptance criteria, review correspondence and limitations, and decide whether results merit an upstream issue, pull request, or research publication.

Keep implementation and evidence on dedicated fork branches. Preserve upstream credit and MIT licensing; prefer small upstream-compatible contributions over a competing product. Avoid modifying avntSD behavior merely to make an RLT acceptance run pass.

## Questions for Ayoub

1. Which of the current avntSD capabilities would you most like an independent research partner to help extend or substantiate?
2. Is fixed-width arithmetic, canonical loop verification, or another supported domain the most useful first correspondence study?
3. Is there a preferred immutable 3.2.4 release revision, toolchain, or small reference fixture you would recommend?
4. Would a separate proof/evidence adapter using existing artifacts and interfaces be useful, and how would you prefer to exchange results?

We welcome feedback on this roadmap. It is an invitation to collaboration, not an audit verdict, certification, or statement that any proposed work is already completed.
