# RLT-AVNT-001D-R3 — Independent acceptance record

Date: 2026-12-27. Disposition: **PASS for the registered query-reporting study**, based on Dan Hawkley's supplied independent VPS execution and sealing transcripts. The reviewer inspected the developer evidence and code before replay; this record does not claim a separate archive import of the 001D final seal.

## Identity and deviations

- Original finding baseline: `e29f929c7b0a7949401f5c41cb658eefb3dd10a2`.
- Upstream implementation baseline: `51723831c330b2b4d1d8ca600667e2aa2b88a7ec`.
- Implementation candidate: `bf70997e3e9b2603e1a37f7ccc368dfaa12ec7a1`.
- Research/acceptance harness: `787a66b9c3e014b78dd6cc803239d9c0ef27a384`.
- The initial VPS attempt was blocked by disk space; R1 was blocked by the unavailable original Docker image; R2 was blocked by a truncated base-image digest. No product verdict is inferred from these attempts.
- R3 resolved the Ubuntu 24.04 base digest `sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09` and installed the original package list. New image: `sha256:90b19a2d111004f2e5553254f57cd72ab77861d34527e14877ea3e72737c6283`. Package revisions may differ from the earlier image; this is not an exact image reproduction.
- The acceptance wrapper restored the earlier runtime restrictions: no network, all capabilities dropped, no new privileges, 6 GiB memory, 4 CPUs and 512 PIDs. Candidate, registered controls and mathematical references were unchanged.

## Recorded results

| Check | Result |
|---|---|
| Query-reporting stage | PASS |
| Registered D1–D11 controls | 11/11 PASS |
| Correspondence | 10/10 PASS |
| Captured/reported queries | 33/33 after fix, 33/26 before |
| Solver input | Byte-identical |
| Other result fields | Unchanged under registered comparison |
| Upstream check suite | 19 PASS, 0 FAIL, 0 skipped/incomplete |
| Regression plan | 49 PASS, 0 FAIL, 0 TIMEOUT, 0 NOT_RUN |
| Native build/tests, ASan/UBSan, Valgrind | PASS |
| Lean correspondence and axiom-profile/SMT identity | PASS |

The final runner line was `RESULT: every registered check passed`. The 001C replay checks 31 theorems, with axiom profiles 17/11/3 and byte identity of all 33 candidate solver inputs with the sealed 001B inputs. The SMT-to-Lean translator is not mechanically verified. Maven verify was not run in the recorded developer environment; no new Maven acceptance result is asserted.

## Seals

- `rlt-avnt-001d-acceptance-20261227T170627Z.tar.gz`: `d713e8335a10dc1fce04ea283175df4b3072d9199af1b7e1efe009218259dd44`
- `rlt-avnt-001d-r3-final.tar.gz`: `166e49e40a24cd6f430f29c4250f49c10c520ddc4adddf4718c658a5651fd465`

The final seal includes the acceptance archive, R3 environment evidence and hardened wrapper. It is retained on the VPS; it has not been published or independently downloaded. Earlier failed attempts are retained separately.

## Public evidence requested by Ayoub

[Release: RLT-AVNT-001 independent verification evidence](https://github.com/thinkthoughts/avntsd/releases/tag/rlt-avnt-001-evidence-v1)

| Archive | SHA-256 |
|---|---|
| [001B](https://github.com/thinkthoughts/avntsd/releases/download/rlt-avnt-001-evidence-v1/rlt-avnt-001b-acceptance-20261223T194707Z.tar.gz) | `bac8f5a5f04a8d8e239554fb176c3a9c77439cf9faa5afdf981b1c250cdacccc` |
| [001C](https://github.com/thinkthoughts/avntsd/releases/download/rlt-avnt-001-evidence-v1/rlt-avnt-001c-acceptance-20261223T195603Z.tar.gz) | `8682d15fd2872feb7de4295cc729fa12ca178d65fbda7989d8eb39a4cbe4c5c9` |

The VPS publication transcript reports successful anonymous downloads, matching sealed digests and internal manifests.

## Contribution scope

One focused upstream contribution is recommended, encompassing successful and undecided WHEN queries and early-return/late-encoding-rejection ledger retention. Verdicts and solver inputs remain unchanged in the registered study; no general analyzer soundness or performance claim is made. Timing and status compatibility questions are deferred to the maintainer. The upstream-ready code commit excludes RLT research files; upstream submission remains subject to Dan's approval.

## Upstream merge addendum — 2026-12-27

GitHub confirms [PR #10](https://github.com/ayoubissa344-ship-it/avntsd/pull/10) was merged at 18:09:23 UTC on December 27, 2026. Merge commit: [`9a22e8f8a13d3cb603d5ff8df49e361b7b964c5d`](https://github.com/ayoubissa344-ship-it/avntsd/commit/9a22e8f8a13d3cb603d5ff8df49e361b7b964c5d). The GitHub commit comparison from accepted candidate `bf70997e3e9b2603e1a37f7ccc368dfaa12ec7a1` to the merge commit lists zero changed files. This records upstream incorporation and file-level comparison, not an independent post-merge execution. The prior R3 acceptance and seals remain unchanged; exact merged-revision replay is pending.
