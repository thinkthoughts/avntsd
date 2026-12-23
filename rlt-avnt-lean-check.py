#!/usr/bin/env python3
"""RLT-AVNT-001C: independent Lean bit-vector checking of sealed 001B-R1 predicates."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import time
from collections import Counter

ARCHIVE_SHA256 = "bac8f5a5f04a8d8e239554fb176c3a9c77439cf9faa5afdf981b1c250cdacccc"
UPSTREAM = "e29f929c7b0a7949401f5c41cb658eefb3dd10a2"
RESEARCH = "1a57bdf709c6200037e80688c179e5c065e5765d"
LEAN_VERSION = "4.21.0"
AXIOMS = {"propext", "Classical.choice", "Quot.sound", "Lean.ofReduceBool"}
BOOL = "Bool"

def require(ok, why):
    if not ok:
        raise ValueError(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_json(p, obj):
    p.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")

def load_archive(path):
    require(sha(path.read_bytes()) == ARCHIVE_SHA256, "sealed archive digest mismatch")
    files={}
    with tarfile.open(path, "r:gz") as t:
        for member in t:
            p=PurePosixPath(member.name)
            require(not p.is_absolute() and ".." not in p.parts, "unsafe archive member")
            if member.isdir():
                continue
            require(member.isfile(), "non-regular archive member")
            key=str(p)
            require(key not in files, "duplicate archive member")
            files[key]=t.extractfile(member).read()
    manifest=files.pop("SHA256SUMS").decode("utf-8")
    listed={}
    for line in manifest.splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  (.+)",line)
        require(m is not None, "malformed manifest")
        h,name=m.groups()
        key=str(PurePosixPath(name))
        require(key not in listed,"duplicate manifest entry")
        listed[key]=h
    require(set(listed)==set(files),"archive/manifest file inventory mismatch")
    for key,h in listed.items():
        require(sha(files[key])==h, "archive member digest mismatch: "+key)
    for run in ("original","r1"):
        prefix=run+"/evidence/"
        report=json.loads(files[prefix+"report.json"])
        for name,h in report["artifacts"].items():
            require(sha(files[prefix+name])==h,"report artifact digest mismatch: "+name)
    require(files["r1/pins.txt"].decode().splitlines()==[UPSTREAM,RESEARCH],"candidate pin mismatch")
    return files

def parse(text):
    ts=re.findall(r"\(|\)|[^()\s]+",text)
    def one(i,depth):
        require(i<len(ts) and depth<100,"malformed or too deeply nested SMT")
        tok=ts[i]
        require(tok!=")","unexpected close")
        if tok!="(":
            return tok,i+1
        out=[];i+=1
        while i<len(ts) and ts[i]!=")":
            v,i=one(i, depth+1);out.append(v)
        require(i<len(ts) and ts[i]==")" and out,"unterminated or empty SMT list")
        return out,i+1
    v,end=one(0,0)
    require(end==len(ts),"trailing term")
    return v

def canon(node):
    if isinstance(node,str):
        return node
    return "("+" ".join(canon(x) for x in node)+")"

def numeral(s):
    require(isinstance(s,str) and re.fullmatch(r"0|[1-9][0-9]*",s) is not None,"invalid numeral")
    return int(s)

def translate(node, x="x"):
    """Type-check the precise observed subset and lower to a Lean Bool / BitVec term."""
    if isinstance(node,str):
        if node=="|x|": return 32,x
        if node in ("true","false"): return BOOL,node
        raise ValueError("unsupported atom: "+node)
    op=node[0]
    if op=="_" and len(node)==3:
        require(isinstance(node[1],str) and node[1].startswith("bv"),"unsupported indexed constant")
        n=numeral(node[1][2:]); w=numeral(node[2])
        require(w in (1,32) and n<(1<<w),"invalid registered bit-vector literal")
        return w,f"(BitVec.ofNat {w} {n})"
    if isinstance(op,list):
        require(op==["_","extract","31","31"] and len(node)==2,"unsupported indexed operator")
        w,a=translate(node[1],x)
        require(w==32,"extract from wrong width")
        return 1,f"(BitVec.extractLsb 31 31 {a})"
    args=[translate(a,x) for a in node[1:]]
    if op in ("and","or"):
        require(len(args)>=2 and all(t==BOOL for t,_ in args),"invalid boolean connective")
        glue=" && " if op=="and" else " || "
        return BOOL,"("+glue.join(v for _,v in args)+")"
    if op=="not":
        require(len(args)==1 and args[0][0]==BOOL,"invalid not")
        return BOOL,f"(!{args[0][1]})"
    require(len(args)==2 and args[0][0]==args[1][0],"invalid binary typing")
    (w,a),(_,b)=args
    if op in ("=","distinct"):
        eq=f"({a} == {b})"
        return BOOL,eq if op=="=" else f"(!{eq})"
    require(w==32,"expected 32-bit operands")
    if op in ("bvadd","bvsub"):
        return w,f"({a} {'+' if op=='bvadd' else '-'} {b})"
    if op in ("bvsge","bvsle","bvsgt","bvslt","bvuge","bvule","bvugt","bvult"):
        cmp={"bvsge":"sle","bvsle":"sle","bvsgt":"slt","bvslt":"slt",
             "bvuge":"ule","bvule":"ule","bvugt":"ult","bvult":"ult"}[op]
        if op in ("bvsge","bvsgt","bvuge","bvugt"):
            a,b=b,a
        return BOOL,f"(BitVec.{cmp} {a} {b})"
    raise ValueError("unsupported operator: "+str(op))

def actual_predicate(raw):
    lines=[s.strip() for s in raw.decode("utf-8").splitlines() if s.strip()]
    cmds=[parse(s) for s in lines]
    require(cmds and cmds[0]==["set-logic","QF_BV"],"not a QF_BV script")
    require(len(cmds)>=5 and cmds[1][0:2]==["set-option",":timeout"]
            and len(cmds[1])==3 and numeral(cmds[1][2])>0,"invalid timeout")
    i=2
    if cmds[i]==["set-option",":produce-models","true"]:
        i+=1
    require(cmds[i]==["declare-const","|x|",["_","BitVec","32"]],"unexpected declaration")
    i+=1
    require(isinstance(cmds[i],list) and len(cmds[i])==2 and cmds[i][0]=="assert","missing assertion")
    actual=cmds[i][1];i+=1
    require(cmds[i:]==[["check-sat"]] or cmds[i:]==[["check-sat"],["get-model"]],
            "unexpected trailing solver commands")
    require(translate(actual)[0]==BOOL,"assertion not Bool")
    return actual

# Independently written reference expressions, not generated by the SMT translator.
# Every distinct registered predicate must have a reviewed reference entry.
REFERENCES = {
    "true":"true",
    "false":"false",
    "(bvule |x| (_ bv8 32))":"(x.ule (8#32))",
    "(and (bvule |x| (_ bv8 32)) (bvugt |x| (_ bv3 32)))":"((x.ule (8#32)) && ((3#32).ult x))",
    "(and (bvule |x| (_ bv8 32)) (bvugt |x| (_ bv2 32)))":"((x.ule (8#32)) && ((2#32).ult x))",
    "(and (bvule |x| (_ bv8 32)) (bvugt |x| (_ bv4 32)))":"((x.ule (8#32)) && ((4#32).ult x))",
    "(bvule |x| (_ bv2147483647 32))":"(x.ule (2147483647#32))",
    "(= |x| (_ bv2147483647 32))":"(x == (2147483647#32))",
    "(= |x| (_ bv4294967295 32))":"(x == (4294967295#32))",
    "(bvule |x| (_ bv3 32))":"(x.ule (3#32))",
}

def selftest():
    def reject(text):
        try:
            translate(parse(text))
        except ValueError:
            return
        raise ValueError("negative translation control accepted: "+text)
    for text in ["(bvmul |x| (_ bv1 32))","(bvadd |x| (_ bv1 1))",
                 "(= |y| (_ bv0 32))","((_ extract 30 30) |x|)",
                 "(_ bv4294967296 32)","(and true (_ bv0 32))",
                 "true false"]:
        reject(text)
    sample=b"(set-logic QF_BV)\n(set-option :timeout 5000)\n(declare-const |x| (_ BitVec 32))\n(assert true)\n(check-sat)\n"
    require(actual_predicate(sample)=="true","valid envelope control")
    for bad in [sample.replace(b"(assert true)",b"(assert true)\n(assert false)"),
                sample.replace(b"(check-sat)",b"(push 1)\n(check-sat)"),
                sample.replace(b"(_ BitVec 32)",b"(_ BitVec 31)")]:
        try:
            actual_predicate(bad)
        except ValueError:
            continue
        raise ValueError("negative envelope control accepted")
    require(translate(parse("(bvsge |x| (_ bv0 32))"))==(BOOL,"(BitVec.sle (BitVec.ofNat 32 0) x)"),"signed comparison direction")
    require(translate(parse("(bvugt |x| (_ bv3 32))"))==(BOOL,"(BitVec.ult (BitVec.ofNat 32 3) x)"),"unsigned comparison direction")
    return 10

def register(files):
    prefix="r1/evidence/"
    r=json.loads(files[prefix+"report.json"])
    reg=json.loads(files[prefix+"registration.json"])
    require(r["pin"]==UPSTREAM and reg["pin"]==UPSTREAM,"wrong report upstream pin")
    require(r["harness_sha256"]==reg["harness_sha256"],"inconsistent research harness identity")
    require(r["summary"]=={"PASS":10} and r["wire_queries"]==33 and r["reported_queries"]==26 and
            r["omitted_successful_when"]==7,"wrong sealed report outcome")
    bycase={c["id"]:c for c in reg["cases"]}
    pairs={}; byproperty={}; rows=[]
    for result in r["results"]:
        case=result["id"]
        for i,q in enumerate(result["checks"]):
            expected=bycase[case]["queries"][i]
            require(q["phase"]==expected["phase"] and q["equivalence"]=="unsat","case phase mismatch")
            path=prefix+case+"/wire/"+q["wire"]
            raw=files[path]
            actual=actual_predicate(raw)
            reference=canon(parse(expected["predicate"]))
            require(reference in REFERENCES,"unregistered reference: "+reference)
            k=(canon(actual),reference)
            if k not in pairs:
                pairs[k]=len(pairs)+1
            rows.append(dict(case=case,phase=q["phase"],pair=pairs[k],wire=path,sha256=sha(raw),
                             actual=k[0],reference=reference,reported=q["reported"]))
            if q["phase"]=="PROPERTY_COUNTEREXAMPLE":
                byproperty[case]=actual
    require(len(rows)==33 and len(pairs)==18 and len({ref for _,ref in pairs})==10,"unexpected predicate inventory")
    require(sum(not row["reported"] for row in rows)==7,"unexpected report coverage")
    return pairs,byproperty,rows

def generate(pairs,byproperty,out):
    lines=["import Std.Tactic.BVDecide","","set_option maxRecDepth 10000",
           "set_option maxHeartbeats 2000000","","namespace RLTAVNT",""]
    names=[]; bindings=[]
    def theorem(name, param, body, tactic):
        lines.extend([f"theorem {name}{param} : {body} := by",f"  {tactic}",""])
        names.append(name)
    for (a,r),i in pairs.items():
        ta=translate(parse(a));require(ta[0]==BOOL,"not Bool")
        actual=ta[1];reference=REFERENCES[r]
        name=f"pair_{i:02d}"
        theorem(name," (x : BitVec 32)",f"{actual} = {reference}","first | rfl | bv_decide")
        bindings.append(dict(name=name,actual_smt=a,reference_smt=r,actual_lean=actual,reference_lean=reference))
    for i,r in enumerate(sorted(REFERENCES),1):
        t=translate(parse(r));require(t[0]==BOOL,"not Bool")
        theorem(f"reference_{i:02d}"," (x : BitVec 32)",f"{t[1]} = {REFERENCES[r]}","first | rfl | bv_decide")
    original=byproperty["signed-violation"]
    for case,w in [("source-mutant",3),("rule-mutant",4),("ir-mutant",3)]:
        witness=f"({w}#32)"
        a=translate(byproperty[case],witness)[1]
        b=translate(original,witness)[1]
        theorem(case.replace("-","_")+"_witness","",f"{a} ≠ {b}","decide")
        # Counterpart universal equality intentionally false; positive witness is the proof of difference.
        af=translate(byproperty[case])[1];bf=translate(original)[1]
        n=case.replace("-","_")
        (out/f"reject_{n}.lean").write_text(
            "import Std.Tactic.BVDecide\nset_option maxHeartbeats 2000000\n"
            f"theorem false_{n} (x : BitVec 32) : {af} = {bf} := by\n  bv_decide\n")
    lines.extend([f"#print axioms {name}" for name in names])
    lines.extend(["","end RLTAVNT",""])
    (out/"Correspondence.lean").write_text("\n".join(lines))
    write_json(out/"translation-map.json",bindings)
    return names

def execute(cmd,out,name,timeout=180):
    write_json(out/(name+".command.json"),cmd)
    p=subprocess.run(cmd,cwd=out,capture_output=True,text=True,timeout=timeout)
    (out/(name+".stdout")).write_text(p.stdout)
    (out/(name+".stderr")).write_text(p.stderr)
    (out/(name+".rc")).write_text(str(p.returncode)+"\n")
    return p

def audit(output,names):
    result={}
    for name in names:
        qualified="RLTAVNT."+name
        m=re.search(r"'"+re.escape(qualified)+r"'\s+depends on axioms:\s*\[([^\]]*)\]",output,re.S)
        if m:
            axioms={a.strip() for a in m.group(1).split(",") if a.strip()}
        else:
            require(re.search(r"'"+re.escape(qualified)+r"'\s+does not depend on any axioms",output),
                    "missing axiom print: "+qualified)
            axioms=set()
        require(axioms<=AXIOMS,"unexpected axiom: "+str(axioms-AXIOMS))
        result[qualified]=sorted(axioms)
    return result

def main():
    require(len(sys.argv)>=4,"usage: script sealed.tar.gz new-output-dir lean-command [args...]")
    archive=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();lean=sys.argv[3:]
    out.mkdir(parents=True,exist_ok=False)
    started=time.time()
    report=dict(status="FAIL",archive=archive.name,archive_sha256=ARCHIVE_SHA256,
                upstream=UPSTREAM,research=RESEARCH,harness_sha256=sha(Path(__file__).read_bytes()),
                trust="Lean 4.21.0 bv_decide checked SAT reflection; compiler trust via Lean.ofReduceBool may be present; Python translator separately reviewable; no Z3 invocation")
    try:
        report["translation_negative_controls"]=selftest()
        files=load_archive(archive)
        pairs,properties,rows=register(files)
        report.update(wire_queries=len(rows),unique_pairs=len(pairs),reference_predicates=len(REFERENCES))
        write_json(out/"wire-to-proof-map.json",rows)
        names=generate(pairs,properties,out)
        v=execute(lean+["--version"],out,"lean-version")
        require(v.returncode==0 and re.search(r"\bversion 4\.21\.0\b",v.stdout+v.stderr),"wrong Lean version")
        report["lean_version"]=(v.stdout+v.stderr).strip()
        p=execute(lean+["-o","Correspondence.olean","Correspondence.lean"],out,"lean-positive",timeout=300)
        require(p.returncode==0 and (out/"Correspondence.olean").is_file(),"Lean positive proof batch failed")
        report["axioms"]=audit(p.stdout+p.stderr,names)
        report["theorems"]=len(names)
        report["equivalence_theorems"]=18
        report["reference_translation_theorems"]=10
        report["mutation_witness_theorems"]=3
        negative=[]
        for case in ("source_mutant","rule_mutant","ir_mutant"):
            p=execute(lean+[f"reject_{case}.lean"],out,"negative-"+case)
            # Do not confuse timeout, unknown identifier or parser errors with a refutation.
            require(p.returncode!=0 and "counterexample" in (p.stdout+p.stderr).lower(),
                    "false equality was not rejected with a counterexample: "+case)
            negative.append(case)
        report["rejected_false_equalities"]=negative
        report["status"]="PASS"
    except Exception as exc:
        report["error"]=f"{type(exc).__name__}: {exc}"
    report["elapsed_seconds"]=round(time.time()-started,3)
    report["artifacts"]={str(p.relative_to(out)):sha(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}
    write_json(out/"report.json",report)
    print(json.dumps({k:v for k,v in report.items() if k not in ("artifacts","axioms")},indent=2))
    return 0 if report["status"]=="PASS" else 1

if __name__=="__main__":
    raise SystemExit(main())
