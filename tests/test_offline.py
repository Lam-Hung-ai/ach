"""Test offline cho bin/ach: không cần sbx, không mạng. Chạy: python3 -I ach-harness/tests/test_offline.py

Dùng một git repo tạm làm staging; RUNTIME/VAULT/POLICY trỏ vào thư mục tạm.
"""
import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import tempfile
import types
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
loader = importlib.machinery.SourceFileLoader("ach", str(HERE.parent / "bin" / "ach"))
spec = importlib.util.spec_from_loader("ach", loader)
ach = importlib.util.module_from_spec(spec)
loader.exec_module(ach)

TMP = Path(tempfile.mkdtemp(prefix="ach-test-"))
ach.RUNTIME = TMP / "runtime"
ach.VAULT = TMP / "vault"
ach.ROOT = TMP
POL = TMP / "policy"
shutil.copytree(HERE.parent.parent / "ach-policy", POL, ignore=shutil.ignore_patterns(".git"))
ach.POLICY = POL
R = TMP / "repo"
R.mkdir()
ach.staging = lambda: R
N = 0


def ok(cond, msg=""):
    global N
    assert cond, msg
    N += 1


def raises(fn, exc=ach.AchError):
    global N
    try:
        fn()
    except exc:
        N += 1
        return
    raise AssertionError(f"{fn} không raise {exc}")


def g(*a):
    return subprocess.run(["git", *a], cwd=R, check=True, capture_output=True, text=True).stdout.strip()


def commit(files, msg):
    for p, c in files.items():
        f = R / p
        f.parent.mkdir(parents=True, exist_ok=True)
        if c is None:
            f.unlink()
        else:
            f.write_text(c)
    g("add", "-A")
    g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", msg)
    return g("rev-parse", "HEAD")


g("init", "-q", "-b", "main")

# ---------------------------------------------------------------- an toàn file host
src = TMP / "agent"
(src / "d").mkdir(parents=True)
(src / "a.txt").write_text("x")
secret = TMP / "secret"
secret.write_text("TOPSECRET")
os.symlink(secret, src / "leak")
os.symlink(TMP, src / "dlink")
os.mkfifo(src / "fifo")
skipped = ach.safe_copytree(src, TMP / "out")
ok((TMP / "out/a.txt").exists() and not (TMP / "out/leak").exists(), "safe_copytree")
ok(set(skipped) == {"leak", "dlink", "fifo"}, skipped)
raises(lambda: ach.read_agent_text(src / "leak", src))
d1 = ach.digest_dir(src)
secret.write_text("CHANGED")
ok(ach.digest_dir(src) == d1, "digest không đi theo symlink")
os.symlink(secret, TMP / "victim")
ach.host_write(TMP / "victim", "data")
ok(secret.read_text() == "CHANGED" and (TMP / "victim").read_text() == "data", "host_write không ghi xuyên symlink")

# ---------------------------------------------------------------- export_tree bỏ qua .gitattributes
c0 = commit({".gitattributes": "bypass.py export-ignore\nident.txt ident\n", "bypass.py": "X=1\n",
             "ident.txt": "$Id$\n", "run.sh": "echo\n"}, "attrs")
os.chmod(R / "run.sh", 0o755)
c0 = commit({"run.sh": "echo hi\n"}, "exec")
out = ach.export_tree(c0, TMP / "exp")
ok((out / "bypass.py").exists(), "export-ignore không có tác dụng")
ok((out / "ident.txt").read_text() == "$Id$\n", "ident không được mở rộng")

# ---------------------------------------------------------------- event chain
ach.emit("W0", "NOTE", text="a")
ach.emit("W0", "NOTE", text="b")
ok(len(ach.read_events("W0")) == 2)
p = ach.RUNTIME / "events" / "W0.jsonl"
lines = p.read_text().splitlines()
lines[0] = lines[0].replace('"a"', '"z"')
p.write_text("\n".join(lines) + "\n")
raises(lambda: ach.read_events("W0"))
raises(lambda: ach.emit("W0", "NOTE", text="c"))

# ---------------------------------------------------------------- junit trong VerifyBox.step (sbx giả)
box = object.__new__(ach.VerifyBox)
box.name, box.timeout, box.results = "x", 5, TMP / "res"
box.results.mkdir()


def fake(xml, code, remote=False):
    def sh(name, cmd, workdir=None, timeout=None, check=False):
        if "cat /home/achrunner" in cmd:
            return types.SimpleNamespace(returncode=0 if xml else 1, stdout=xml or "", stderr="")
        if xml is not None and not remote:
            (box.results / "s.xml").write_text(xml)
        return types.SimpleNamespace(returncode=code, stdout="out", stderr="")
    return sh


ach.sbx_sh = fake('<testsuite><testcase classname="a" name="t"><skipped/></testcase></testsuite>', 0)
ok(box.step("s", TMP, "pytest {junit}", TMP / "logs", junit=True)["outcome"] == "no_tests", "toàn skip")
ach.sbx_sh = fake('<testsuite><testcase classname="a" name="t"><failure/></testcase></testsuite>', 0)
ok(box.step("s", TMP, "x {junit}", TMP / "logs", junit=True)["outcome"] == "fail", "exit 0 mà junit fail")
ach.sbx_sh = fake('<testsuite><testcase classname="a" name="t"/></testsuite>', 0, remote=True)
r = box.step("s", "/", "x {junit}", TMP / "logs", junit=True, junit_remote="/home/achrunner/results/s.xml")
ok(r["outcome"] == "pass" and r["tests"]["total"] == 1, r)
ok("/home/achrunner/results/s.xml" in (TMP / "logs/s.log").read_text())

# ---------------------------------------------------------------- hidden outcome, trace
jx = TMP / "j.xml"
jx.write_text('<testsuite><testcase classname="tests.hidden.x.test_a" name="test_ok"/>'
              '<testcase classname="tests.hidden.x.test_a.TestC" name="test_m"><skipped/></testcase></testsuite>')
j = ach.parse_junit(jx)
c = {"cwd": "backend"}
t = {"check": "harness:be-pytest-hidden", "path": "backend/tests/hidden/x/test_a.py::TestC::test_m"}
ok(ach.hidden_outcome(t, c, {"outcome": "pass", "exit_code": 0, "_cases": j["cases"], "log": str(jx)}, False)
   == "skipped")
t2 = {"check": "harness:be-pytest-hidden", "path": "backend/tests/hidden/x/test_a.py::test_gone"}
ok(ach.hidden_outcome(t2, c, {"outcome": "pass", "exit_code": 0, "_cases": j["cases"], "log": str(jx)}, False)
   == "not_collected")
st = {"plan": {"nodes": [{"id": "T1", "acceptance": ["AC-1"], "invariants": []}]}}
reg = {"CHECK-BE-RUFF": {"kind": "lint"}, "CHECK-BE-PYTEST": {"kind": "test"}}
ok(ach.build_trace(st, "T1", [{"id": "CHECK-BE-RUFF", "outcome": "pass"}], [], reg)[0]["verdict"] == "Unverified")
row = ach.build_trace(st, "T1", [], [{"id": "H", "covers": ["AC-1"], "outcome": "pass", "blackbox": False}], reg)[0]
ok(row["verdict"] == "Met" and row["basis"] == "hidden_inprocess" and not row["blackbox"], row)
row = ach.build_trace(st, "T1", [], [{"id": "H", "covers": ["AC-1"], "outcome": "pass", "blackbox": True}], reg)[0]
st_inv = {"plan": {"nodes": [{"id": "T1", "acceptance": [], "invariants": ["INV-1"]}]}}
row = ach.build_trace(st_inv, "T1", [], [{"id": "H", "covers": ["INV-1"], "outcome": "pass", "inherited": True,
                                          "blackbox": True}], reg)[0]
ok(row["verdict"] == "Met" and row["basis"] == "hidden", ("INV kế thừa", row))
ok(row["basis"] == "hidden" and row["blackbox"], row)

# ---------------------------------------------------------------- lint và plan
ok(ach.diagnosis_result("Kết quả: reproduced | could_not_reproduce | blocked\n") is None, "dòng mẫu")
ok(ach.diagnosis_result("```\nKết quả: reproduced\n```\nKết quả: blocked\n") == "blocked", "bỏ qua khối code")
ok(ach.contract_ac_kinds("- **AC-1** x [req] — Kiểm: api — y\n- **AC-2** z — Kiểm: unit\n") == {"AC-1": "api", "AC-2": "unit"})
_pea = ach.path_exists_at
ach.path_exists_at = lambda commit, p: p == "backend/tests/api/old"
for bad in ["--co", "-k x", "../etc", "tests/a.py;rm", "/abs"]:
    ok(ach.target_problems(bad, "backend", ["backend/tests/api/folders/**"], "c"), bad)
ok(ach.target_problems("tests/api/folders/test_x.py::t", "backend", ["backend/tests/api/folders/**"], "c") == [])
ach.path_exists_at = _pea

# ---------------------------------------------------------------- quyết định
dd = ach.RUNTIME / "decisions"
dd.mkdir(parents=True)
for name, d in {"A-ESC-1.yaml": {"work_item": "A", "scope": "work_item"},
                "B-ESC-1.yaml": {"work_item": "B", "scope": "project"},
                "W-ESC-1.yaml": {"work_item": "W", "scope": "work_item"},
                "D-ESC-1.yaml": {"work_item": "D", "scope": "project", "weakens_control": True}}.items():
    yaml.safe_dump(d, (dd / name).open("w"))
(ach.RUNTIME / "work/W").mkdir(parents=True)
ok(sorted(p.name for p in ach.decisions_view("W").iterdir()) == ["B-ESC-1.yaml", "W-ESC-1.yaml"])

# ---------------------------------------------------------------- waiver theo ach-policy
wst = {"task_type": "bug-fix", "acs": ["AC-1"], "invs": [], "base_commit": c0, "plan_version": 2}
ach.task_obligations = lambda s: {"REPRODUCTION": {}, "RULE_COVERAGE": {}}


def wv(f):
    try:
        ach.validate_waiver("W", wst, f)
        return True
    except ach.AchError:
        return False


ok(wv({"obligation": "REPRODUCTION", "reason": "r"}))
ok(not wv({"obligation": "RULE_COVERAGE", "reason": "r"}), "non-waivable theo policy")
ok(wv({"obligation": "CRITIC_INDEPENDENCE", "reason": "r"}))
ok(not wv({"ac": "AC-9", "reason": "r"}) and wv({"layer": "F", "reason": "r"}))

# ---------------------------------------------------------------- host_verdict
fdir = TMP / "sess" / "out"
fdir.mkdir(parents=True)
f = fdir / "findings.yaml"
prior = TMP / "prior"
prior.mkdir()
(prior / "findings.yaml").write_text("verdict: fail\nfindings:\n - {id: F1, severity: high}\n")
f.write_text("verdict: pass\nfindings: []\nprior: []\n")
ok(ach.host_verdict(ach.load_findings(f), prior, {})["verdict"] == "fail", "prior không nêu vẫn tính")
f.write_text("verdict: pass\nfindings: []\nprior: [{id: F1, status: fixed}]\n")
ok(ach.host_verdict(ach.load_findings(f), prior, {})["verdict"] == "pass")
f.write_text("verdict: pass\nfindings: []\ncoverage: {files_changed: 5, files_reviewed: 2}\n")
ok(ach.host_verdict(ach.load_findings(f), None, {})["verdict"] == "inconclusive", "coverage thiếu")
f.write_text("verdict: fail\nfindings:\n - {id: M1, severity: medium}\n - {id: M2, severity: medium}\n - {id: M3, severity: medium}\n")
hv_m = ach.host_verdict(ach.load_findings(f), None, {})
ok(hv_m["verdict"] == "pass" and hv_m["medium"] == ["M1", "M2", "M3"], ("medium không chặn", hv_m))
f.write_text("verdict: fail\nfindings:\n - {id: H1, severity: high}\n")
ok(ach.host_verdict(ach.load_findings(f), None, {"GHOST": "dropped"})["verdict"] == "fail", "probe ID ma không lật fail")

# ---------------------------------------------------------------- plan branch guard
W = "261220-FEAT-1-x"
pbase = commit({"README.md": "r\n"}, "base")
preq = commit({f"work/{W}/request.md": "req\n"}, "req")
pgood = commit({f"work/{W}/contract.md": "c\n", f"work/{W}/plan.yaml": "p\n"}, "plan")
ok(ach.plan_branch_guard(W, pbase, pgood, preq, ach.sha256("req\n")) == [], "hồ sơ hợp lệ")
pbad = commit({f"work/{W}/CLAUDE.md": "do evil\n", f"work/{W}/request.md": "changed\n"}, "bad")
errs = ach.plan_branch_guard(W, pbase, pbad, None, ach.sha256("req\n"))
ok(any("CLAUDE.md" in e for e in errs) and any("sha256" in e for e in errs), errs)

# ---------------------------------------------------------------- knowledge
unit = """---
schema_version: 3
id: INV-FOLDERS-001
type: invariant
title: Unique
module: folders
owner: backend
authority: human_decision
activation: {paths: ["backend/src/app/modules/folders/**"]}
retrieval: {mode: mandatory}
sources: [{kind: approved_decision, path: docs/x.md}]
enforced_by: [CHECK-BE-PYTEST]
---
# x
"""
bad_unit = unit.replace("INV-FOLDERS-001", "BR-FOLDERS-002").replace("authority: human_decision",
                                                                     "authority: current_source").replace(
    "owner: backend", "owner: ''").replace("type: invariant", "type: invariant")
kb = commit({"docs/x.md": "d", ".agent/checks/registry.yaml": "checks:\n  CHECK-BE-PYTEST: {kind: test, layer: C}\n",
             ".agent/behaviors/registry.yaml": "behaviors: {}\n",
             ".agent/knowledge/INDEX.md": "INV-FOLDERS-001\nBR-FOLDERS-0020\n",
             ".agent/knowledge/system/glossary.md": "# Glossary\n",
             ".agent/knowledge/folders/INV-FOLDERS-001.md": unit,
             ".agent/knowledge/folders/BR-FOLDERS-002.md": bad_unit}, "kb")
errs, _ = ach.kg_check(kb)
for frag in ["không khớp type", "owner rỗng", "authority có thẩm quyền", "BR-FOLDERS-002 chưa có trong"]:
    ok(any(frag in e for e in errs), (frag, errs))
ok(not any("glossary" in e for e in errs), "glossary không phải unit")
ok(not any("INV-FOLDERS-001" in e for e in errs), errs)
u1 = next(u for u in ach.kg_units(kb) if u["meta"].get("id") == "INV-FOLDERS-001")
ach.emit("knowledge", "KNOWLEDGE_APPROVAL_RECORDED", unit="INV-FOLDERS-001", digest=u1["digest"])
ok("INV-FOLDERS-001" in ach.kg_effective(kb))
ach.emit("knowledge", "KNOWLEDGE_APPROVAL_REVOKED", unit="INV-FOLDERS-001", digest=None)
ok("INV-FOLDERS-001" not in ach.kg_effective(kb), "revoke")

# ---------------------------------------------------------------- DAG: start node con, rebase
plan_c = commit({f"work/{W}/plan.yaml": "v1\n"}, "plan v1")
cand = commit({"backend/a.py": "a\n"}, "cand T1")
g("checkout", "-q", "-b", "side", plan_c)
plan2 = commit({f"work/{W}/plan.yaml": "v2\n"}, "plan v2")
g("checkout", "-q", "--detach", cand)
dst = {"plan_commit": plan2, "plan_version": 2, "base_branch": "main",
       "plan": {"nodes": [{"id": "T1"}, {"id": "T2", "depends_on": ["T1"]}]},
       "nodes": {"T1": {"status": "evidence_ready", "candidate_commit": cand}, "T2": {"status": "planned"}}}
start = ach.dependency_start(W, dst, "T2")
ok(ach.is_ancestor(plan2, start) and ach.is_ancestor(cand, start), "merge plan mới vào candidate cha")
dst["nodes"]["T1"]["status"] = "verify_failed"
raises(lambda: ach.dependency_start(W, dst, "T2"))

# ---------------------------------------------------------------- hidden: digest theo node, manifest, overlay
h = ach.VAULT / "hidden" / W
(h / "files/backend/tests/hidden/t1").mkdir(parents=True)
(h / "files/backend/tests/hidden/t1/test_a.py").write_text("import httpx\ndef test_a(): pass\n")
(h / "MANIFEST.yaml").write_text(yaml.safe_dump({"tests": [
    {"id": "HT-1", "node": "T1", "kind": "api", "check": "harness:be-blackbox-hidden", "covers": ["AC-1"],
     "path": "backend/tests/hidden/t1/test_a.py::test_a", "expect_on_base": "fail", "failure_signature": "404"}]}))
hst = {"plan": {"nodes": [{"id": "T1", "acceptance": ["AC-1"]}, {"id": "T2", "acceptance": ["AC-2"]}]},
       "acs": ["AC-1", "AC-2"], "invs": []}
snapdir, _ = ach.snapshot_hidden(W, TMP / "snap1")
d_t1 = ach.node_hidden_digest(snapdir, hst, "T1")
ok(ach.validate_manifest(hst, ach.load_manifest(snapdir), snapdir / "files") == [], "black-box hợp lệ")
(h / "files/backend/tests/hidden/t2").mkdir(parents=True)
(h / "files/backend/tests/hidden/t2/test_b.py").write_text("from app.main import app\n")
m = yaml.safe_load((h / "MANIFEST.yaml").read_text())
m["tests"].append({"id": "HT-2", "node": "T2", "kind": "api", "check": "harness:be-blackbox-hidden",
                   "covers": ["AC-2"], "path": "backend/tests/hidden/t2/test_b.py::test_b", "expect_on_base": "fail",
                   "failure_signature": "404"})
m["tests"].append({"id": "HT-3", "node": "T2", "kind": "api", "check": "harness:be-pytest-hidden",
                   "covers": ["AC-2"], "path": "backend/tests/hidden/t2/test_b.py::test_c", "expect_on_base": "fail",
                   "failure_signature": "404"})
(h / "MANIFEST.yaml").write_text(yaml.safe_dump(m))
snap2, _ = ach.snapshot_hidden(W, TMP / "snap2")
ok(ach.node_hidden_digest(snap2, hst, "T1") == d_t1, "thêm test cho T2 không đổi digest của T1")
errs = ach.validate_manifest(hst, ach.load_manifest(snap2), snap2 / "files")
ok(any("import app" in e for e in errs) and any("kind api phải dùng" in e for e in errs), errs)
(h / "files/backend/src").mkdir(parents=True)
(h / "files/backend/src/evil.py").write_text("x")
raises(lambda: ach.snapshot_hidden(W, TMP / "snap3"))
(h / "files/backend/src/evil.py").unlink()
o1, o2 = TMP / "o1/backend/tests/hidden", TMP / "o2/backend/tests/hidden"
o1.mkdir(parents=True)
o2.mkdir(parents=True)
(o1 / "same.py").write_text("1")
(o2 / "same.py").write_text("2")
raises(lambda: ach.overlay_files([TMP / "o1", TMP / "o2"], TMP / "ov"))

# ---------------------------------------------------------------- hidden e2e: manifest, môi trường fullstack, video
e2e_dir = h / "files/frontend/e2e/hidden/t1"
e2e_dir.mkdir(parents=True)
(e2e_dir / "support.ts").write_text("export const x = 1;\n")
(e2e_dir / "share.spec.ts").write_text('import { test, expect } from "ach-e2e";\nimport { x } from "./support";\n'
                                        'import fs from "node:fs";\n')
m = yaml.safe_load((h / "MANIFEST.yaml").read_text())
m["tests"] = [t for t in m["tests"] if t["id"] == "HT-1"] + [
    {"id": "HT-E", "node": "T1", "kind": "e2e", "check": "harness:fe-e2e-hidden", "covers": ["AC-1"],
     "path": "frontend/e2e/hidden/t1/share.spec.ts", "expect_on_base": "fail", "failure_signature": "toBeVisible"}]
(h / "MANIFEST.yaml").write_text(yaml.safe_dump(m))
snap_e, _ = ach.snapshot_hidden(W, TMP / "snap-e2e")
ok(ach.validate_manifest(hst, ach.load_manifest(snap_e), snap_e / "files") == [], "e2e hợp lệ")
(e2e_dir / "bad.ts").write_text('import { api } from "@/lib/api/client";\nimport y from "../../../../src/app/x";\n')
m["tests"].append({"id": "HT-F", "node": "T1", "kind": "unit", "check": "harness:fe-e2e-hidden", "covers": ["AC-1"],
                   "path": "frontend/e2e/hidden/t1/share.spec.ts::x", "expect_on_base": "fail",
                   "failure_signature": "x"})
(h / "MANIFEST.yaml").write_text(yaml.safe_dump(m))
snap_e2, _ = ach.snapshot_hidden(W, TMP / "snap-e2e2")
errs = ach.validate_manifest(hst, ach.load_manifest(snap_e2), snap_e2 / "files")
ok(any("'@/lib/api/client'" in e for e in errs) and any("src/app/x" in e for e in errs), errs)
ok(any("chỉ cho kind e2e" in e for e in errs) and any("không dùng '::'" in e for e in errs), errs)
shutil.rmtree(h / "files/frontend")
m["tests"] = [t for t in m["tests"] if t["id"] == "HT-1"]
(h / "MANIFEST.yaml").write_text(yaml.safe_dump(m))
svc = ach.bb_services("fullstack")
ok([x["name"] for x in svc] == ["backend", "frontend"] and ach.commands()["blackbox"]["fullstack"].get("e2e"))
ok(ach.bb_services("backend")[0]["port"] == 8765)
okst = {k: {"outcome": "pass"} for k in ("users", "health-backend", "health-frontend", "probe-db")}
ok(ach.bb_ready("fullstack", okst) and not ach.bb_ready("fullstack", {**okst, "probe-db": {"outcome": "fail"}}))
ok(not ach.bb_ready("fullstack", {k: v for k, v in okst.items() if k != "health-frontend"}))
ev_v = {"hidden": [
    {"id": "HT-E", "kind": "e2e", "outcome": "pass", "covers": ["AC-1"], "videos": [{"file": "a.webm", "sha256": "s1"}]},
    {"id": "HT-G", "kind": "e2e", "outcome": "fail", "videos": [{"file": "b.webm", "sha256": "s2"}]},
    {"id": "HT-H", "kind": "e2e", "outcome": "pass", "inherited": True, "videos": [{"file": "c.webm", "sha256": "s3"}]}]}
ok([v["sha256"] for v in ach.evidence_videos(ev_v)] == ["s1"], "chỉ video của test pass, không kế thừa")
c_e2e = ach.commands()["commands"]["fe-e2e-hidden"]
ok(ach.junit_cases_for({"path": "frontend/e2e/hidden/t1/share.spec.ts"}, c_e2e,
                       [{"classname": "e2e/hidden/t1/share.spec.ts", "name": "a", "file": ""}]) != [],
   "junit Playwright: classname là path tính từ frontend/")
vst = {"risk_class": "R1", "nodes": {"T1": {"start_commit": plan_c, "candidate_commit": cand}}}
ui_base = commit({"frontend/src/features/x/a.tsx": "1\n", "frontend/src/generated/api/m.ts": "1\n"}, "ui base")
ui_head = commit({"frontend/src/features/x/a.tsx": "2\n", "frontend/src/generated/api/m.ts": "2\n",
                  "frontend/src/features/x/a.test.tsx": "t\n"}, "ui head")
vst["nodes"]["T1"] = {"start_commit": ui_base, "candidate_commit": ui_head}
ok(ach.video_required(vst, "T1") == ["frontend/src/features/x/a.tsx"], ach.video_required(vst, "T1"))
ok(ach.video_required({**vst, "risk_class": "R0"}, "T1") == [], "dưới min_risk")

ok(ach.contract_ac_kinds("- **AC-7** [req] Hai người thấy nhau. Kiểm: e2e — video") == {"AC-7": "e2e"}, "Kiểm: e2e")

# ---------------------------------------------------------------- regression chỉ chạy khi đã chứa merged_commit
rdir = ach.VAULT / "regression" / "OLD"
(rdir / "files").mkdir(parents=True)
(rdir / "MANIFEST.yaml").write_text(yaml.safe_dump({"tests": [
    {"id": "HT-9", "check": "harness:be-blackbox-hidden", "path": "backend/tests/hidden/o/test.py::t",
     "merged_commit": cand}]}))
ok(len(ach.regression_tests({"backend"}, start)) == 1, "đã chứa thay đổi")
ok(ach.regression_tests({"backend"}, plan_c) == [], "base cũ: không chạy")

# ---------------------------------------------------------------- tên sandbox duy nhất
a1 = ach.sb_prefix({"work_item": "261220-FEAT-1-a", "item_id": "FEAT-1"})
a2 = ach.sb_prefix({"work_item": "261220-FEAT-1-b", "item_id": "FEAT-1"})
ok(a1 != a2 and not a1.startswith(a2) and not a2.startswith(a1), (a1, a2))

# ---------------------------------------------------------------- argparse
for argv in (["sandbox", "exec", "W", "--node", "T1", "--rebase"], ["kg-revoke", "U", "--reason", "r", "--by", "b"],
             ["approve", "W", "T1", "--by", "x", "--watched-videos"], ["smoke", "--only", "e2e", "--keep"],
             ["decide", "W", "ESC-0001", "A", "--scope", "project", "--weakens-control", "no", "--note", "n"],
             ["curate", "check", "W", "--candidate", "x", "--failure-signature", "E"]):
    try:
        ach.main(argv + ["--help"])
    except SystemExit as e:
        ok(e.code == 0, argv)

# ---------------------------------------------------------------- lint contract (git_show giả)
files = {}
_gs, _pe = ach.git_show, ach.path_exists_at
ach.git_show = lambda c, p, check=True: files.get(p)
ach.path_exists_at = lambda c, p: True
secs = "\n".join(f"## {x}\n- x [DEC-1]" for x in ach.CONTRACT_SECTIONS if x != "Acceptance criteria")
files["work/W/contract.md"] = secs + ("\n## Acceptance criteria\n- **AC-1** a [req] — Kiểm: api — b\n"
                                      "* **AC-2** sai dạng [DEC-1] — Kiểm: api — b\n"
                                      "- **AC-3** c [doc:backend/src/app/x.py] — Kiểm: unit — d\n")
files["work/W/decisions.md"] = "## DEC-1 [tech] q\nQuyết định: A\ndecided_by: operator\n"
errs = ach.lint_contract("W", "c", "feature")[0]
for frag in ["sai định dạng", "[req] nhưng", "code không phải tài liệu"]:
    ok(any(frag in e for e in errs), (frag, errs))
ach.git_show, ach.path_exists_at = _gs, _pe

# ---------------------------------------------------------------- evidence cho agent theo allowlist
evd = TMP / "EVID-1"
(evd / "logs").mkdir(parents=True)
for n_ in ("CHECK-A.log", "setup-backend.log", "hidden-HT-1.log", "bb-hidden-0.log", "hidden-setup-backend.log"):
    (evd / "logs" / n_).write_text("SECRET-HIDDEN" if "hidden" in n_ or n_.startswith("bb-") else "ok")
yaml.safe_dump({"checks": [{"id": "CHECK-A", "outcome": "pass", "log": str(evd / "logs/CHECK-A.log")}],
                "setup": {"backend": {"outcome": "pass", "log": str(evd / "logs/setup-backend.log")},
                          "hidden-backend": {"outcome": "pass", "log": str(evd / "logs/hidden-setup-backend.log")}},
                "hidden": [{"id": "HT-1", "covers": ["AC-1"], "outcome": "pass", "log": "/x", "exit_code": 0}]},
               (evd / "evidence.yaml").open("w"))
view = ach.filtered_evidence(evd, TMP / "evview")
names = sorted(p_.name for p_ in (view / "logs").iterdir())
ok(names == ["CHECK-A.log", "setup-backend.log"], names)
ok("SECRET-HIDDEN" not in "".join(p_.read_text() for p_ in view.rglob("*") if p_.is_file()), "không lộ log ẩn")

# ---------------------------------------------------------------- MERGED theo tree
mst = {"work_item": W, "base_branch": "main", "nodes": {"T1": {"status": "delivered"}}}
g("checkout", "-q", "main")
landed = commit({"backend/feature.py": "f\n"}, "landed")
mst["nodes"]["T1"]["delivered_tree"] = ach.tree_of(landed)
ach.ensure_staging = lambda: R
subprocess.run(["git", "update-ref", "refs/remotes/origin/main", landed], cwd=R, check=True)
fields = {"node": "T1", "commit": landed}
ach.validate_merged(mst, fields)
ok(fields["tree"] == ach.tree_of(landed))
extra = commit({"backend/other.py": "o\n"}, "extra")
subprocess.run(["git", "update-ref", "refs/remotes/origin/main", extra], cwd=R, check=True)
raises(lambda: ach.validate_merged(mst, {"node": "T1", "commit": extra}))

# ---------------------------------------------------------------- waiver sau freeze, baseline theo node
WW = "W-WAIVE"
ach.emit(WW, "WAIVER", layer="K", reason="không có runner", plan_version=1)
ach.emit(WW, "WAIVER", ac="AC-1", reason="r", plan_version=1)
ok(ach.waived(WW, "layer", "K", 2) and not ach.waived(WW, "ac", "AC-1", 2), "waiver tầng giữ qua replan, ac thì không")
ach.emit(WW, "WAIVER", obligation="REPRODUCTION", reason="r")
ok(ach.waived_since_freeze(WW, "obligation", "REPRODUCTION"))
ach.emit(WW, "PLAN_APPROVED", plan_commit="x")
ok(not ach.waived_since_freeze(WW, "obligation", "REPRODUCTION"), "waiver plan trước không áp sang plan mới")
bst = {"plan_commit": "P1"}
ach.emit(WW, "HIDDEN_BASELINE", plan_commit="P1", node_digests={"T1": "d1", "T2": "d2"},
         node_results={"T1": "pass", "T2": "fail"}, result="fail")
ok(ach.baseline_ok_for(WW, bst, "T1", "d1") and not ach.baseline_ok_for(WW, bst, "T2", "d2"))
ok(not ach.baseline_ok_for(WW, bst, "T1", "other"), "digest khác")

# ---------------------------------------------------------------- credential: che và chặn
os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = "sk-ant-oat01-TESTTOKENVALUE0123456789abcdef"
ach.cfg = lambda: {"auth_env_var": "CLAUDE_CODE_OAUTH_TOKEN", "template": "t"}
ok(ach.has_secret("x sk-ant-oat01-TESTTOKENVALUE0123456789abcdef y"))
ok("TESTTOKENVALUE" not in ach.mask_text("token=sk-ant-oat01-TESTTOKENVALUE0123456789abcdef"))
leak = TMP / "leak-src"
leak.mkdir()
(leak / "handoff.md").write_text("status: done\ntoken sk-ant-oat01-TESTTOKENVALUE0123456789abcdef\n")
ach.safe_copytree(leak, TMP / "leak-dst")
ok("TESTTOKENVALUE" not in (TMP / "leak-dst/handoff.md").read_text(), "che khi chép output agent")
ok("TESTTOKENVALUE" not in (ach.read_agent_text(leak / "handoff.md", leak) or ""), "che khi đọc")
g("checkout", "-q", "main")
sb = commit({"backend/s.py": "x=1\n"}, "s base")
sh = commit({"backend/s.py": "TOKEN='sk-ant-oat01-TESTTOKENVALUE0123456789abcdef'\n"}, "s leak")
gd = ach.run_guard({"plan": {"nodes": [{"id": "T1", "allowed_paths": ["backend/**"]}]}}, "T1", sb, sh, {})
ok(any(v["kind"] == "secret_in_diff" for v in gd["violations"]), gd["violations"])
del os.environ["CLAUDE_CODE_OAUTH_TOKEN"]

print(f"OK {N} assertions  ({TMP})")
shutil.rmtree(TMP, ignore_errors=True)
