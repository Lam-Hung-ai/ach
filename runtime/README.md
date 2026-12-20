# runtime

Dữ liệu chạy của ACH. Chỉ `ach` (code tin cậy trên host) ghi vào đây, trừ `work/<WID>/handoff/`
(executor ghi qua mount) và `work/<WID>/sessions/*/out/` (critic, summary, retro ghi). Host đọc các file agent
ghi như dữ liệu không tin cậy: chỉ file thường, bỏ symlink.
Không commit vào git (`.gitignore` của repo gốc loại `runtime/*`), nhưng cũng **không được xóa**: event và evidence là
nguồn sự thật. Mọi lần đọc event đều kiểm chuỗi hash; sửa tay một dòng là mọi gate dừng.

```
events/<WID>.jsonl              event chỉ-thêm, seq + chuỗi hash
events/knowledge.jsonl          KNOWLEDGE_APPROVAL_RECORDED (ach kg-approve), KNOWLEDGE_APPROVAL_REVOKED (ach kg-revoke)
events/bootstrap-<module>-<ts>.jsonl  quyết định curate của một phiên knowledge-bootstrap
evidence/EVID-xxxx/             evidence.yaml, snapshot.yaml, logs/ (mode: candidate | baseline | merge)
snapshots/SNAP-xxxx.yaml        snapshot manifest của mỗi lần verify
decisions/<WID>-<ESC>.yaml      quyết định escalation kèm scope, weakens_control (ach decide); planner của chính WID thấy
                                mọi quyết định của nó, planner item khác chỉ thấy project/module không nới kiểm chứng
reviews/                        báo cáo review harness (người đọc)
bootstrap/<module>/<ts>/        knowledge bootstrap: repo clone, session/out (curate: bootstrap:<module>/<ts>)
work/<WID>/request.md           yêu cầu do host ghi (ach new)
work/<WID>/state.yaml           trạng thái work item và node
work/<WID>/handoff/<node>/      handoff.md, report.md, attestations.yaml, candidates/ của executor
work/<WID>/feedback/<node>/     context.md (unit mandatory), phản hồi verifier và critic đã lọc (executor đọc)
work/<WID>/guard/               kết quả guard theo commit
work/<WID>/review/<node>.yaml   gate.yaml do ach review ghi (summary đọc)
work/<WID>/review/plan-review-<commit>.yaml  findings plan-review chụp lúc freeze (gate đọc bản này)
work/<WID>/hidden-locked/<node>/ bản chụp hidden khóa khi node bắt đầu (verify so digest; promote-hidden lấy từ đây)
work/<WID>/verify/hidden-input-*/ bản chụp hidden cho từng lần baseline/verify/merge-check
work/<WID>/sessions/            thư mục làm việc của plan-review, hidden-writer, critic, summary, retro
work/<WID>/escalations/ESC-xxxx/ facts.yaml, session/, card.yaml, decision.yaml, candidate.md
work/<WID>/retro-bundle/        bundle đã lọc cho retro (ach mine)
work/<WID>/trees/, verify/, probes/, curate/   cây code xuất ra và bản chụp output agent (xóa được, ach rm)
staging/<project>/              staging clone: nguồn của mọi sandbox --clone
index/                          (P1) kg.sqlite, dựng lại được
```

Candidate (của executor, retro, escalation, bootstrap) nằm ở đây, không ở `.agent/candidates/` như tài liệu thiết
kế: lệch có chủ đích để agent không ghi được vào repo dự án. Chưa có backup hay object lock cho thư mục này.
