#!/usr/bin/env python3
"""RLT-AVNT-001D: query-ledger completeness checks for one baseline and one candidate checkout.

usage: rlt-avnt-query-reporting.py --baseline DIR --candidate DIR --harness FILE --out NEW_DIR

--harness is the unmodified 001B harness (rlt-avnt-correspondence.py); its digest is checked. The only
registered amendment is that its PIN constant is replaced, in memory, by the commit under test.
Expectations below were registered before the implementation. Exit 0 only if every check passes.
"""
import argparse, copy, hashlib, importlib.util, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS_SHA256 = "1fcb3dce9f4c46f2ad3770d79b1b5b67791c93d2ed15bab15dae13e802c0ea2c"
ORIGINAL = "e29f929c7b0a7949401f5c41cb658eefb3dd10a2"
VERIFIER = "src/main/java/com/avntsd/symbolic/SymbolicVerifier.java"
CONTRACT = "src/test/java/com/avntsd/contracts/extension/ExtensionPointsContract.java"

W, P, O, C, E = ("WHEN_FEASIBILITY", "PATH_FEASIBILITY", "SIGNED_OVERFLOW", "PROPERTY_COUNTEREXAMPLE", "ENTRY_PROPERTY")
# id: (verdict, phases of every query the solver receives, ledger length on the original implementation)
PROBE = {
    "typed-verified": ("VERIFIED", [W, P, O, C], 3),
    "typed-no-when": ("VERIFIED", [P, O, C], 3),
    "typed-when-unsat": ("INCONCLUSIVE", [W], 1),
    "typed-when-unknown": ("INCONCLUSIVE", [W], 0),
    "typed-when-timeout": ("INCONCLUSIVE", [W], 0),
    "typed-when-unavailable": ("INCONCLUSIVE", [W], 0),
    "typed-when-error": ("INCONCLUSIVE", [W], 0),
    "typed-when-non-parameter": ("INCONCLUSIVE", [], 0),
    "typed-when-may-overflow": ("INCONCLUSIVE", [], 0),
    "typed-property-violation": ("VIOLATION", [W, P, O, C], 3),
    "typed-signed-overflow": ("VIOLATION", [W, P, O], 2),
    "typed-path-infeasible": ("INCONCLUSIVE", [W, P], 1),
    "typed-path-timeout": ("INCONCLUSIVE", [W, P], 1),
    "typed-overflow-unknown": ("INCONCLUSIVE", [W, P, O], 2),
    "typed-property-unknown": ("INCONCLUSIVE", [W, P, O, C], 3),
    "typed-two-returns": ("VERIFIED", [W, P, O, C, P, O, C], 6),
    "typed-two-returns-first-violates": ("VIOLATION", [W, P, O, C], 3),
    "typed-two-returns-second-overflows": ("VIOLATION", [W, P, O, C, P, O], 5),
    "typed-entry-verified": ("VERIFIED", [W, E], 1),
    "typed-entry-violation": ("VIOLATION", [W, E], 1),
    "typed-entry-timeout": ("INCONCLUSIVE", [W, E], 1),
    "typed-entry-no-when": ("VERIFIED", [E], 1),
    "typed-entry-unencodable": ("INCONCLUSIVE", [W], 0),
    "typed-no-return-path": ("INCONCLUSIVE", [W], 0),
    "typed-unencodable-property": ("INCONCLUSIVE", [W, P, O], 0),
    "typed-unencodable-second-path": ("INCONCLUSIVE", [W, P, O, C], 0),
    "typed-unencodable-no-when": ("INCONCLUSIVE", [P, O], 0),
    "untyped-verified": ("VERIFIED", [W, P, C], 3),
    "untyped-violation": ("VIOLATION", [W, P, C], 3),
    "untyped-when-unsat": ("INCONCLUSIVE", [W], 1),
    "untyped-when-timeout": ("INCONCLUSIVE", [W], 1),
    "untyped-entry-verified": ("VERIFIED", [W, E], 2),
    "untyped-entry-non-parameter": ("INCONCLUSIVE", [W], 0),
    "untyped-no-return-path": ("INCONCLUSIVE", [W], 0),
}
EXAMPLES = [("examples/symbolic-baseline", None), ("examples/integer-semantics", None),
            ("examples/semantic", "examples/semantic/pointer.rule"),
            ("examples/semantic", "examples/semantic/typed-calls.rule")]


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(path, value): Path(path).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
def need(ok, message):
    if not ok: raise AssertionError(message)


def run(cmd, log, cwd, env=None, timeout=600):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, capture_output=True, timeout=timeout)
    log.parent.mkdir(parents=True, exist_ok=True)
    Path(f"{log}.command.json").write_text(json.dumps([str(c) for c in cmd]) + "\n")
    Path(f"{log}.stdout").write_bytes(r.stdout); Path(f"{log}.stderr").write_bytes(r.stderr)
    Path(f"{log}.rc").write_text(f"{r.returncode}\n")
    return r


def compare(received, ledger):
    """Ordered, exact comparison of captured (smt, status) pairs with reported ones; returns differences."""
    a = [(q["smt"], q["status"].upper()) for q in received]; b = [(q["smt"], q["status"].upper()) for q in ledger]
    problems = []
    if len(a) != len(b): problems.append(f"captured {len(a)} != reported {len(b)}")
    for x in set(a) | set(b):
        if a.count(x) > b.count(x): problems.append("missing record")
        if b.count(x) > a.count(x): problems.append("duplicate, altered or invented record")
    if not problems and a != b: problems.append("order differs")
    return problems


def run_harness(harness, pin, root, out):
    """Child process entry: load the unmodified harness and override only PIN."""
    spec = importlib.util.spec_from_file_location("rlt001b", harness)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    module.PIN = pin; sys.argv = [str(harness), str(root), str(out)]
    raise SystemExit(module.main())


def correspondence(out, name):
    """Strict ledger check over one 001B evidence directory, independent of the harness's own tolerance."""
    base = out / "correspondence" / name
    report = json.loads((base / "report.json").read_text())
    captured = reported = missing_when = 0; problems = []; wire = {}; xor = mutants = 0
    for case in report["results"]:
        d = base / case["id"]; registered = json.loads((d / "registered.json").read_text())
        got = []
        for f in sorted((d / "wire").glob("*.smt2")):
            answers = [l for l in f.with_suffix(".out").read_text().split() if l in ("sat", "unsat", "unknown")]
            got.append(dict(smt=f.read_text(), status=answers[0]))
        findings = []
        try: findings = json.loads((d / "verify.stdout").read_text()).get("findings", [])
        except ValueError: pass
        ledger = [q for f in findings for q in f["solverQueries"]]
        captured += len(got); reported += len(ledger); wire[case["id"]] = [q["smt"] for q in got]
        for p in compare(got, ledger): problems.append(f"{case['id']}: {p}")
        phases = [q["phase"] for q in registered.get("queries", [])]
        if [q["phase"] for q in ledger] != phases: problems.append(f"{case['id']}: phases {[q['phase'] for q in ledger]}")
        for q in ledger:
            if q["phase"] == W and q["path"] != "entry": problems.append(f"{case['id']}: WHEN path {q['path']}")
        if phases[:1] == [W] and W not in [q["phase"] for q in ledger]: missing_when += 1
        xor += sum(c["equivalence"] == "unsat" for c in case["checks"])
        mutants += sum(c.get("against_original") == "sat" for c in case["checks"])
    return dict(summary=report["summary"], captured=captured, reported=reported, missing_when=missing_when,
                xor_unsat=xor, mutants_detected=mutants, problems=problems), wire


def probe(root, out, name, classes=None):
    d = out / "probe" / name; (d / "classes").mkdir(parents=True)
    cp = classes or root / "build/classes"
    r = run(["javac", "-cp", cp, "-d", d / "classes", HERE / "rlt-avnt-query-ledger-probe.java"], d / "compile", root)
    need(r.returncode == 0, "probe compilation failed")
    r = run(["java", "-cp", f"{cp}:{d/'classes'}", "RltAvntQueryLedgerProbe"], d / "run", root)
    need(r.returncode == 0, "probe run failed")
    return {row["id"]: row for row in map(json.loads, r.stdout.decode().splitlines())}


def probe_problems(rows):
    problems = [] if set(rows) == set(PROBE) else ["case set differs"]
    for cid, (verdict, phases, _) in PROBE.items():
        r = rows[cid]
        if r["result"]["status"] != verdict: problems.append(f"{cid}: verdict {r['result']['status']}")
        if r["unusedAnswers"] or len(r["received"]) != len(phases): problems.append(f"{cid}: solver received {len(r['received'])}")
        for p in compare(r["received"], r["ledger"]): problems.append(f"{cid}: {p}")
        if [q["phase"] for q in r["ledger"]] != phases: problems.append(f"{cid}: phases {[q['phase'] for q in r['ledger']]}")
        if any(q["phase"] == W and q["path"] != "entry" for q in r["ledger"]): problems.append(f"{cid}: WHEN path")
    return problems


def ledger_controls(rows):
    """Damage a correct ledger in five ways; each must be reported by compare()."""
    good = rows["typed-verified"]["received"]; result = {"undamaged": compare(good, good)}
    for name, change in {
        "omitted": lambda x: x.pop(0), "duplicated": lambda x: x.insert(0, dict(x[0])),
        "altered-smt": lambda x: x[0].update(smt=x[0]["smt"] + " "),
        "altered-status": lambda x: x[0].update(status="UNSAT"),
        "reordered": lambda x: x.insert(0, x.pop()),
    }.items():
        bad = copy.deepcopy(good); change(bad); result[name] = compare(good, bad)
    return result


def contract(root, out, name, classes, source):
    d = out / "contract" / name; (d / "classes").mkdir(parents=True)
    r = run(["javac", "-cp", classes, "-d", d / "classes", source], d / "compile", root)
    need(r.returncode == 0, "contract compilation failed")
    return run(["java", "-ea", "-cp", f"{classes}:{d/'classes'}", "com.avntsd.contracts.extension.ExtensionPointsContract"], d / "run", root)


def implementation_controls(root, out):
    """Reintroduce three reporting faults into a copy of the candidate verifier."""
    text = (root / VERIFIER).read_text(); typed = text.index("private static Result verifyTyped(")
    hits = list(re.finditer(r'\w+\.add\(new SolverQuery\("WHEN_FEASIBILITY",[^;]*\);', text[typed:]))
    need(len(hits) == 1, f"expected one typed WHEN ledger statement, found {len(hits)}")
    m = hits[0]; s = m.group(0); start, end = typed + m.start(), typed + m.end(); result = {}
    for name, new in {"omitted": "", "duplicated": s + " " + s, "altered": re.sub(r"(\w+)\)\);$", r'\1 + " "));', s)}.items():
        need(new != s, "mutation had no effect")
        d = out / "implementation-controls" / name; classes = d / "classes"
        shutil.copytree(root / "build/classes", classes)
        src = d / "SymbolicVerifier.java"; src.write_text(text[:start] + new + text[end:])
        r = run(["javac", "-cp", classes, "-d", classes, src], d / "compile", root); need(r.returncode == 0, "mutant compilation failed")
        found = probe_problems(probe(root, out, "mutant-" + name, classes))
        c = contract(root, out, "mutant-" + name, classes, root / CONTRACT)
        result[name] = dict(probe_problems=len(found), first=found[:1], upstream_contract_rc=c.returncode)
    return result


def cli_differential(base, cand, out):
    """Same inputs through both command lines; only solverQueries may differ, and only by restored records."""
    d = out / "cli"; d.mkdir(); solvers = {"z3": shutil.which("z3")}
    for mode, body in {"unknown": "echo unknown", "timeout": "sleep 5"}.items():
        f = d / f"z3-{mode}"; solvers[mode] = f; f.write_text(f'#!/bin/sh\n[ "${{1:-}}" = -version ] && {{ echo test; exit 0; }}\ncat >/dev/null\n{body}\n'); f.chmod(0o755)
    problems = []; restored = 0; runs = 0; findings = 0
    def clean(text): return re.sub(r'(timeMs=|"solverTimeMs"\s*:\s*)\d+', r"\g<1>0", text)
    def canonical_ir(text, work):
        """Check each reported AVIR digest against the file used, then replace it by an order-independent one."""
        for p in sorted(work.rglob("*.avir.json")):
            text = text.replace(sha(p), hashlib.sha256(json.dumps(json.loads(p.read_text()), sort_keys=True).encode()).hexdigest() + ":canonical")
        need(not re.search(r'"irSha256"\s*:\s*"[0-9a-f]{64}"', text), "reported AVIR digest does not match the AVIR file used")
        return text
    def strip(v):
        if isinstance(v, dict): return {k: strip(x) for k, x in v.items() if k != "solverQueries"}
        return [strip(x) for x in v] if isinstance(v, list) else v
    def ledgers(v, acc):
        if isinstance(v, dict):
            for k, x in v.items(): acc.append(x) if k == "solverQueries" else ledgers(x, acc)
        elif isinstance(v, list):
            for x in v: ledgers(x, acc)
        return acc
    for index, (example, rule) in enumerate(EXAMPLES):
        for mode, solver in solvers.items():
            added = []
            for fmt in ("json", "sarif", "text"):
                texts = {}
                for name, root in (("baseline", base), ("candidate", cand)):
                    work = d / "input"; shutil.rmtree(work, ignore_errors=True); shutil.copytree(base / example, work)
                    cmd = [root / "bin/avntsd", "verify", work, "--solver", solver, "--timeout-ms", "300" if mode == "timeout" else "5000", "--format", fmt, "--strict"]
                    if rule: cmd += ["--rules", work / Path(rule).name]
                    r = run(cmd, d / f"{index}-{mode}-{fmt}-{name}", base); runs += 1
                    texts[name] = (r.returncode, canonical_ir(clean(r.stdout.decode()), work), clean(r.stderr.decode()))
                label = f"{example} {rule or ''} {mode} {fmt}"; (rc0, a, e0), (rc1, b, e1) = texts["baseline"], texts["candidate"]
                if rc0 != rc1 or e0 != e1: problems.append(f"{label}: exit or stderr differs ({rc0}, {rc1})")
                if fmt == "text":
                    for q in added: b = b.replace(f"  QUERY {q['phase']} [{q['status']}] path={q['path']}\n    SMT: {q['smt']}\n", "", 1)
                    if a != b: problems.append(f"{label}: text differs beyond restored queries")
                    continue
                ja, jb = json.loads(a), json.loads(b)
                if strip(ja) != strip(jb): problems.append(f"{label}: fields other than solverQueries differ")
                la, lb = ledgers(ja, []), ledgers(jb, [])
                if len(la) != len(lb): problems.append(f"{label}: ledger count differs")
                for x, y in zip(la, lb):
                    extra = y[:len(y) - len(x)]
                    # Restored records precede surviving ones; without survivors any phase may be restored.
                    if y[len(extra):] != x or (x and [q["phase"] for q in extra] not in ([], [W])): problems.append(f"{label}: unexpected ledger change")
                    if fmt == "json": added += extra
                if fmt == "json": findings += len(ja["findings"])
            restored += len(added)
    return dict(runs=runs, findings=findings, restored_records=restored, problems=problems)


def main():
    if sys.argv[1:2] == ["--child-harness"]: return run_harness(*map(str, sys.argv[2:6]))
    ap = argparse.ArgumentParser()
    for a in ("baseline", "candidate", "harness", "out"): ap.add_argument("--" + a, required=True, type=lambda p: Path(p).resolve())
    a = ap.parse_args(); a.out.mkdir(parents=True); checks = []
    def check(cid, ok, detail):
        checks.append(dict(id=cid, status="PASS" if ok else "FAIL", detail=detail)); print("PASS" if ok else "FAIL", cid, json.dumps(detail)[:400], flush=True)
    def git(root, *args): return subprocess.check_output(["git", "-C", root, *args], text=True).strip()
    need(sha(a.harness) == HARNESS_SHA256, "001B harness digest mismatch"); pins = {}
    for name in ("baseline", "candidate"):
        root = getattr(a, name); need(not git(root, "status", "--porcelain"), f"{name} checkout is not clean")
        pins[name] = dict(commit=git(root, "rev-parse", "HEAD"), tree=git(root, "rev-parse", "HEAD^{tree}"), src_main=git(root, "rev-parse", "HEAD:src/main"))
    need(pins["baseline"]["commit"] == ORIGINAL, "baseline must be the original pin")
    wires = {}
    for name in ("baseline", "candidate"):
        r = run([sys.executable, __file__, "--child-harness", a.harness, pins[name]["commit"], getattr(a, name), a.out / "correspondence" / name], a.out / "logs" / f"harness-{name}", a.out)
        s, wires[name] = correspondence(a.out, name); s["harness_rc"] = r.returncode; good = r.returncode == 0 and s["summary"] == {"PASS": 10} and s["captured"] == 33 and s["xor_unsat"] == 33 and s["mutants_detected"] == 3
        if name == "baseline": check("D1-original-F01-reproduced", good and s["reported"] == 26 and s["missing_when"] == 7, s)
        else:
            check("D2-corrected-correspondence-10-of-10", good, s)
            check("D3-captured-33-reported-33-exact", s["reported"] == 33 and s["missing_when"] == 0 and not s["problems"], dict(captured=s["captured"], reported=s["reported"], problems=s["problems"]))
    check("D4-solver-input-byte-identical", wires["baseline"] == wires["candidate"], dict(queries=sum(map(len, wires["candidate"].values()))))
    dump(a.out / "captured-smt.json", wires)
    rows = {n: probe(getattr(a, n), a.out, n) for n in ("baseline", "candidate")}
    wrong = {c: len(rows["baseline"][c]["ledger"]) for c in PROBE if len(rows["baseline"][c]["ledger"]) != PROBE[c][2]}
    check("D5-original-return-path-gaps-as-registered", not wrong, dict(cases=len(PROBE), incomplete=sum(len(v[1]) != v[2] for v in PROBE.values()), unexpected=wrong))
    p = probe_problems(rows["candidate"]); check("D6-corrected-return-paths-complete", not p, dict(cases=len(PROBE), problems=p))
    diff = [c for c in PROBE if rows["baseline"][c]["result"] != rows["candidate"][c]["result"] or rows["baseline"][c]["received"] != rows["candidate"][c]["received"]]
    check("D7-all-other-result-fields-unchanged", not diff, dict(differing=diff))
    lc = ledger_controls(rows["candidate"]); check("D8-damaged-ledgers-detected", not lc.pop("undamaged") and all(lc.values()), lc)
    ic = implementation_controls(a.candidate, a.out); check("D9-faulty-implementations-detected", all(v["probe_problems"] and v["upstream_contract_rc"] for v in ic.values()), ic)
    old = contract(a.baseline, a.out, "original", a.baseline / "build/classes", a.candidate / CONTRACT)
    new = contract(a.candidate, a.out, "candidate", a.candidate / "build/classes", a.candidate / CONTRACT)
    check("D10-regression-test-fails-before-passes-after", old.returncode != 0 and new.returncode == 0, dict(original_rc=old.returncode, original_error=[l for l in old.stderr.decode().splitlines() if not l.startswith("Picked up")][:2], candidate_rc=new.returncode))
    c = cli_differential(a.baseline, a.candidate, a.out); check("D11-cli-json-sarif-text-differential", not c["problems"] and c["findings"] > 0, c)
    ok = all(x["status"] == "PASS" for x in checks)
    dump(a.out / "report.json", dict(schema="rlt-avnt-001d-report/1", status="PASS" if ok else "FAIL", pins=pins, harness_sha256=HARNESS_SHA256, runner_sha256=sha(__file__),
         probe_sha256=sha(HERE / "rlt-avnt-query-ledger-probe.java"), checks=checks,
         scope="Developer checks. Predicate equivalence uses the same Z3 that avntSD calls. Lean, the upstream regression plan and native stages are separate."))
    print("OVERALL", "PASS" if ok else "FAIL"); return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
