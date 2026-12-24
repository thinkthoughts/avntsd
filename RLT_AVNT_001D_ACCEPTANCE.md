# RLT-AVNT-001D — Evidence publication and independent acceptance

## Purpose

Give exact commands for publishing the sealed 001B and 001C archives and for accepting the 001D candidate independently of its developer run.

## Scope

Part 1 runs on the VPS that holds the archives. Part 2 runs on the VPS or another reviewer machine. Neither part changes upstream, the fork's `main` or the sealed archives.

## Part 1: publish the sealed archives

Fetch the tool at the research commit under review:

```sh
git clone -b rlt-avnt-001d-query-reporting https://github.com/thinkthoughts/avntsd.git ~/rlt-avnt-001d-tools
cd ~/rlt-avnt-001d-tools
```

1. Review. This checks both archive digests and every internal manifest, then lists possible disclosures.

   ```sh
   python3 rlt-avnt-evidence-release.py review /home/dan
   ```

   A `BLOCKER` stops publication. Each `REVIEW` value needs a person's decision. Home paths and tool licence text are expected; an address, hostname or email may be unwanted. Pattern matching can miss sensitive content, so also read the logs once.

2. Stage the unchanged archives with `SHA256SUMS` and `README-evidence.md`.

   ```sh
   python3 rlt-avnt-evidence-release.py stage /home/dan ~/rlt-avnt-001-evidence-v1
   ```

3. Publish, once cleared, from a machine where `gh auth status` succeeds. This makes the files public.

   ```sh
   cd ~/rlt-avnt-001-evidence-v1
   gh release create rlt-avnt-001-evidence-v1 --repo thinkthoughts/avntsd \
     --target 4386c69d48ea58233860e4ac339f6112dee64c02 --latest=false \
     --title "RLT-AVNT-001 evidence v1 (001B, 001C)" --notes-file README-evidence.md \
     rlt-avnt-001b-acceptance-20261223T194707Z.tar.gz \
     rlt-avnt-001c-acceptance-20261223T195603Z.tar.gz README-evidence.md SHA256SUMS
   ```

4. Download anonymously and reproduce the digests.

   ```sh
   cd ~/rlt-avnt-001d-tools
   python3 rlt-avnt-evidence-release.py public \
     https://github.com/thinkthoughts/avntsd/releases/download/rlt-avnt-001-evidence-v1 \
     ~/rlt-avnt-001-public-check
   ```

Publication is complete when step 4 prints `PUBLIC ASSETS VERIFIED`. The 001B and 001C acceptance records receive their download links after that.

If redaction is needed, keep the originals, build derived archives under new names ending in `-public-redacted`, give them their own digests, and list every removed item beside the original digest.

## Part 2: accept the candidate

Run as an ordinary user with Docker access. Replace `RESEARCH_COMMIT` with the full commit under review.

```sh
sh ~/rlt-avnt-001d-tools/rlt-avnt-001d-accept.sh RESEARCH_COMMIT ~/rlt-avnt-001d-acceptance \
  /home/dan/rlt-avnt-001b-acceptance-20261223T194707Z.tar.gz
```

The script clones from GitHub, checks the candidate commit, tree and parent, and runs avntSD in the accepted 001A container image without network. Lean runs on the host through the installed toolchain. It needs 2 GB of free space and seals its own archive.

| Required line | Meaning |
|---|---|
| `PASS query-reporting`, `PASS D1` to `PASS D11` | Registered ledger checks and controls |
| `PASS upstream-suite` | All upstream stages, native build, ASan/UBSan and Valgrind |
| `PASS lean-correspondence` | 001C repeated on the sealed 001B archive |
| `PASS lean-profile-and-smt-identity` | Axiom profiles 17, 11 and 3; candidate queries identical to the sealed queries |
| `RESULT: every registered check passed` | Nothing failed or was skipped |

### Reviewer checks beyond the script

The script reuses the developer's runner, so a pass shows reproduction. For independent acceptance, a reviewer should also:

1. Read the candidate diff: `git diff 51723831c330b2b4d1d8ca600667e2aa2b88a7ec bf70997e3e9b2603e1a37f7ccc368dfaa12ec7a1`.
2. Confirm that registration `2df832a` holds the same expected values as the final runner: `git diff 2df832a HEAD -- rlt-avnt-query-reporting.py`.
3. Count one case by hand from `evidence/query-reporting/correspondence/candidate`, comparing `wire/*.smt2` with `verify.stdout`.
4. Decide whether classes S3 and S4 belong in the same upstream change as F01.

## Limitations

A matching archive digest identifies bytes. A successful import shows that a file can be read. Neither is verification of the claims inside. The container image must already be present on the VPS under its recorded identifier. `IMAGE=none` runs on the host instead and should be reported as a different environment. The 001C SMT-to-Lean translator has not been mechanically verified.

## Validation

`sh -n rlt-avnt-001d-accept.sh` checks syntax. The developer dry run used `IMAGE=none` without the archive, so the container and Lean steps are first exercised on the VPS.

## References

- [Registration and results](RLT_AVNT_QUERY_REPORTING.md)
- [Upstream pull request draft](RLT_AVNT_UPSTREAM_PR_DRAFT.md)
