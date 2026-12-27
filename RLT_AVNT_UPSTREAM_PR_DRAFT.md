# RLT-AVNT-001D — Upstream pull request draft

## Upstream merge addendum — 2026-12-27

GitHub confirms [PR #10](https://github.com/ayoubissa344-ship-it/avntsd/pull/10) was merged at 18:09:23 UTC on December 27, 2026. Merge commit: [`9a22e8f8a13d3cb603d5ff8df49e361b7b964c5d`](https://github.com/ayoubissa344-ship-it/avntsd/commit/9a22e8f8a13d3cb603d5ff8df49e361b7b964c5d). The GitHub commit comparison from accepted candidate `bf70997e3e9b2603e1a37f7ccc368dfaa12ec7a1` to the merge commit lists zero changed files. This records upstream incorporation and file-level comparison, not an independent post-merge execution. The prior R3 acceptance and seals remain unchanged; exact merged-revision replay is pending.

## Original draft purpose (historical)

Hold the proposed pull request text for Ayoub Issa's review. The pull request stays unopened until Dan approves the independently verified candidate.

## Scope

Source: commit `bf70997e3e9b2603e1a37f7ccc368dfaa12ec7a1`, one commit on upstream `main` at `51723831c330b2b4d1d8ca600667e2aa2b88a7ec`. Research files stay in the fork. If upstream advances, rebase and repeat the checks.

After approval, create the branch with:

```sh
git push origin bf70997e3e9b2603e1a37f7ccc368dfaa12ec7a1:refs/heads/fix/complete-solver-query-ledger
```

## Title

`fix(symbolic): report every solver query in the verification ledger`

## Body

```markdown
## Summary

Ayoub, thank you for reviewing the RLT-AVNT-001 results and for inviting this follow-up. avntSD's phase tags, exact SMT records and `SolverBackend` interface made it possible to compare the reported queries with the ones actually sent.

`SYMBOLIC_VERIFICATION.md` says that each query is tagged with its phase, including precondition feasibility. On the Clang-typed path, a satisfiable `WHEN` query ran but was not added to `solverQueries`. In our ten registered cases, 33 queries ran and 26 were reported. The seven others were successful `WHEN` checks (RLT-AVNT-001B-F01).

This is a reporting-completeness issue. All 33 predicates matched independently written references, and we found no incorrect verdict.

**Change:** `verifyTyped` creates the ledger before its first query, records the `WHEN` query when it runs, and passes the ledger to every return. The same gap is closed for:

- typed `AT: entry` rules, and functions with no analyzable return path;
- undecided `WHEN` answers (`UNKNOWN`, `TIMEOUT`, `UNAVAILABLE`, `ERROR`), which the untyped path already records;
- a late encoding rejection, which dropped every earlier query;
- two untyped early returns.

In the registered differential study, verdicts, classifications, SMT text, solver calls, paths, locations and other result fields were unchanged. JSON and SARIF keep their structure; `solverQueries` can contain more entries.

## Evidence

- [x] `python3 scripts/validate-manifests.py`, `validate-documentation.py`, `validate-source-comments.py` pass
- [x] `python3 scripts/run-regression.py` run: 49 of 49 stages pass, with Z3 and Clang present. ASan/UBSan and Valgrind stages of `run-all-checks.sh` also pass
- [ ] Performance claims include before/after numbers and a differential test (no performance claim)
- [x] `CHANGELOG.md` updated

`ExtensionPointsContract` now checks 11 kinds of return with a scripted backend and requires the ledger to equal the queries received. It needs neither Z3 nor Clang. It fails on the current `main` and passes with this change:

    sh scripts/test-extension-points.sh

Independent VPS replay (001D-R3) passed all 11 registered controls, all 19 upstream check groups (49 regression-plan steps), and the Lean correspondence replay. The candidate reported all 33 captured queries; the solver inputs matched the sealed 001B inputs byte for byte. The Docker image was rebuilt from the recorded Ubuntu base because the original image was unavailable; the environment change is documented. This is bounded verification evidence, not a general soundness or performance claim.

- [Public 001B and 001C evidence archives](https://github.com/thinkthoughts/avntsd/releases/tag/rlt-avnt-001-evidence-v1) (anonymous downloads, sealed digests and internal manifests verified).
- [001D-R3 acceptance record](https://github.com/thinkthoughts/avntsd/blob/986a840e196b3607fa1e74cd65b76ae5ead84083/RLT_AVNT_001D_ACCEPTANCE_R3.md).
- [Registered research and replay material](https://github.com/thinkthoughts/avntsd/tree/rlt-avnt-001d-query-reporting).

Claude assisted implementation and developer testing; ChatGPT separately reviewed the candidate and evidence. Dan Hawkley executed the independent VPS acceptance with pinned tools. The checks, not AI assertions, supply the reported results.

`mvn verify` was not run locally; Maven CI remains a separate check.

## Notes for reviewers

- The typed path still leaves `WHEN` time out of `solverTimeMs`, while the untyped path includes it. We left that alone because it would change a reported value. Would you like it aligned?
- After a late encoding rejection, `solverStatus` stays `NOT_RUN` although the ledger now shows the earlier queries. We kept the existing value for compatibility.
- If you prefer a smaller change limited to satisfiable `WHEN` queries, we can split out the undecided and late-rejection cases.
```

## References

- [Registration and results](RLT_AVNT_QUERY_REPORTING.md)
- [Acceptance procedure](RLT_AVNT_001D_ACCEPTANCE.md)
