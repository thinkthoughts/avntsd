#!/usr/bin/env python3
"""RLT-AVNT-001D Part A: verify, review, stage and re-check the sealed 001B and 001C archives.

  review DIR              read the archives from DIR; check digests, every internal manifest, and disclosure patterns
  stage DIR NEW_DIR       after a review without blockers: copy the unchanged archives and write the release files
  public BASE_URL NEW_DIR download the published assets anonymously and reproduce their digests

Archives are only read in memory and are never extracted or modified. Matched secrets are never printed.
"""
import hashlib, io, json, re, shutil, sys, tarfile, urllib.request
from collections import Counter
from pathlib import Path, PurePosixPath

ARCHIVES = {
    "rlt-avnt-001b-acceptance-20261223T194707Z.tar.gz": "bac8f5a5f04a8d8e239554fb176c3a9c77439cf9faa5afdf981b1c250cdacccc",
    "rlt-avnt-001c-acceptance-20261223T195603Z.tar.gz": "8682d15fd2872feb7de4295cc729fa12ca178d65fbda7989d8eb39a4cbe4c5c9",
}
BLOCK = {
    "private key": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|AGE-SECRET-KEY-",
    "service token": rb"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{30,}|\bsk-[A-Za-z0-9_-]{20,}|\bxox[abprs]-[\w-]{10,}|\bAKIA[0-9A-Z]{16}\b|\bhf_[A-Za-z0-9]{30,}",
    "authorization header": rb"(?i)authorization:\s*(basic|bearer)\s+\S{8,}",
    "credential assignment": rb"(?i)\b(password|passwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token)\b[\"']?\s*[:=]\s*[\"']?[^\s\"',]{8,}",
    "credentials in a URL": rb"://[^/\s:@]+:[^/\s@]+@",
}
REVIEW = {
    "email address": rb"\b[\w.+-]+@[\w-]+\.[A-Za-z]{2,}\b",
    "home directory path": rb"/(?:home|Users)/[\w.-]+",
    "public IPv4 address": rb"\b(?!127\.|0\.|10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)(?:\d{1,3}\.){3}\d{1,3}\b",
    "host or user field": rb"(?im)^(?:hostname|user(?:name)?|logname|ssh_\w+)\s*[=:].*$",
    "licence or copyright text": rb"(?i)copyright \(c\)|copyright \d{4}|licensed under|SPDX-License-Identifier",
}


def sha(data): return hashlib.sha256(data).hexdigest()
def need(ok, message):
    if not ok: raise SystemExit("STOP: " + message)


def members(data):
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for m in tar:
            p = PurePosixPath(m.name)
            need(not p.is_absolute() and ".." not in p.parts, f"unsafe member path {m.name!r}")
            if m.isdir(): continue
            need(m.isfile(), f"member is not a regular file: {m.name!r}")
            need(str(p) not in files, f"duplicate member {m.name!r}")
            files[str(p)] = tar.extractfile(m).read()
    return files


def manifests(files):
    """Check every SHA256SUMS file and every report.json artifact inventory; return what covered what."""
    covered, lines = set(), []
    for name in sorted(files):
        base = PurePosixPath(name).parent
        if PurePosixPath(name).name == "SHA256SUMS":
            listed = {}
            for line in files[name].decode().splitlines():
                m = re.fullmatch(r"([0-9a-f]{64}) [ *](.+)", line); need(m, f"malformed line in {name}")
                listed[str(base / m[2])] = m[1]
        elif PurePosixPath(name).name == "report.json":
            try: listed = json.loads(files[name]).get("artifacts")
            except (ValueError, AttributeError): listed = None
            if not isinstance(listed, dict): lines.append(f"  {name}: no artifact inventory"); continue
            listed = {str(base / k): v for k, v in listed.items()}
        else: continue
        for path, digest in listed.items():
            need(path in files, f"{name} lists an absent file: {path}")
            need(sha(files[path]) == digest, f"{name}: digest mismatch for {path}")
        covered |= set(listed); lines.append(f"  {name}: {len(listed)} digests verified")
    need(covered, "no internal manifest found")
    bare = [f for f in files if f not in covered and PurePosixPath(f).name != "SHA256SUMS"]
    need(not bare, f"files covered by no manifest: {bare[:10]}")
    return lines


def review(folder):
    blocked = 0; data = {}
    for name, digest in ARCHIVES.items():
        path = Path(folder) / name; need(path.is_file(), f"missing {path}"); raw = path.read_bytes()
        need(sha(raw) == digest, f"{name}: archive digest mismatch"); data[name] = raw
        files = members(raw); print(f"\n{name}\n  archive digest verified; {len(files)} files, {sum(map(len, files.values()))} bytes")
        print("\n".join(manifests(files)))
        print("  file types:", dict(Counter(PurePosixPath(f).suffix or "(none)" for f in files)))
        binary = [f for f in files if b"\0" in files[f][:4096]]; print("  binary files:", binary or "none")
        nested = [f for f in files if re.search(r"\.(tar|t?gz|zip|xz|zst|jar)$", f)]
        if nested: blocked += 1; print("  BLOCKER nested archive, review separately:", nested)
        for kind, patterns in (("BLOCKER", BLOCK), ("REVIEW", REVIEW)):
            for label, pattern in patterns.items():
                hits = {f: len(re.findall(pattern, c)) for f, c in files.items()}; hits = {f: n for f, n in hits.items() if n}
                if not hits: continue
                blocked += kind == "BLOCKER"; print(f"  {kind} {label}: {sum(hits.values())} match(es) in {len(hits)} file(s), e.g. {sorted(hits)[:4]}")
                if kind == "REVIEW":
                    values = Counter(v if isinstance(v, bytes) else v[0] for c in files.values() for v in re.findall(pattern, c))
                    for v, n in values.most_common(12): print(f"      {n:5} {v.decode(errors='replace')[:100]}")
    print("\nRESULT:", f"{blocked} blocker(s); stop before publishing" if blocked else "no blockers. Read each REVIEW value above and decide whether it may be public.")
    return blocked, data


README = """# RLT-AVNT-001 public evidence, version 1

Independent verification evidence for avntSD by Ayoub Issa. The two archives are the unchanged files sealed on the VPS.

| Study | Archive | Acceptance record |
|---|---|---|
| 001B | `{b}` | https://github.com/thinkthoughts/avntsd/blob/316be5ba7d08ac4314495b2272366d1d61c65c86/RLT_AVNT_CORRESPONDENCE.md |
| 001C | `{c}` | https://github.com/thinkthoughts/avntsd/blob/4386c69d48ea58233860e4ac339f6112dee64c02/RLT_AVNT_LEAN_CORRESPONDENCE.md |

## Check the bytes

    sha256sum -c SHA256SUMS

## Pins

- Upstream avntSD: `e29f929c7b0a7949401f5c41cb658eefb3dd10a2`
- 001B harness: `1a57bdf709c6200037e80688c179e5c065e5765d`; container image `sha256:4ac8402d61f4703782aff03448551c3aef938104548df5878bd2ef2cee568d8c`
- 001C harness: `437577f69f321b724eac7e648f2315ad05c10b85`; Lean 4.21.0, release commit `6741444a63ee`
- Java, Clang and Z3 versions are recorded in each 001B `report.json` under `toolchain`.

## Replay

001B needs Java 21, Clang, Z3 and Python 3. Use an isolated environment.

    git clone https://github.com/thinkthoughts/avntsd research && git -C research checkout 1a57bdf709c6200037e80688c179e5c065e5765d
    git clone https://github.com/ayoubissa344-ship-it/avntsd upstream && git -C upstream checkout e29f929c7b0a7949401f5c41cb658eefb3dd10a2
    python3 research/rlt-avnt-correspondence.py upstream new-001b-output

001C needs the 001B archive, Python 3 and Lean 4.21.0.

    git -C research checkout 437577f69f321b724eac7e648f2315ad05c10b85
    python3 research/rlt-avnt-lean-check.py {b} new-001c-output elan run leanprover/lean4:v4.21.0 lean

Replays reproduce results. File digests differ because logs contain times and paths.

## Limitations

- 001B covers ten small registered cases. Its predicate equivalence uses the same Z3 that avntSD calls.
- 001C has 31 theorems: 17 depend on compiled reduction (`Lean.ofReduceBool`) and logical axioms, 11 on `propext` only, and three report no axioms. The SMT-to-Lean translator has not been mechanically verified.
- A digest identifies bytes. It carries no verdict about the claims inside.
- RLT-AVNT-001B-F01 concerns reporting completeness. No incorrect verification verdict was established.
"""


def stage(folder, target):
    blocked, data = review(folder); need(not blocked, "blockers present"); out = Path(target); out.mkdir(parents=True)
    b, c = ARCHIVES
    for name, raw in data.items(): (out / name).write_bytes(raw)
    (out / "README-evidence.md").write_text(README.format(b=b, c=c), encoding="utf-8")
    names = sorted(p.name for p in out.iterdir())
    (out / "SHA256SUMS").write_text("".join(f"{sha((out / n).read_bytes())}  {n}\n" for n in names))
    print(f"\nSTAGED in {out}:\n" + (out / "SHA256SUMS").read_text())


def public(url, target):
    need(url.startswith("https://github.com/thinkthoughts/avntsd/releases/download/"), "unexpected release address")
    out = Path(target); out.mkdir(parents=True)
    for name in ["SHA256SUMS", "README-evidence.md", *ARCHIVES]:
        with urllib.request.urlopen(f"{url.rstrip('/')}/{name}", timeout=120) as r, open(out / name, "wb") as f: shutil.copyfileobj(r, f)
    listed = dict(reversed(l.split("  ", 1)) for l in (out / "SHA256SUMS").read_text().splitlines())
    need(set(listed) == {"README-evidence.md", *ARCHIVES}, "unexpected SHA256SUMS entries")
    for name, digest in listed.items(): need(sha((out / name).read_bytes()) == digest, f"published {name} differs from SHA256SUMS")
    for name, digest in ARCHIVES.items():
        raw = (out / name).read_bytes(); need(sha(raw) == digest, f"published {name} differs from the sealed digest"); manifests(members(raw))
        print(f"PASS {digest}  {url.rstrip('/')}/{name}")
    print("PUBLIC ASSETS VERIFIED: anonymous download, sealed digests and internal manifests agree")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["review"] and len(a) == 2: raise SystemExit(1 if review(a[1])[0] else 0)
    elif a[:1] == ["stage"] and len(a) == 3: stage(a[1], a[2])
    elif a[:1] == ["public"] and len(a) == 3: public(a[1], a[2])
    else: raise SystemExit(__doc__)
