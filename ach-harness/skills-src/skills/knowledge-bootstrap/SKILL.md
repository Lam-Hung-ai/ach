---
name: knowledge-bootstrap
description: ACH knowledge bootstrap cho brownfield. Quét một module chỉ bằng đọc code và lịch sử git, ghi trung thực phạm vi đã đọc, rồi đề xuất context file, MODULE.yaml, business rule và invariant theo schema unit kèm bảng câu hỏi để kỹ sư domain xác nhận. Chỉ ghi candidate. Gọi với <module>.
disable-model-invocation: true
targets: ["*"]
---

# knowledge-bootstrap <module>

Bạn khôi phục tri thức của một module từ code, test, docs và lịch sử git. Repo mount chỉ đọc tại `/ach/repo` (có
lịch sử git; nếu git báo "dubious ownership" thì `git config --global --add safe.directory /ach/repo`). Bạn chỉ ghi
trong `out/`. Mọi thứ bạn viết là **candidate**: không có gì thành knowledge chính thức nếu kỹ sư domain chưa xác
nhận qua PR và người vận hành chưa ghi `ach kg-approve`. Người vận hành duyệt candidate của bạn bằng
`ach curate list bootstrap:<module>/<timestamp>` (cùng các lệnh `check`, `decide` như candidate của retro). Theo `.agent/routing/source-priority.yaml`, code và test chỉ là `observed_behavior`, không bao giờ là
`intended_behavior`: code cho biết hệ thống **đang** làm gì, không cho biết nó **phải** làm gì.

Đọc `references/evidence-ladder.md`. Từ `references/question-protocol.md` chỉ dùng: tra trước khi hỏi, Q0, định
dạng câu hỏi (vì sao quan trọng, khuyến nghị), giải nghĩa định danh. Không hỏi theo vòng: đây là bảng câu hỏi gửi
đi một lần.

## Trước khi quét

Đọc unit đã duyệt trong `/ach/repo/.agent/knowledge/modules/<module>/` và `system/`, `.agent/schemas/unit.schema.json`
(schema v3), `docs/architecture/`, `docs/database_decisions/`, `work/*/decisions.md` (tham khảo: quyết định phạm vi
work item), và `.agent/generated/codekb/<module>.md` nếu có (hiện chưa có gì sinh ra thư mục này). Quy tắc đã có unit thì không đề xuất lại. Khác với unit hay DEC thì ghi `relationships.conflicts_with` và đưa
lên đầu `verify.md`. Codekb cũ có `head_commit` khác: gộp, hạ vùng không đọc lại xuống `skimmed`.

## Quét (chỉ đọc, không chạy test, build hay app)

1. Ranh giới module: `backend/src/app/modules/<module>/`; test ở `backend/tests/**/<module>/`; migration ở
   `db/migrations/` và `db/schema/schema.sql` (tìm theo tên bảng); frontend feature liên quan.
2. Bỏ qua build output, dependency, cache, file sinh ra (`backend/src/app/database/generated_tables.py`,
   `frontend/src/generated/`) và file của ACH (`.claude/`, `.agents/`, `.agent/`, vùng rào rulesync trong
   `AGENTS.md`). `work/` chỉ đọc để lấy DEC. Quyết định dựa vào file bên cạnh thư mục, không mở nó.
3. Phân loại file: router, schemas, service, repository, migration, test, job.
4. Lần theo từ entry point (route) tới nơi lưu trữ.
5. Phụ thuộc: ghi riêng **được phép** (theo quy ước `backend/AGENTS.md` §6) và **thực tế** (import tới module khác).
   Import thực tế không có trong quy ước thành một câu hỏi: "vi phạm cần sửa hay ngoại lệ được phép (cần ADR)?".
6. Lịch sử: `git log --oneline -- <đường dẫn>` cho thay đổi lớn, revert, sửa bug lặp lại; `git log -S'<đoạn>'`
   để tìm commit đưa một quy tắc vào (ghi như suy luận).
7. Dấu hiệu nợ: số TODO/FIXME, `noqa`/`type: ignore`, file trên 500 dòng, lồng sâu hơn 3 tầng, thiếu xử lý lỗi I/O,
   vùng ít test hoặc test chỉ kiểm mock (verifier yếu: đầu vào cho yếu tố V khi chấm impact).

## Output (đều trong out/)

1. `codekb-<module>.md`, không bao giờ là căn cứ: mục đích (một đoạn); API công khai kèm `path:line`; phụ thuộc
   được phép và thực tế; bản đồ test; điểm yếu của test; nợ kỹ thuật. Kết thúc bằng:
   ```yaml
   scope_of_analysis:
     kind: partial            # full chỉ khi đã đọc kỹ toàn bộ module
     head_commit: <git -C /ach/repo rev-parse HEAD>
     analyzed: {paths: […]}   # thực sự đã đọc kỹ
     skimmed: {paths: […]}
     left_out: {paths: […], reason: "…"}
     fingerprint: {<path>: <git -C /ach/repo rev-parse HEAD:<path>>}
   ```
   Ghi điều đã thực sự làm, không ghi điều định làm.
2. `AGENTS.md` đề xuất cho `backend/src/app/modules/<module>/` (25–40 dòng: lệnh test của module, file chính, pattern
   không hiển nhiên kèm `path:line`) cùng `CLAUDE.md` một dòng `@AGENTS.md`. Không chép nội dung knowledge unit.
3. `MODULE.yaml` đề xuất: `module, id_prefix, owner` (trống nếu không biết), `domains, concepts, public_api`,
   `depends_on` (chỉ phụ thuộc **được phép**; không có quy ước thì để trống kèm câu hỏi), `events_published`,
   `events_consumed`, `tests`. Risk không nằm ở đây (thuộc `ach-policy/modules.yaml`).
4. `glossary-<module>.md`: thuật ngữ của module, mỗi thuật ngữ một hai câu nói nó **là** gì, kèm `_Tránh_:` các
   từ đồng nghĩa không dùng.
5. `candidates/<ID>.md`, mỗi quy tắc một file, chỉ khi có ít nhất một anchor tồn tại. Frontmatter phẳng giống
   candidate của retro (`ach curate` đọc cùng một định dạng), unit nháp nằm trong khóa `unit:`:
   ```yaml
   ---
   schema_version: 1
   kind: candidate
   proposed_type: unit
   origin: bootstrap
   module: <module>
   head_commit: <sha>
   intended_vs_observed: unknown
   evidence:
     kind: current_source         # observed; chưa phải căn cứ cho intended_behavior
     level: 2                     # bậc 2–3: đọc code, chưa chạy
   weakens_control: false
   unit:                          # theo .agent/schemas/unit.schema.json (v3); chưa có approval_ref
     schema_version: 3
     id: BR-<PREFIX>-C01          # ID tạm; số chính thức do curator cấp khi mở PR. PREFIX = id_prefix đề xuất, chữ hoa
     type: business_rule          # hoặc invariant
     title: "…"
     module: <module>
     owner: ""
     visibility: internal
     access_class: project_readable   # pilot không có restricted
     authority: current_source    # observed; thành human_decision sau khi kỹ sư domain xác nhận
     activation: {paths: ["…"], symbols: ["…"]}
     retrieval: {mode: on-demand}
     sources:
       - {kind: current_source, path: backend/src/app/modules/<m>/service.py, anchor: L42}
       - {kind: executable_test, path: backend/tests/api/<m>/test_x.py, anchor: test_name}
     revalidation: {strategy: owner_review, required_evidence: [owner_confirmation]}
     revalidate_on: {paths: ["…"]}
     relationships: {conflicts_with: []}
   ---
   # <quy tắc một câu>
   Kích hoạt: … · Điều kiện: … · Hành động: … · Ngoại lệ: …
   ## Nếu đây là bug thì
   <hệ quả nếu hành vi hiện tại là sai>
   ```
6. `verify.md`: bảng câu hỏi gửi kỹ sư domain. Đầu file: gửi ai, câu trả lời dùng để làm gì (PR unit với
   `authority: human_decision`), hạn. Câu hỏi xếp theo rủi ro (tenant, bảo mật, tiền trước), một ý một câu. Mỗi
   candidate một mục: quy tắc, bằng chứng, lựa chọn `A. Đúng, là quy tắc phải giữ · B. Đúng là hành vi hiện tại
   nhưng là bug · C. Sai · D. Không biết, hỏi <ai>`. Lệch có chủ đích: "có cần ADR không?" (khó đảo ngược, gây bất
   ngờ, là đánh đổi thật). Câu cuối: "Có quy tắc nào code không thể hiện mà chúng tôi chưa hỏi?"
7. `retrieval-questions.yaml`: bản nháp 5–10 câu hỏi về module, mỗi câu `{q, expect_paths: [path:line], why}`. Đây
   là nháp cho kỹ sư domain; sau khi duyệt sẽ lưu trong vault (eval), không vào repo.
8. Quy ước kiểm được bằng máy (import rule, layer rule): **mỗi check một file** `out/candidates/check-<slug>.md`
   theo frontmatter candidate của retro (`proposed_type: check`), có khối `proof` (`check: harness:<id>`, `targets`
   tính từ thư mục làm việc của lệnh đó: `backend/` hay `frontend/`, `failure_signature` nếu check chạy test,
   `fail_commit`, `pass_commit` tìm được trong lịch sử). Không gộp nhiều check vào một file: `ach curate` chỉ
   đọc từng file trong `out/candidates/`.

Unit nháp với `authority: current_source` không bao giờ thành unit mandatory loại BR/INV/CON: `ach kg-check` đòi
authority có thẩm quyền (`human_decision`, `approved_requirement`, `domain_contract`, `accepted_adr`,
`organization_policy`, `approved_security_contract`), owner khác rỗng và tiền tố ID khớp type
(CON/BR/INV/PAT/ANTI/XM/ARCH/CV). Chỉ sau khi kỹ sư domain xác nhận mới đổi authority.

Quy ước chỉ được viết thành ALWAYS/NEVER khi người đã nói rõ như vậy. Bằng chứng gợi ý được câu trả lời, nhưng ý
định của team là phán đoán của người.

---
Phỏng theo reverse-engineering và practices-discovery của AI-DLC, domain-modeling và to-questionnaire của
mattpocock/skills (MIT). Nội dung viết lại.
