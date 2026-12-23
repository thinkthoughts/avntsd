#!/usr/bin/env python3
"""Independent component-only C++17 LP64 arithmetic differential, RLT-AVNT-001A.

Run: python3 rlt-avnt-integer-oracle.py PATH/CppIntegerModel.java OUT_DIRECTORY
Requires Python 3, Java 21+ compiler module, and GNU g++ (for __int128 oracle).
The exact source blob is checked before compilation; no original tests are edited.
"""
import datetime, hashlib, itertools, json, pathlib, platform, subprocess, sys, time

PIN = "e29f929c7b0a7949401f5c41cb658eefb3dd10a2"
BLOB = "2d433ace0ed9e341eee37c3be14218f5354cb797"
TYPES = [
    ("bool", 1, False), ("char", 8, True), ("signed char", 8, True),
    ("unsigned char", 8, False), ("short", 16, True), ("unsigned short", 16, False),
    ("int", 32, True), ("unsigned int", 32, False), ("long", 64, True),
    ("unsigned long", 64, False), ("long long", 64, True),
    ("unsigned long long", 64, False), ("wchar_t", 32, True),
    ("char16_t", 16, False), ("char32_t", 32, False),
]

def vals(bits, signed):
    lo = -(1 << (bits-1)) if signed else 0
    hi = (1 << (bits-int(signed))) - 1
    return sorted({v for v in [lo, lo+1, -1, 0, 1, hi-1, hi] if lo <= v <= hi})

def sha(data):
    return hashlib.sha256(data).hexdigest()

def run(argv, cwd, timeout=120):
    result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{argv}: rc={result.returncode}\n{result.stderr}")
    return result.stdout

CPP = r'''
#include <iostream>
#include <string>
#include <type_traits>
#include <limits>
#include <climits>
#include <algorithm>
using W=__int128;
static_assert(CHAR_BIT==8 && sizeof(int)==4 && sizeof(long)==8 &&
              sizeof(long long)==8 && sizeof(wchar_t)==4 &&
              std::is_signed_v<char> && std::is_signed_v<wchar_t>);
W parse(const char *s) { bool neg=*s=='-'; if(neg) ++s; W n=0; while(*s) n=n*10+(*s++-'0'); return neg?-n:n; }
std::string str(W n) { if(!n) return "0"; bool neg=n<0; if(neg)n=-n;
  std::string s; while(n){s.push_back('0'+n%10);n/=10;} if(neg)s.push_back('-');
  std::reverse(s.begin(),s.end());return s; }
template<class T> const char* type() {
  if constexpr(std::is_same_v<T,int>) return "int";
  else if constexpr(std::is_same_v<T,unsigned int>) return "unsigned int";
  else if constexpr(std::is_same_v<T,long>) return "long";
  else if constexpr(std::is_same_v<T,unsigned long>) return "unsigned long";
  else if constexpr(std::is_same_v<T,long long>) return "long long";
  else if constexpr(std::is_same_v<T,unsigned long long>) return "unsigned long long";
  else return "UNEXPECTED";
}
template<class A,class B> void test(int id,const char *as,const char *bs,bool sub) {
  A a=static_cast<A>(parse(as)); B b=static_cast<B>(parse(bs));
  using T=decltype(a+b); static_assert(std::is_same_v<T,decltype(a-b)>);
  T x=static_cast<T>(a),y=static_cast<T>(b);
  // Wider exact calculation avoids executing undefined signed arithmetic.
  W raw=sub?W(x)-W(y):W(x)+W(y);
  bool ub=std::is_signed_v<T> && (raw<W(std::numeric_limits<T>::min()) || raw>W(std::numeric_limits<T>::max()));
  std::string status="NONE",value="-";
  if(ub) status="SIGNED_UNDEFINED_BEHAVIOR";
  else { T r=sub?a-b:a+b; value=str(W(r));
    if(!std::is_signed_v<T> && W(r)!=raw) status="UNSIGNED_WRAP";
  }
  std::cout<<id<<'\t'<<type<T>()<<'\t'<<sizeof(T)*CHAR_BIT<<'\t'<<(std::is_signed_v<T>?"true":"false")
           <<'\t'<<status<<'\t'<<str(raw)<<'\t'<<value<<'\n';
}
int main(){
'''
JAVA = r'''
import com.avntsd.lang.CppIntegerModel;
import java.math.BigInteger;
public class Driver {
 static final CppIntegerModel.TargetModel MODEL=CppIntegerModel.lp64();
 static void test(int id,String at,String bt,String as,String bs,boolean sub) {
   var a=MODEL.resolve(at).orElseThrow(); var b=MODEL.resolve(bt).orElseThrow();
   var x=new BigInteger(as); var y=new BigInteger(bs);
   var r=sub?MODEL.subtract(a,x,b,y):MODEL.add(a,x,b,y);
   var t=r.operationType();
   var v=r.overflow()==CppIntegerModel.Overflow.SIGNED_UNDEFINED_BEHAVIOR?"-":String.valueOf(r.value());
   System.out.println(id+"\t"+t.spelling()+"\t"+t.bits()+"\t"+t.signed()+"\t"+r.overflow()+"\t"+r.mathematicalValue()+"\t"+v);
 }
 public static void main(String[] args) {
'''
def write_drivers(out):
    # Loop over type pairs; compact generated programs avoid JVM per-method size limits.
    cs, js = [CPP], [JAVA]
    cases = []
    for (at, ab, asi), (bt, bb, bsi) in itertools.product(TYPES, repeat=2):
        cstart=len(cases)+1
        av,bv=vals(ab,asi),vals(bb,bsi)
        strings=lambda seq: ",".join(json.dumps(str(x)) for x in seq)
        cs.append(f'{{ int id={cstart}; const char* aa[]={{{strings(av)}}}; const char* bb[]={{{strings(bv)}}}; for(auto a:aa) for(auto b:bb) for(bool s:{{false,true}}) test<{at},{bt}>(id++,a,b,s); }}')
        js.append(f'{{ int id={cstart}; for(String a:new String[]{{{strings(av)}}}) for(String b:new String[]{{{strings(bv)}}}) for(boolean s:new boolean[]{{false,true}}) test(id++,"{at}","{bt}",a,b,s); }}')
        for a,b,s in itertools.product(av,bv,[False,True]):
            cases.append(dict(id=len(cases)+1,left_type=at,right_type=bt,left=str(a),right=str(b),op="sub" if s else "add"))
    cs.append("return 0;}\n"); js.append("}}\n")
    (out/"oracle.cpp").write_text("\n".join(cs)); (out/"Driver.java").write_text("\n".join(js))
    return cases

def compare(expected,actual,cases):
    a=expected.splitlines(); b=actual.splitlines()
    if len(a)!=len(cases) or len(b)!=len(cases): raise RuntimeError("incomplete result stream")
    defects=[]
    for c,x,y in zip(cases,a,b):
        if int(x.split("\t")[0])!=c["id"] or int(y.split("\t")[0])!=c["id"]:
            raise RuntimeError("case identity mismatch")
        if x!=y: defects.append(dict(case=c,oracle=x,model=y))
    return defects

def main():
    src=pathlib.Path(sys.argv[1]).resolve()
    out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=False)
    data=src.read_bytes()
    if hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!=BLOB:
        raise SystemExit("STOP: wrong component blob")
    started_at=datetime.datetime.now(datetime.timezone.utc).isoformat()
    begin=time.time()
    cases=write_drivers(out)
    (out/"cases.json").write_text(json.dumps(cases)+"\n")
    (out/"CppIntegerModel.java").write_bytes(data)
    commands=[]
    def execute(argv):
        commands.append(argv)
        return run(argv,out)
    execute(["g++","-std=c++17","-O2","-Wall","-Wextra","oracle.cpp","-o","oracle"])
    oracle=execute(["./oracle"]);(out/"oracle.tsv").write_text(oracle)
    compiler=["java","-m","jdk.compiler/com.sun.tools.javac.Main","-d","classes","CppIntegerModel.java","Driver.java"]
    execute(compiler)
    baseline=execute(["java","-cp","classes","Driver"]);(out/"model.tsv").write_text(baseline)
    defects=compare(oracle,baseline,cases)
    mutation=[]
    for label,old,new in [
      ("signed-overflow-classification","new ArithmeticResult(raw, Overflow.SIGNED_UNDEFINED_BEHAVIOR, raw, operation)","new ArithmeticResult(raw, Overflow.NONE, raw, operation)"),
      ("unsigned-wrap-value","new ArithmeticResult(wrapped, wrapped.equals(raw) ? Overflow.NONE : Overflow.UNSIGNED_WRAP, raw, operation)","new ArithmeticResult(raw, wrapped.equals(raw) ? Overflow.NONE : Overflow.UNSIGNED_WRAP, raw, operation)")]:
        original=data.decode()
        if original.count(old)!=1: raise RuntimeError("mutation target not unique")
        (out/"CppIntegerModel.java").write_text(original.replace(old,new))
        execute(compiler)
        mutated=execute(["java","-cp","classes","Driver"]);(out/(label+".tsv")).write_text(mutated)
        diff=compare(oracle,mutated,cases)
        mutation.append(dict(id=label,disagreements=len(diff),detected=bool(diff),example=diff[0] if diff else None))
    (out/"CppIntegerModel.java").write_bytes(data)
    execute(compiler)
    statuses={}
    for line in oracle.splitlines():
        status=line.split("\t")[4];statuses[status]=statuses.get(status,0)+1
    report=dict(schema="rlt-avnt-component-differential/1",pin=PIN,component_blob=BLOB,component_sha256=sha(data),
        harness_sha256=sha(pathlib.Path(__file__).read_bytes()),started_at=started_at,
        completed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        scope="LP64 C++17 standard integer, character and bool types; component-only addition/subtraction, no frontend/IR/SMT/CLI claim",
        machine=platform.platform(),python=sys.version.split()[0],java=subprocess.run(["java","-version"],capture_output=True,text=True).stderr.strip(),gcc=execute(["g++","--version"]).splitlines()[0],
        cases=len(cases),type_pairs=len(TYPES)**2,oracle_statuses=statuses,disagreements=len(defects),
        examples=defects[:10],mutations=mutation,commands=commands,
        elapsed_seconds=round(time.time()-begin,3),artifacts={p.name:sha(p.read_bytes()) for p in sorted(out.glob("*")) if p.is_file()},
        status="PASS" if not defects and all(m["detected"] for m in mutation) else "FAIL")
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    return int(report["status"]!="PASS")
if __name__=="__main__": raise SystemExit(main())
