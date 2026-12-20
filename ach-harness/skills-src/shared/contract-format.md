# Định dạng work/<WID>/contract.md và decisions.md

`ach plan-check` và `ach freeze` lint hai file này trên host. Lỗi lint là chặn freeze. Lint đọc **từng dòng**:
mỗi AC, INV, giả định nằm trọn trên một dòng.

## contract.md

```markdown
# <WID>: <tiêu đề ngắn>

## Mục tiêu
<1–3 câu nói về kết quả cho người dùng> [req]

## Nguồn
- [req] work/<WID>/request.md: lời người vận hành (host ghi lúc ach new; bạn không sửa file này)
- [DEC-1] work/<WID>/decisions.md
- [doc:docs/database_decisions/x.md#tieu-de] <mô tả ngắn>
- [K:INV-PAY-002] knowledge unit đã duyệt
- [test:backend/tests/api/folders/test_folders.py::test_list] hành vi đang có test bảo vệ

## Acceptance criteria
- **AC-1** [req][DEC-2] Khi <ngữ cảnh>, <hành động> thì <kết quả quan sát được>. Kiểm: api — PATCH /folders/{id} trả 200 và GET đọc lại tên mới.
- **AC-2** [DEC-3] Thành viên organization khác gọi PATCH thì nhận 404 và tên không đổi. Kiểm: api — đối chứng: chủ sở hữu đổi được.

## Invariant phải giữ
- **INV-1** [doc:backend/AGENTS.md#11-tenant-isolation-theo-organization_id] Mọi truy vấn lọc theo organization_id.

## Hành vi hiện tại cần giữ
- [code:backend/src/app/modules/folders/service.py#L88] Tên folder được trim khoảng trắng hai đầu.

## Non-goals
- [DEC-4] Không hỗ trợ đổi tên hàng loạt.

## Giả định
- [assumption] G1: độ dài tên tối đa giữ nguyên 255. Chấp nhận: DEC-5
- [assumption] G2: hai người đổi tên cùng lúc thì người sau thắng. Chấp nhận: DEC-5

## Câu hỏi còn mở
- Không có.

## Corner sweep
| Thành phần | Bề mặt | Điều kiện | Xử lý |
| --- | --- | --- | --- |
| PATCH /folders/{id} | Danh tính, tenant | Quyền theo đối tượng | AC-2 |
| PATCH /folders/{id} | Đồng thời | Hai người đổi tên cùng lúc | G2 |
```

### Quy tắc mà lint kiểm
1. Có đủ các mục `##`: Mục tiêu, Nguồn, Acceptance criteria, Invariant phải giữ, Non-goals, Giả định, Câu hỏi
   còn mở, Corner sweep; refactor thêm "Hành vi hiện tại cần giữ"; migration thêm "Kế hoạch migration";
   security-patch thêm "Ràng buộc bảo mật". Mục rỗng ghi đúng một dòng `- Không có.` (cả dòng chỉ có vậy; câu dài
   có chữ "Không có" ở đầu vẫn bị coi là dòng nội dung). "Hành vi hiện tại cần giữ" (refactor), "Kế hoạch migration"
   và "Ràng buộc bảo mật" phải có ít nhất một dòng thật.
2. Dòng AC và INV viết **đúng** dạng `- **AC-n** …` / `- **INV-n** …` (gạch đầu dòng `-`, ID in đậm, không dấu hai
   chấm trong phần in đậm). `* **AC-6**`, `1. **AC-6**`, `**AC-6:**` là lỗi lint, không bị bỏ qua.
   Mỗi dòng AC/INV và mỗi dòng trong Non-goals có ít nhất một tag nguồn:
   `[req]`, `[DEC-n]`, `[doc:<path>#<anchor>]`, `[K:<ID>]`, `[test:<path>::<name>]`. `[K:<ID>]` phải là unit
   **effective** (có trong `.agent/knowledge/` ở plan commit và đã có `ach kg-approve`); candidate, codekb hay unit
   chưa duyệt không phải nguồn.
3. Mỗi dòng AC có `Kiểm:` theo sau là một trong `api | unit | e2e | command | migration | manual`.
4. `[code:<path>#L<n>]` chỉ nằm trong "Hành vi hiện tại cần giữ".
5. `[assumption]` chỉ nằm trong "Giả định", mỗi dòng có mã `Gn:` và `Chấp nhận: DEC-n` (DEC đó có
   `decided_by: operator`). Bảng Corner sweep tham chiếu giả định bằng mã `Gn`.
6. Mọi `DEC-n` được nhắc tồn tại trong decisions.md và đã có trả lời. Mọi `doc:` và `test:` path tồn tại.
   `[doc:work/…]` chỉ được trỏ tới `work/<WID>/decisions.md`: diagnosis, impact, plan, candidate, codekb
   **không phải nguồn**. `[doc:]` không trỏ vào code (`backend/src/`, `frontend/src/`, file `.py/.ts/.tsx/.js/.sql`)
   hay `.agent/knowledge/` (unit dẫn bằng `[K:<ID>]`). `[test:]` chỉ là test có sẵn trong repo, không phải probe
   (`work/`), `.agent/` hay hidden test.
   `[req]` chỉ hợp lệ khi work item có `request.md` do host ghi (`ach new --request…`).
7. ID AC và INV không trùng và không đánh số lại (bỏ một AC thì ghi `- ~~AC-3~~ bỏ: DEC-7`; AC mới lấy số tiếp).
8. Không còn `[NEEDS CLARIFICATION`, `TODO`, `TBD`, `???`, `<placeholder>`.
9. "Câu hỏi còn mở" là `- Không có.` hoặc mọi dòng (gạch đầu dòng hay đánh số) có `(không chặn)`.

### Quy tắc mà lint không kiểm được (plan-review kiểm)
- `[req]` chỉ dành cho lời người vận hành trong `request.md` (phần trước `## Tài liệu kèm`). Điều lấy từ tài
  liệu dán kèm phải qua một DEC do người xác nhận.
- Tag phải thực sự ủng hộ khẳng định; `decided_by: source:<ref>` phải mở `<ref>` ra là thấy đúng điều đó.
- `Kiểm: command | migration | manual` hiện không có runner cho hidden test: ở risk ≥ R1 AC đó cần
  waiver lúc review. Ưu tiên hạ xuống `api` hoặc `unit`; không hạ được thì nói vì sao trong AC.
- `Kiểm: e2e` chạy bằng Playwright trên app thật (backend + frontend build), verifier quay video làm bằng chứng
  nghiệm thu. Dùng cho hành vi chỉ thấy trên giao diện hoặc cần hai người dùng cùng lúc. AC e2e phải nêu **nhãn hoặc
  vai trò của phần tử** người dùng tương tác và điều thấy được (vd. nút "Chia sẻ trong tổ chức", tin nhắn hiện bên
  người kia trong 5 giây), vì hidden test viết trước khi UI tồn tại. Node đổi `frontend/src/**` từ R1 cần ít nhất
  một AC `Kiểm: e2e`, nếu không thì review đòi `WAIVER obligation=ACCEPTANCE_VIDEO`.

## decisions.md

```markdown
# Quyết định: <WID>

## DEC-1 [domain] Tên folder có phải duy nhất trong cùng folder cha không?
Bối cảnh: router hiện không kiểm; docs/ không nói. Code cho phép trùng (service.py#L88).
Phương án: A. Duy nhất, không phân biệt hoa thường · B. Duy nhất, phân biệt hoa thường · C. Cho phép trùng
Khuyến nghị: A, vì giao diện hiển thị theo tên.
Trả lời (nguyên văn): "A, nhưng chỉ trong cùng folder cha"
Quyết định: A, phạm vi trong cùng folder cha
decided_by: operator
Ngày: 2026-12-19
Đề xuất thành BR: có
```

- Nhãn `[domain]`, `[tech]` hoặc `[security]` sau ID là bắt buộc.
- `decided_by`: `operator`, `operator-delegated` (chỉ cho `[tech]`), hoặc `source:<ref>`.
- Câu đã hỏi mà chưa có trả lời: ghi ngay với `Quyết định: (chờ)` và **không** có `decided_by`. Lint chặn
  freeze cho tới khi có trả lời; phiên sau đọc file này trước, không hỏi lại câu đã có trả lời.
- `operator-delegated` không bao giờ đi cùng `Đề xuất thành BR: có`.
