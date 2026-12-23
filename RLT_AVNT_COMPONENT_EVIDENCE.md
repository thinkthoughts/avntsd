# RLT-AVNT-001A — Independent arithmetic model evidence

## Purpose

Record a first complementary result for Ayoub Issa's avntSD project. His existing tests already compare C++ arithmetic conversion types against Clang. This independent test adds a GNU C++17 oracle for actual addition/subtraction values and overflow classifications across boundary operands, including mixed types.

## Scope

Component-only study of the unchanged `CppIntegerModel.java` at avntSD commit `e29f929c7b0a7949401f5c41cb658eefb3dd10a2`, Git blob `2d433ace0ed9e341eee37c3be14218f5354cb797`. Explicit x86-64-style LP64 profile with signed plain char and wchar_t. Includes 15 standard integer/character/bool types; char8_t is excluded because it is not a C++17 type. This is not a full avntSD build, Clang lowering test, SMT proof, security assessment, or proof of universal arithmetic correctness.

## Generated evidence summary

The [machine-readable report](rlt-avnt-component-report.json) records a completed run on 2026-12-23 using OpenJDK 21 and GNU g++ 14.2.0. A prior developer run also agreed; the published archive contains the final run only.

| Check | Outcome |
|---|---:|
| Ordered source-type pairs | 225 |
| Addition/subtraction boundary cases | 12,482 |
| Defined, no wrap | 9,562 |
| Signed overflow (undefined behavior; no native UB evaluated) | 1,232 |
| Unsigned wrap | 1,688 |
| Unmodified Java model vs native C++ oracle disagreements | 0 |
| Signed-overflow classification mutant disagreements | 1,232 |
| Unsigned-wrap result mutant disagreements | 1,688 |

The oracle derives the operation type from C++ `decltype`, compares its width and signedness, uses exact wider GNU integer arithmetic to establish range/overflow, and evaluates actual C++ arithmetic only when defined. The comparison includes the operation type, width, signedness, status, converted mathematical result and defined result. For signed overflow the value is intentionally excluded from the comparison because C++ gives no defined result. Inputs are generated independently from explicit source-type ranges; mutation controls modify temporary Java source copies only. All tests matched on the original component; both deliberately faulty temporary copies disagreed with the oracle.

## Replay and evidence

Replay using this research branch, on a machine with Python 3, Java 21+ (compiler module) and GNU g++:

```sh
git clone --branch rlt-avnt-001a-component https://github.com/thinkthoughts/avntsd.git
cd avntsd
python3 rlt-avnt-integer-oracle.py \
  src/main/java/com/avntsd/lang/CppIntegerModel.java \
  /tmp/rlt-avnt-component-fresh-run
```

The output directory must not already exist. The script validates the exact Git blob before compiling, generates both drivers, records per-case outputs and runs the two negative controls. It does not run untrusted project source or change upstream code.

The [raw evidence archive](rlt-avnt-component-evidence.tar.gz.b64) is base64 encoded so it can be stored through the text-only repository interface. Decode and check:

```sh
base64 -d rlt-avnt-component-evidence.tar.gz.b64 > component-replay-evidence.tar.gz
printf '%s  %s\n' 85bc415dc71ead584a83a449475c808e63e0a1284ea52deacb0a4b013bed7406 component-replay-evidence.tar.gz | sha256sum -c -
tar -tzf component-replay-evidence.tar.gz
```

The archive includes the exact component copy, generated source drivers, input case registry, both original output streams, both mutated output streams, and JSON report. Compiled binaries are intentionally not distributed. The report includes input/output hashes, commands, toolchain, time and sample mutation disagreements. This archive represents the developer component run only. The separate VPS acceptance record below describes the subsequent replay and unchanged upstream regression.

## VPS acceptance record — 23 December 2026

A separate execution on Dan Hawkley's VPS reproduced the published component output hashes on both the original environment and the corrected R1 environment. The supplied terminal transcript records successful assertions against the registered JSON report, including 12,482 cases, zero disagreements, both mutation controls detected, and exact SHA-256 agreement for `oracle.tsv` and `model.tsv`. The unchanged upstream source and the research candidate were pinned throughout.

| Check | Original | R1 |
|---|---:|---:|
| Component exit status | 0 | 0 |
| Upstream full check exit status | 1 | 0 |
| Regression plan PASS | 48 | 49 |
| Regression plan FAIL | 1 | 0 |
| TIMEOUT / NOT_RUN | 0 / 0 | 0 / 0 |

Both runs passed the native build/tests, ASan/UBSan and Valgrind stages. The sole original regression failure was `gn-ninja-build-database-export`, with the diagnostic `ERROR: ninja is required to export the compilation database`. The original RLT-created image omitted Ninja. R1 installed `ninja-build` (version 1.11.1) and reran both checks from fresh clones of the same revisions. No upstream implementation or test was changed. This is an environment setup omission, not a reproduced avntSD defect.

### Provenance and evidence boundary

- Upstream pin: `e29f929c7b0a7949401f5c41cb658eefb3dd10a2`
- Research candidate: `1f5bc99f5d36e0924c24a54ca9308b863b13c75a`
- Original image: `sha256:11255355c86d6a136c9c2b18836777ad13230d992b1ebea166f8f24347fc6630`
- R1 image: `sha256:4ac8402d61f4703782aff03448551c3aef938104548df5878bd2ef2cee568d8c`
- Sealed VPS archive: `rlt-avnt-001a-acceptance-20261223T193430Z.tar.gz`
- Archive SHA-256 reported by the VPS: `eb509546983fb91de626097c8f75d2b40785c735a930139b916f05820c763457`

The VPS sealing command checked both regression summaries, compared component output hashes to the published developer report, and verified the collected evidence SHA-256 manifest before archiving. The archive is retained on the VPS; its bytes have not been imported or independently checked in this repository. The developer-run archive linked above is a distinct artifact. This record reflects the supplied VPS transcript, not an assertion of separate RLT-RV archive import or upstream author acceptance.

**Disposition:** RLT-AVNT-001A VPS replay and upstream regression acceptance reported PASS on R1. The next research milestone is a bounded source-to-IR-to-SMT correspondence study, keeping source fidelity, solver acceptance and independent proof evidence distinct.

## References

- [Upstream contribution guide](CONTRIBUTING.md)
- [Upstream test strategy](docs/project/TEST_STRATEGY.md)
- [RLT collaboration roadmap](https://github.com/thinkthoughts/avntsd/blob/rlt-avnt-001-roadmap/RLT-AVNT-001-ROADMAP.md)
