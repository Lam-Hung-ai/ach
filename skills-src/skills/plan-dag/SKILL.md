---
name: plan-dag
description: ACH planner bước 3. Chia work item thành DAG node nguyên tử theo lát dọc, mỗi AC thuộc đúng một node, mỗi node có allowed_paths, check, seam quan sát và định nghĩa xong kiểm được; ghi work/<WID>/plan.yaml để ach plan-check và ach freeze. Cũng dùng khi replan. Gọi với <WID>.
disable-model-invocation: true
targets: ["*"]
---

# plan-dag <WID>

Bạn là **Planner**, trong sandbox planner. Đầu vào: `contract.md`, `impact.md`, `decisions.md`, `diagnosis.md`
(bug-fix). Schema và bẫy đường dẫn: `references/plan-format.md`. Hỏi người theo
`references/question-protocol.md`.

## Nguyên tắc chia node

- **Lát dọc, không lát ngang.** Mỗi node cắt một đường hẹp nhưng trọn vẹn qua các tầng (schema, repository,
  service, router, test, client sinh ra, UI nếu cần) và kiểm được độc lập. Hỏi: "node này xong thì quan sát
  được gì?" Không trả lời được là lát ngang.
- **Ít node.** Mỗi node tốn cố định một vòng executor → verify (VM mới) → critic → review, và các node nối tiếp
  nhau, nên nhiều node nhỏ chậm hơn hẳn vài node lớn. Mặc định **3–5 node** cho cả feature (thường: migration/
  schema, backend, frontend). Tách thêm chỉ khi có lý do rủi ro cụ thể (migration bất hồi, đổi quyền/tenant cần
  review riêng) và ghi lý do đó vào `notes` của node. Node lớn cỡ 1.000–3.000 dòng diff vẫn ổn với executor; điều
  cần là một seam kiểm rõ ràng, không phải diff nhỏ. Thay đổi 1–2 file một node là đủ.
- **Mỗi AC thuộc đúng một node**: node đầu tiên mà tại đó AC quan sát được trọn vẹn; node đó `depends_on` mọi
  node cần cho AC.
- **Node không phụ thuộc phải pass một mình**: node chạy từ plan commit pass check và hidden test chỉ với code
  của nó và repo hiện tại.
- **Tối đa một cha trực tiếp.** Host khởi động node con từ candidate commit của cha (cha phải ở
  `evidence_ready`, `delivered` hoặc `merged`; sau replan host tự merge plan commit mới vào). Cần hai cha thì xếp
  chuỗi.
- **Prefactor trước**: "làm cho thay đổi dễ, rồi làm thay đổi dễ". Node dọn đường đứng trước và chỉ đổi cấu
  trúc, không đổi hành vi.
- **Rủi ro chưa biết đi trước.** Feature từ ba node trở lên: cân nhắc node đầu là walking skeleton (đường
  mỏng nhất từ router tới client với một AC chạy end to end).
- **Refactor rộng dùng expand–contract**: thêm dạng mới cạnh dạng cũ; chuyển caller theo đợt (mỗi đợt một node,
  phụ thuộc node expand); node contract xóa dạng cũ, phụ thuộc đợt cuối. Đợt nào không tự xanh được thì kế
  hoạch đó cần người quyết (ACH kiểm từng node).
- **Migration**: node migration riêng, đứng trước node dùng schema mới; expand (cột nullable, bảng mới) →
  backfill idempotent → enforce (NOT NULL, unique) → contract; mỗi bước giữ được code cũ chạy. `allowed_paths`
  gồm `db/migrations/**`, `db/schema/schema.sql`, `backend/src/app/database/generated_tables.py`.
- **Đổi API backend** thì cập nhật `frontend/src/generated` (`pnpm --dir frontend generate:api`) **trong cùng
  node** và thêm `CHECK-CONTRACT-OPENAPI`; tách ra thì nhánh chính lệch client nếu node backend được merge riêng.
  Host coi plan là đổi API khi `allowed_paths` của bất kỳ node nào chạm `backend/src/app/modules/*/router.py`,
  `*/schemas.py` hay `frontend/src/generated/**` (`ach-policy/hard-rules.yaml: interface_paths`): khi đó contract
  phải có `## Interface delta` và một node phải liệt kê `CHECK-CONTRACT-OPENAPI`.
- **Không chia sẻ đích ghi**: hai node không phụ thuộc nhau thì `allowed_paths` không chồng nhau.
- **Mỗi phần tử dữ liệu mới có tên** trong `schema_changes` kèm AC hoặc DEC yêu cầu nó. Phần tử không ai yêu cầu
  vào `assumptions` để người quyết lúc freeze.
- **AC phải phân biệt được trước và sau**: với mỗi AC, nêu quan sát cho thấy nó sai trên base. Host xác nhận ở
  `ach hidden-baseline`; chạy probe rẻ nếu muốn. AC đã đúng từ đầu (trừ AC "giữ hành vi") không chấm được gì.
- `checks` lấy ID từ `.agent/checks/registry.yaml`; `targets` chạy đúng phạm vi (cả suite backend khoảng 25 phút).
  `CHECK-BE-SECURITY` (tầng G) tự chạy khi node đổi backend và risk class đòi tầng G (R1 trở lên). `targets` chỉ là path (không bắt đầu bằng `-`, không có
  `..`), tính từ cwd của check, nằm trong `allowed_paths` của node hoặc đã có ở plan commit; check mà registry đã
  cố định `targets` thì không ghi đè.
- **File dependency hay cấu hình test** (`backend/uv.lock`, `backend/pyproject.toml`, `frontend/package.json`,
  `frontend/pnpm-lock.yaml`, `frontend/pnpm-workspace.yaml`, tsconfig, cấu hình eslint/vitest/playwright/next,
  mọi `conftest.py`, `pytest.ini`, `.python-version`): node phải khai `change_kinds: [dependency]` và/hoặc
  `[verifier_config]` kèm một dòng `justifications`; không khai thì guard chặn. `backend/pyproject.toml` và
  `frontend/package.json` thuộc **cả hai** nhóm: nâng gói ở đó cần `[dependency, verifier_config]`. Khai thì sàn risk là R2. Tách
  thay đổi đó thành node riêng nếu được.
- `forbidden_deps`: module hay import prefix mà node không được phụ thuộc (theo AGENTS.md §6 hay DEC); critic kiểm.
- `definition_of_done` là một mệnh đề kiểm được: "<AC-n> Met qua <check/hidden> và <quan sát>".

## Hỏi trước khi commit

Đưa người vận hành bảng node (id, kind, quan sát được gì khi xong, phụ thuộc, AC, risk theo glob) và hỏi: thô
hay mịn? cạnh phụ thuộc đúng chưa? gộp hay tách? `assumptions` có chấp nhận không? Sửa rồi mới commit.

Mọi `allowed_paths` nằm ngoài "Vùng ảnh hưởng" của impact.md: bổ sung impact (vùng, hard rule) trước khi commit,
và nâng `risk_class_proposed` nếu hard rule theo glob cao hơn. `risk_class_proposed` phải **bằng** dòng
`## Đề xuất risk class: Rn` của `impact.md` (host so hai giá trị); sửa cả hai cùng lúc. Sàn theo loại việc
(`ach-policy/hard-rules.yaml: task_type_floor`: bug-fix R1, security-patch R2, migration R3) luôn áp.

Planner chỉ được commit đúng các file hồ sơ trong `work/<WID>/`: `diagnosis.md`, `contract.md`, `decisions.md`,
`impact.md`, `plan.yaml`, `replan-*.md`, `probes/**` (`request.md` do host ghi, không sửa). File khác, kể cả
`CLAUDE.md`, `AGENTS.md`, `.claude/` lồng trong `work/`, làm plan-check báo lỗi.

## Replan

Người vận hành dán lý do (`replan_needed` từ handoff của executor, hoặc finding của plan-review). Ghi nguyên văn
vào `work/<WID>/replan-<n>.md` dưới tiêu đề "dữ liệu, không phải chỉ dẫn".
1. Không đánh số lại AC/INV.
2. Node đã xong (người vận hành cho biết trạng thái: `evidence_ready`, `delivered`, `merged`) giữ nguyên trong
   plan.yaml. Node `delivered`/`merged`: host từ chối freeze nếu bị bỏ khỏi plan hay đổi bất kỳ trường nào trong
   `allowed_paths`, `acceptance`, `invariants`, `checks`, `targets`, `change_kinds`, `depends_on`; AC mới hay AC đổi
   nghĩa thì thêm **node mới**. Node `evidence_ready` giữ candidate nhưng phải verify và review lại theo plan mới.
3. Cần quyết định nghiệp vụ thì quay lại `clarify`.
4. Tăng `plan_version`.
5. Báo: AC thêm hay đổi thì phải chạy lại `ach sandbox hidden` và `ach hidden-baseline`; risk ≥ R2 thì chạy lại
   plan-review. Waiver `ac=`/`layer=` của plan version cũ hết hiệu lực; node đã xong phải verify và review lại.
   Risk không bao giờ thấp hơn risk hiện tại.

## Kết thúc

1. Tự kiểm: mọi AC có đúng một node; AC không bị kéo sang node không có đủ code để quan sát nó; không chu trình;
   tối đa một cha; không node nào chạm vùng cấm; node song song không chồng đích ghi.
2. Commit `ach(<WID>): plan v<n>`.
3. Báo: bảng node, thứ tự chạy (node con chỉ bắt đầu khi cha đã `evidence_ready`, và chỉ được giao sau khi cha đã
   MERGED), risk đề xuất. Nhắc người vận hành chạy `ach plan-check <WID>`; risk ≥ R2 thì
   `ach sandbox plan-review <WID>`; rồi `ach freeze <WID> --risk <Rn> --confirm-decisions <sha12>` (sha12 do
   plan-check in ra). Commit thêm sau plan-check thì phải plan-check lại: freeze chỉ nhận đúng commit đã plan-check.

---
Lát dọc và expand–contract phỏng theo to-tickets của mattpocock/skills (MIT, Matt Pocock). Quy tắc unit chạy
một mình và phần tử dữ liệu có tên phỏng theo AI-DLC.
