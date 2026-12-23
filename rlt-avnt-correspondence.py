#!/usr/bin/env python3
"""RLT-AVNT-001B: pinned C++ source / AVIR / actual typed SMT correspondence.
Use with a separate clean upstream checkout; run inside an isolated environment.
No native source replay and no instrumentation of the upstream Java implementation.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from collections import Counter

PIN = "e29f929c7b0a7949401f5c41cb658eefb3dd10a2"

def require(ok, message):
    if not ok:
        raise AssertionError(message)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def write_json(p, obj):
    p.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")

def bv(n):
    return f"(_ bv{n % (1 << 32)} 32)"

def le(n):
    return f"(bvule |x| {bv(n)})"

def eq(n):
    return f"(= |x| {bv(n)})"

def both(a, b):
    return f"(and {a} {b})"

def gt(n):
    return f"(bvugt |x| {bv(n)})"

P = le(8)
MAX = (1 << 31) - 1
U_MAX = (1 << 32) - 1

# Expected predicates derived from the written source and rules, not analyzer output.
# For nonnegative x, signed and unsigned interval comparisons coincide.
def query(phase, predicate, answer, path=None):
    return dict(phase=phase, predicate=predicate, answer=answer, path=path)

def signed_cases(bound, delta):
    ref = both(P, gt(bound - delta)) if bound - delta < 8 else "false"
    return [query("WHEN_FEASIBILITY", P, "sat"),
            query("PATH_FEASIBILITY", P, "sat", 0),
            query("SIGNED_OVERFLOW", "false", "unsat", 0),
            query("PROPERTY_COUNTEREXAMPLE", ref, "unsat" if ref == "false" else "sat", 0)]

def single(id, bound, delta=1, control=None):
    return dict(id=id, source=f"int f(int x) {{ return x + {delta}; }}\n",
                when="x >= 0 && x <= 8", rule=f"result <= {bound}",
                verdict="VERIFIED" if bound >= 8+delta else "VIOLATION",
                classification="SMT_PROOF" if bound >= 8+delta else "SMT_COUNTEREXAMPLE",
                signed=True, returns=[f"x+{delta}"], queries=signed_cases(bound, delta),
                control=control)

BASE = single("signed-violation", 4)
CASES = [
    single("signed-verified", 9),
    BASE,
    single("source-mutant", 4, 2, "source"),
    single("rule-mutant", 5, 1, "rule"),
    dict(BASE, id="ir-mutant", returns=["x+2"],
         queries=signed_cases(4, 2), control="ir"),
    dict(id="signed-overflow", source="int f(int x) { return x + 1; }\n",
         when="x >= 0", rule="result > x", verdict="VIOLATION",
         classification="CPP_UNDEFINED_BEHAVIOR", signed=True, returns=["x+1"],
         queries=[query("WHEN_FEASIBILITY", le(MAX), "sat"),
                  query("PATH_FEASIBILITY", le(MAX), "sat", 0),
                  query("SIGNED_OVERFLOW", eq(MAX), "sat", 0)]),
    dict(id="unsigned-wrap", source="unsigned int f(unsigned int x) { return x + 1; }\n",
         when=None, rule="result > x", verdict="VIOLATION",
         classification="SMT_COUNTEREXAMPLE", signed=False,
         returns=["x+cast<unsignedint>(1)"],
         queries=[query("PATH_FEASIBILITY", "true", "sat", 0),
                  query("PROPERTY_COUNTEREXAMPLE", eq(U_MAX), "sat", 0)]),
    dict(id="branch-verified", source="int f(int x) { if (x < 4) { return x + 1; } return x - 1; }\n",
         when="x >= 0 && x <= 8", rule="result <= 8", verdict="VERIFIED",
         classification="SMT_PROOF", signed=True, returns=["x+1","x-1"],
         branch="x<4",
         queries=[query("WHEN_FEASIBILITY", P, "sat"),
                  query("PATH_FEASIBILITY", le(3), "sat", 0),
                  query("SIGNED_OVERFLOW", "false", "unsat", 0),
                  query("PROPERTY_COUNTEREXAMPLE", "false", "unsat", 0),
                  query("PATH_FEASIBILITY", both(P,gt(3)), "sat", 1),
                  query("SIGNED_OVERFLOW", "false", "unsat", 1),
                  query("PROPERTY_COUNTEREXAMPLE", "false", "unsat", 1)]),
    dict(id="vacuous-when", source="int f(int x) { return x + 1; }\n",
         when="x == 0 && x == 1", rule="result <= 8", verdict="INCONCLUSIVE",
         classification="INCOMPLETE_ANALYSIS", signed=True, returns=["x+1"],
         queries=[query("WHEN_FEASIBILITY", "false", "unsat")]),
]
# Unsupported division is explicitly out of the registered AVIR expression subset.
UNSUPPORTED = dict(id="unsupported-division", source="int f(int x) { return x / 2; }\n",
                   when=None, rule="result == 0")

WRAPPER = '''#!/usr/bin/env python3
import os, pathlib, subprocess, sys, time
z3=os.environ["RLT_REAL_Z3"]
if sys.argv[1:]==["-version"]:
    raise SystemExit(subprocess.call([z3,"-version"]))
if sys.argv[1:]!=["-smt2","-in"]:
    raise SystemExit("unexpected solver invocation")
directory=pathlib.Path(os.environ["RLT_WIRE"])
prefix=directory / str(time.time_ns())
inp=sys.stdin.buffer.read()
prefix.with_suffix(".smt2").write_bytes(inp)
r=subprocess.run([z3,*sys.argv[1:]],input=inp,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
prefix.with_suffix(".out").write_bytes(r.stdout)
prefix.with_suffix(".rc").write_text(str(r.returncode)+"\\n")
sys.stdout.buffer.write(r.stdout)
raise SystemExit(r.returncode)
'''

def invoke(cmd, cwd, log, env=None, timeout=90, data=None):
    p = subprocess.run([str(a) for a in cmd], cwd=cwd, input=data,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       env=env, timeout=timeout)
    log.with_suffix(".stdout").write_bytes(p.stdout)
    log.with_suffix(".stderr").write_bytes(p.stderr)
    log.with_suffix(".rc").write_text(str(p.returncode)+"\n")
    write_json(log.with_suffix(".command.json"), [str(a) for a in cmd])
    return p

def json_stdout(p):
    return json.loads(p.stdout.decode())

def status(data):
    lines = data.decode(errors="strict").splitlines()
    answers = [l.strip() for l in lines if l.strip() in {"sat","unsat","unknown"}]
    require(len(answers)==1, f"expected one solver status: {lines[:4]}")
    # Unsatisfiable scripts sometimes request a model; only that diagnostic is allowed.
    bad = [l for l in lines if l.lstrip().startswith("(error")]
    require(not bad or (answers[0]=="unsat" and all("model is not available" in l for l in bad)),
            f"unexpected solver error: {bad}")
    return answers[0]

def extract(script):
    """Whitelist the pinned typed script envelope; don't silently discard any assertions."""
    lines = [l.strip() for l in script.splitlines() if l.strip()]
    require(lines and lines[0]=="(set-logic QF_BV)", "not typed QF_BV")
    declarations = [l for l in lines if l.startswith("(declare-const ")]
    require(declarations==["(declare-const |x| (_ BitVec 32))"], f"unexpected declarations {declarations}")
    assertions = [l for l in lines if l.startswith("(assert ")]
    require(len(assertions)==1 and assertions[0].endswith(")"), "unexpected assertion count")
    for line in lines:
        require(line in declarations or line in assertions or
                line in {"(set-logic QF_BV)", "(check-sat)", "(get-model)", "(set-option :produce-models true)"} or
                re.fullmatch(r"\(set-option :timeout [0-9]+\)",line), f"unexpected SMT command {line}")
    require(lines.count("(check-sat)")==1, "unexpected check-sat count")
    # Assertion is a one-line, balanced term in this pinned encoder.
    term=assertions[0][8:-1]
    depth=0
    for c in term:
        if c=="(": depth+=1
        if c==")": depth-=1
        require(depth>=0, "unbalanced SMT expression")
    require(depth==0, "unbalanced SMT expression")
    return term

def equivalent(actual, expected, z3, out, label):
    script = ("(set-logic QF_BV)\n(set-option :timeout 5000)\n"
              "(declare-const |x| (_ BitVec 32))\n"
              f"(assert (xor {actual} {expected}))\n(check-sat)\n")
    p = out/(label+".smt2")
    p.write_text(script)
    r = invoke([z3,"-smt2","-in"],out,out/(label+"-solve"),data=script.encode(),timeout=10)
    require(r.returncode==0,"equivalence solver process failed")
    ans=status(r.stdout)
    if ans=="sat":
        witness=script.replace("(check-sat)\n","(check-sat)\n(get-value (|x|))\n")
        (out/(label+"-witness.smt2")).write_text(witness)
        w=invoke([z3,"-smt2","-in"],out,out/(label+"-witness"),data=witness.encode(),timeout=10)
        require(w.returncode==0 and status(w.stdout)=="sat","could not retrieve mismatch witness")
    return ans

def normal(expr):
    return re.sub(r"\s+","",expr)

def verify_ir(raw, case):
    m=json.loads(raw.read_text())
    require(m["build"]["standard"]=="c++17", "expected C++17 provenance")
    require("data-model=LP64" in m["build"]["targetAbi"], "not LP64 profile")
    require(len(m["functions"])==1,"expected exactly one lowered function")
    f=m["functions"][0]
    require(f["name"]=="f" and f["params"]==["x"],"function or parameter mismatch")
    for t in [f["returnType"],f["types"]["x"]]:
        require(t["kind"]=="integer" and t["bits"]==32 and t["signed"]==case["signed"],
                f"unexpected type {t}")
    blocks={b["id"]:b for b in f["blocks"]}
    paths=[]
    def walk(bid, trace, conditions, seen):
        require(bid not in seen,"unexpected cycle")
        b=blocks[bid]
        require(not b["stmts"],"unexpected lowered statements")
        t=b["term"]
        current=trace+[f"{bid}@L{t['line']}"]
        if t["kind"]=="return":
            paths.append(dict(path=" -> ".join(current),conditions=conditions,expression=normal(t["expr"])))
        elif t["kind"]=="goto":
            walk(t["target"],current,conditions,seen|{bid})
        elif t["kind"]=="branch":
            c=normal(t["cond"])
            walk(t["then"],current,conditions+[(c,True)],seen|{bid})
            walk(t["else"],current,conditions+[(c,False)],seen|{bid})
        else:
            raise AssertionError(f"unknown terminator {t}")
    walk(f["entry"],[],[],set())
    require([p["expression"] for p in paths]==case["returns"], f"unexpected returns: {paths}")
    expected_conditions=[[(case["branch"],True)],[(case["branch"],False)]] if "branch" in case else [[]]
    require([p["conditions"] for p in paths]==expected_conditions, f"unexpected CFG: {paths}")
    require(m["build"]["sourceSha256"]==digest(Path(m["source"])), "source hash mismatch")
    return paths

def setup_case(out,case):
    d=out/case["id"]
    d.mkdir()
    src=d/"source"
    src.mkdir()
    (src/"case.cpp").write_text(case["source"])
    rule=d/"case.rule"
    lines=["RULE Correspondence","FUNCTION: f","AT: return"]
    if case["when"] is not None:
        lines.append("WHEN: "+case["when"])
    lines += ["REQUIRE: "+case["rule"],"VIOLATION: CorrespondenceViolation","SEVERITY: MEDIUM"]
    rule.write_text("\n".join(lines)+"\n")
    write_json(d/"registered.json",case)
    return d,src,rule

def run_case(root,out,case,z3,wrapper,base_raw=None):
    d,src,rule=setup_case(out,case)
    wire=d/"wire";wire.mkdir()
    env=dict(os.environ,RLT_REAL_Z3=z3,RLT_WIRE=str(wire))
    cli=root/"bin/avntsd"
    target=src
    if case["id"]=="ir-mutant":
        require(base_raw and base_raw.exists(),"missing original AVIR")
        m=json.loads(base_raw.read_text())
        terms=[b["term"] for b in m["functions"][0]["blocks"] if
               b["term"]["kind"]=="return" and b["term"].get("expr")=="x + 1"]
        require(len(terms)==1,"IR mutation target not unique")
        terms[0]["expr"]="x + 2"
        target=d/"mutated.avir.json"
        write_json(target,m)
    ins=invoke([cli,"inspect",target,"--format","json"],root,d/"inspect")
    require(ins.returncode==0,"inspect failed")
    inspect=json_stdout(ins)
    require(inspect["schema"]=="avntsd-ir-inspect/1" and len(inspect["modules"])==1,"unexpected inspect output")
    ip=Path(inspect["modules"][0]["ir"])
    if not ip.is_absolute():
        ip=root/ip
    require(ip.is_file(),"missing emitted AVIR")
    archived=d/"inspected.avir.json";shutil.copyfile(ip,archived)
    paths=verify_ir(archived,case)
    p=invoke([cli,"verify",target,"--rules",rule,"--solver",wrapper,"--timeout-ms","5000",
              "--format","json","--strict"],root,d/"verify",env)
    require(p.returncode==(0 if case["verdict"]=="VERIFIED" else 1),
            f"unexpected strict exit {p.returncode}")
    report=json_stdout(p)
    require(report["schema"]=="avntsd-symbolic-report/1" and len(report["findings"])==1,"unexpected verifier report")
    f=report["findings"][0]
    require(f["status"]==case["verdict"] and f["classification"]==case["classification"] and
            f["ruleId"]=="Correspondence" and f["function"]=="f","verdict or identity mismatch")
    require(f["ruleSha256"]==digest(rule),"rule digest mismatch")
    # Separate JVM invocations can serialize map keys in a different order.
    # Compare decoded AVIR, then bind the report to the actual verification bytes.
    actual_ip=Path(f["irPath"])
    if not actual_ip.is_absolute():
        actual_ip=root/actual_ip
    require(actual_ip.is_file(),"missing actual verification AVIR")
    verified=d/"verified.avir.json"
    shutil.copyfile(actual_ip,verified)
    require(json.loads(verified.read_text())==json.loads(archived.read_text()),
            "inspect/verify normalized AVIR differs")
    require(f["irSha256"]==digest(verified),"verification AVIR digest mismatch")
    raw=json.loads(verified.read_text())
    require(f["sourceSha256"]==digest(Path(raw["source"])),"source digest mismatch")
    if case["verdict"]=="VERIFIED":
        require(f["explorationComplete"] and f["pathsChecked"]==len(paths),"incomplete purported verification")

    files=sorted(wire.glob("*.smt2"))
    require(len(files)==len(case["queries"]),f"wire query count {len(files)}")
    findings=f["solverQueries"]
    # At this pin successful WHEN feasibility can be absent from report.solverQueries.
    # Record the evidence omission explicitly, never equate it with missing wire execution.
    omitted=0
    if case["queries"][0]["phase"]=="WHEN_FEASIBILITY" and case["queries"][0]["answer"]=="sat" and len(findings)==len(files)-1:
        omitted=1
    require(len(findings)==len(files)-omitted,"unexpected report/wire coverage")
    checks=[]
    for i,(q,fp) in enumerate(zip(case["queries"],files)):
        smt=fp.read_text()
        raw_answer=status(fp.with_suffix(".out").read_bytes())
        require(raw_answer==q["answer"],f"wire verdict mismatch {q['phase']}")
        replay=invoke([z3,"-smt2","-in"],root,d/f"replay-{i}",data=smt.encode(),timeout=10)
        require(status(replay.stdout)==raw_answer,"wire replay disagrees")
        if i>=omitted:
            shown=findings[i-omitted]
            require(shown["smt"]==smt and shown["status"].lower()==raw_answer and shown["phase"]==q["phase"],
                    f"report/wire correspondence mismatch {q['phase']}")
            if q["path"] is not None:
                require(shown["path"]==paths[q["path"]]["path"],
                        f"reported path mismatch: {shown['path']!r} vs {paths[q['path']]['path']!r}")
        actual=extract(smt)
        ans=equivalent(actual,q["predicate"],z3,d,f"equiv-{i}")
        require(ans=="unsat", f"predicate correspondence failed: {q['phase']} => {ans}")
        row=dict(phase=q["phase"],wire=fp.name,wire_status=raw_answer,reported=i>=omitted,
                 equivalence=ans)
        if case.get("control") and q["phase"]=="PROPERTY_COUNTEREXAMPLE":
            against_original=equivalent(actual,BASE["queries"][-1]["predicate"],z3,d,"against-original")
            require(against_original=="sat","mutation was not detected by semantic correspondence")
            row["against_original"]=against_original
        checks.append(row)
    return dict(id=case["id"],status="PASS",verdict=f["status"],classification=f["classification"],
                wire_queries=len(files),reported_queries=len(findings),omitted_successful_when=omitted,
                checks=checks,inspected_ir_sha256=digest(archived),ir_sha256=digest(verified),source_sha256=f["sourceSha256"]),archived

def unsupported(root,out,z3,wrapper):
    d,src,rule=setup_case(out,UNSUPPORTED)
    wire=d/"wire";wire.mkdir()
    env=dict(os.environ,RLT_REAL_Z3=z3,RLT_WIRE=str(wire))
    cli=root/"bin/avntsd"
    p=invoke([cli,"inspect",src,"--format","json"],root,d/"inspect")
    ins=json_stdout(p)
    require(p.returncode!=0 and ins.get("status")=="NO_ANALYZABLE_IR" and not ins["modules"],
            "unsupported source was silently admitted")
    diag=ins.get("frontendDiagnostics",[])
    require(any(x.get("code")=="C010" for x in diag),"missing unsupported-expression diagnostic")
    v=invoke([cli,"verify",src,"--rules",rule,"--solver",wrapper,"--format","json","--strict"],root,d/"verify",env)
    require(v.returncode!=0 and not list(wire.glob("*.smt2")),"unsupported source reached solver or clean exit")
    return dict(id=UNSUPPORTED["id"],status="PASS",verdict="REJECTED_UNSUPPORTED",wire_queries=0,reported_queries=0,
                omitted_successful_when=0,checks=[])

def main():
    root=Path(sys.argv[1]).resolve()
    out=Path(sys.argv[2]).resolve()
    require(subprocess.check_output(["git","-C",root,"rev-parse","HEAD"],text=True).strip()==PIN,"upstream pin mismatch")
    require(not subprocess.check_output(["git","-C",root,"status","--porcelain","--untracked-files=no"],text=True).strip(),"tracked upstream changes")
    z3=shutil.which("z3")
    require(z3 is not None,"Z3 required")
    out.mkdir(parents=True,exist_ok=False)
    wrapper=out/"capture-z3";wrapper.write_text(WRAPPER);wrapper.chmod(0o755)
    start=time.time()
    write_json(out/"registration.json",dict(pin=PIN,cases=CASES+[UNSUPPORTED],harness_sha256=digest(Path(__file__))))
    build=invoke(["sh","scripts/build.sh"],root,out/"build",timeout=180)
    require(build.returncode==0,"upstream build failed")
    versions={}
    for key,args in [("java",["java","-version"]),("clang",["clang++","--version"]),("z3",[z3,"-version"])]:
        p=invoke(args,root,out/("version-"+key),timeout=10)
        require(p.returncode==0,"missing tool version")
        versions[key]=(p.stdout+p.stderr).decode().strip()
    results=[];base_raw=None
    for case in CASES+[UNSUPPORTED]:
        try:
            if case["id"]==UNSUPPORTED["id"]:
                result=unsupported(root,out,z3,wrapper)
            else:
                result,archived=run_case(root,out,case,z3,wrapper,base_raw)
                if case["id"]==BASE["id"]:
                    base_raw=archived
        except Exception as exc:
            # Retain captured counts even when a later assertion fails. Counts
            # are not validated coverage for a failed case.
            d=out/case["id"]
            captured=len(list((d/"wire").glob("*.smt2")))
            reported=0
            try:
                failed_report=json.loads((d/"verify.stdout").read_text())
                reported=sum(len(f.get("solverQueries",[])) for f in failed_report.get("findings",[]))
            except (OSError,ValueError,TypeError):
                pass
            result=dict(id=case["id"],status="FAIL",error=f"{type(exc).__name__}: {exc}",
                        wire_queries=captured,reported_queries=reported,
                        omitted_successful_when=None)
        results.append(result)
        print(result["id"],result["status"],result.get("error",result.get("verdict","")),flush=True)
        write_json(out/"results-partial.json",results)
    counts=dict(Counter(r["status"] for r in results))
    report=dict(pin=PIN,harness_sha256=digest(Path(__file__)),toolchain=versions,summary=counts,
        scope="Pinned small typed C++17 scalar cases; QF_BV equivalence checked with the same Z3 backend; not an independent kernel proof",
        wire_queries=sum(r.get("wire_queries",0) for r in results),
        reported_queries=sum(r.get("reported_queries",0) for r in results),
        omitted_successful_when=sum(r.get("omitted_successful_when") or 0 for r in results),
        omission_count_scope="Validated PASS cases only; failed cases have unknown omission coverage",
        elapsed_seconds=round(time.time()-start,3),results=results,
        artifacts={str(p.relative_to(out)):digest(p) for p in sorted(out.rglob("*")) if p.is_file()})
    write_json(out/"report.json",report)
    print(json.dumps({k:report[k] for k in ("summary","wire_queries","reported_queries","omitted_successful_when")},indent=2))
    return 0 if counts=={"PASS":len(CASES)+1} else 1

if __name__=="__main__":
    raise SystemExit(main())
