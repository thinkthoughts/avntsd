#!/bin/sh
# RLT-AVNT-001D independent acceptance. Run as an ordinary user on a machine separate from the developer run.
# usage: rlt-avnt-001d-accept.sh RESEARCH_COMMIT NEW_WORK_DIR [001B_ARCHIVE]
# Uses the accepted 001A R1 container image, without network, for every step that runs avntSD.
# Set IMAGE=none to run directly on this host. Verdict lines come from the checks, never from this script's prose.
set -eu
RESEARCH="$1"; WORK="$2"; ARCHIVE="${3:-}"
ORIGINAL=e29f929c7b0a7949401f5c41cb658eefb3dd10a2
CANDIDATE=bf70997e3e9b2603e1a37f7ccc368dfaa12ec7a1
CANDIDATE_TREE=cce5639a0bf3ab5fa2487c11f58bf9022acd6e00
UPSTREAM_BASE=51723831c330b2b4d1d8ca600667e2aa2b88a7ec
IMAGE="${IMAGE:-sha256:4ac8402d61f4703782aff03448551c3aef938104548df5878bd2ef2cee568d8c}"
FORK=https://github.com/thinkthoughts/avntsd
case "$ARCHIVE" in ""|/*) ;; *) ARCHIVE="$PWD/$ARCHIVE" ;; esac
[ -z "$ARCHIVE" ] || [ -r "$ARCHIVE" ] || { echo "STOP: cannot read $ARCHIVE" >&2; exit 2; }
[ ! -e "$WORK" ] || { echo "STOP: $WORK already exists" >&2; exit 2; }
mkdir -p "$WORK/evidence" "$WORK/home"; WORK="$(cd "$WORK" && pwd)"; cd "$WORK"
[ "$(df -Pk . | awk 'NR==2{print $4}')" -gt 2097152 ] || { echo "STOP: less than 2 GB free" >&2; exit 2; }

git clone -q "$FORK" research; git -C research checkout -q --detach "$RESEARCH"
for n in original candidate suite; do git clone -q research "$n"; done
git -C original checkout -q --detach "$ORIGINAL"
git -C candidate checkout -q --detach "$CANDIDATE"; git -C suite checkout -q --detach "$CANDIDATE"
# Pins: candidate tree, its single parent, and its presence in the research branch.
[ "$(git -C candidate rev-parse 'HEAD^{tree}')" = "$CANDIDATE_TREE" ]
[ "$(git -C candidate rev-parse 'HEAD^@')" = "$UPSTREAM_BASE" ]
git -C research merge-base --is-ancestor "$CANDIDATE" HEAD
{ echo "research=$(git -C research rev-parse HEAD)"; echo "original=$ORIGINAL"; echo "candidate=$CANDIDATE"; echo "candidate_tree=$CANDIDATE_TREE"; echo "image=$IMAGE"; date -u +%FT%TZ; uname -srm; } > evidence/pins.txt

inside() {
  if [ "$IMAGE" = none ]; then (cd "$WORK" && "$@")
  else docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME="$WORK/home" -v "$WORK:$WORK" -w "$WORK" --entrypoint "" "$IMAGE" "$@"; fi
}
FAILED=0
step() { # name command...
  name="$1"; shift; rc=0; "$@" > "evidence/$name.log" 2>&1 || rc=$?
  echo "$rc" > "evidence/$name.rc"
  if [ "$rc" = 0 ]; then echo "PASS $name"; else echo "FAIL $name (exit $rc)"; tail -n 15 "evidence/$name.log"; FAILED=1; fi
}
step query-reporting inside python3 research/rlt-avnt-query-reporting.py --baseline original --candidate candidate \
  --harness research/rlt-avnt-correspondence.py --out evidence/query-reporting
grep -E '^(PASS|FAIL) D' evidence/query-reporting.log | cut -d' ' -f1,2 || true
step upstream-suite inside sh -c 'cd suite && sh scripts/run-all-checks.sh'
cp -R suite/build/check-report evidence/upstream-check-report
cp suite/build/validation/latest.json evidence/upstream-regression.json
grep -E 'regression-plan|native-|Summary' evidence/upstream-suite.log || true

if [ -n "$ARCHIVE" ]; then
  # Part 1: 001C again, on the unchanged sealed 001B archive.  Part 2: the candidate sends that archive's exact SMT.
  step lean-correspondence python3 research/rlt-avnt-lean-check.py "$ARCHIVE" evidence/lean elan run leanprover/lean4:v4.21.0 lean
  step lean-profile-and-smt-identity python3 - "$ARCHIVE" evidence/lean/report.json evidence/query-reporting/captured-smt.json <<'PY'
import collections, json, sys, tarfile
report = json.load(open(sys.argv[2])); profiles = collections.Counter(tuple(a) for a in report["axioms"].values())
expected = {("Classical.choice", "Lean.ofReduceBool", "Quot.sound", "propext"): 17, ("propext",): 11, (): 3}
assert report["status"] == "PASS" and profiles == expected, profiles
wire = collections.defaultdict(dict)
with tarfile.open(sys.argv[1]) as tar:
    for m in tar:
        parts = m.name.removeprefix("./").split("/")
        if m.isfile() and parts[:2] == ["r1", "evidence"] and parts[3:4] == ["wire"] and m.name.endswith(".smt2"):
            wire[parts[2]][m.name] = tar.extractfile(m).read().decode()
sealed = {case: [q[n] for n in sorted(q)] for case, q in wire.items()}
now = {case: q for case, q in json.load(open(sys.argv[3]))["candidate"].items() if q}
assert sum(map(len, sealed.values())) == 33 and sealed == now, "candidate solver input differs from the sealed 001B input"
print("31 theorems with axiom profiles 17/11/3; all 33 candidate queries byte-identical to the sealed 001B queries")
PY
else echo "NOT_RUN lean-correspondence (no 001B archive given)"; echo NOT_RUN > evidence/lean-correspondence.rc; fi

(cd evidence && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS && sha256sum -c --quiet SHA256SUMS)
SEAL="rlt-avnt-001d-acceptance-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
tar -czf "$SEAL" -C evidence .
sha256sum "$SEAL"
if [ "$FAILED" = 0 ] && [ -n "$ARCHIVE" ]; then echo "RESULT: every registered check passed"
elif [ "$FAILED" = 0 ]; then echo "RESULT: completed checks passed; Lean NOT_RUN, acceptance incomplete"
else echo "RESULT: at least one check failed; keep $WORK"; fi
exit "$FAILED"
