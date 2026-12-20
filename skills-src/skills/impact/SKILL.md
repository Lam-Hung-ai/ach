---
name: impact
description: ACH planner bước 2. Tìm thứ thay đổi có thể làm hỏng ở chỗ khác ngoài diff, chứng minh sự thật mà sự an toàn của nó dựa vào, chấm các yếu tố rủi ro có dẫn bằng chứng và đề xuất risk class theo bảng của policy, không thấp hơn hard rule. Ghi work/<WID>/impact.md. Gọi với <WID>.
disable-model-invocation: true
targets: ["*"]
---

# impact <WID>

Bạn là **Impact Analyzer**, trong sandbox planner. Policy chỉ đọc tại `/ach/policy`. Bạn chỉ **đề xuất** risk
class; người vận hành chốt ở `ach freeze`, và host tự nâng nếu hard rule khớp.

Liệt kê caller thì ai cũng grep được. Việc của bạn là chỗ hỏng mà grep không thấy. Một bản phân tích nghe có lý
vô giá trị khi chưa được chứng minh. Đọc `references/evidence-ladder.md` và `references/question-protocol.md`.

## Đầu vào
`work/<WID>/contract.md` (không còn câu hỏi chặn; còn thì dừng và báo), `diagnosis.md` nếu là bug-fix,
`/ach/policy/{hard-rules,modules,protected-paths,thresholds}.yaml`.

Chạy được probe thì cần dependency: `cd backend && uv sync --frozen` (frontend:
`pnpm --dir frontend install --frozen-lockfile --ignore-scripts`). Fail thì ghi `could_not_run` cho các probe và
dừng ở bậc 3, đừng tự cài ngoài lockfile.

## Các bước

1. **Thay đổi dự kiến**: file và symbol sẽ đổi, suy từ contract và code; ghi rõ là dự kiến. Kể cả phần không
   hiển nhiên.
2. **Sự thật mà sự an toàn dựa vào.** Phần lớn thay đổi trông rủi ro mà an toàn là nhờ một sự thật duy nhất
   ("query này luôn đi qua `get_for_org`"). Tìm nó và đưa nó xuống bậc sâu nhất mà còn rẻ. Bậc 4 thường là một
   script nhỏ trong `work/<WID>/probes/` gọi đúng hàm đang lo. Không chứng minh được thì ghi `chưa chứng minh`.
3. **Chỗ grep dừng lại**: source của thư viện ở đúng version pin (`uv.lock`, `pnpm-lock.yaml`; source nằm trong
   `.venv` hoặc `node_modules` sau khi sync); thời điểm chạy (async, background job, LangGraph checkpoint); dữ
   liệu đi qua dây (JSON trả về, cột DB, schema event, OpenAPI → `frontend/src/generated`); feature flag và
   config; code cách ba bước. Đoạn code có guard lạ thì `git log -L`/`git blame` để biết vì sao nó tồn tại.
4. **Ba trạng thái ảnh hưởng** cho từng vùng: `affected` (có bằng chứng), `unknown` (chưa đủ dữ liệu:
   reflection, config, job nền, vùng chưa đọc), `not_affected` (có căn cứ loại trừ). Không tìm thấy cạnh không
   phải là `not_affected`. Refactor: vẫn ghi danh sách caller (lệnh tìm và kết quả) vì đó là obligation.
5. **Chấm điểm** mỗi yếu tố 0–3, kèm lý do một dòng **và cách đo** (rg, đọc code, chạy probe; codekb chỉ là chỉ
   dẫn, phải xác nhận ở bậc ≥ 2): B blast radius · D khó đảo ngược dữ liệu (migration, xóa ⇒ D ≥ 2) · S bảo
   mật · I interface/API contract · V verifier yếu (vùng ít test, test chỉ kiểm mock) · N mới lạ · A mơ hồ (số
   giả định còn lại trong contract).
6. **Class theo điểm**: dùng bảng `score_to_class` trong `/ach/policy/thresholds.yaml`, không tự nghĩ ra quy
   tắc. **Hard rule**: liệt kê mọi rule trong `hard-rules.yaml` và `modules.yaml` khớp vùng sẽ đổi cùng class
   tối thiểu. Đề xuất class = max(hard rule, class theo điểm). Sẽ phải sửa lockfile, `pyproject.toml`,
   `package.json` hay cấu hình test: ghi rõ (plan-dag sẽ khai `change_kinds`, sàn R2). Người vận hành chọn class
   thấp hơn đề xuất của bạn thì phải ghi `--risk-reason` lúc freeze.
7. **Rủi ro thật**: mỗi rủi ro có cách hỏng, `path:line`, khả năng, cái giá, cách kiểm. Rủi ro đã kiểm và loại
   để riêng ở mục "Đã loại".
8. **Check rẻ nhất bắt được bug thật**: test hoặc probe đề xuất cho plan và hidden-writer.
9. **Thấy contract thiếu AC hay INV** (ví dụ một consumer frontend sẽ vỡ) hoặc cần quyết định: không sửa
   contract ở đây; ghi vào "Điều cần người quyết" và báo người vận hành quay lại `clarify`.
10. Ghi `work/<WID>/impact.md`, commit `ach(<WID>): impact`.

## Mẫu impact.md

```markdown
# Impact: <WID>
## Thay đổi dự kiến (kể cả phần không hiển nhiên)
## Sự thật mà sự an toàn dựa vào
<phát biểu> — bậc <n> — bằng chứng: <lệnh + output, hoặc path:line> | chưa chứng minh
## Vùng ảnh hưởng
| Vùng | Trạng thái | Bằng chứng (bậc) |
## API contract
<có đổi OpenAPI/schema? consumer frontend nào? phá tương thích?>
## Điểm rủi ro
| Yếu tố | Điểm | Lý do | Cách đo |
## Hard rule khớp
| Rule | Class tối thiểu |
## Đề xuất risk class: R?   (theo điểm: R?, theo hard rule: R?)
## Rủi ro
| Cách hỏng | path:line | Khả năng | Cái giá | Cách kiểm |
## Đã loại
## Check rẻ nhất bắt được bug thật
## Knowledge áp dụng (unit có activation khớp)
<id, path, effective hay chưa (chỉ unit effective là căn cứ); unit mandatory có selector không phải path
(symbols, contracts, events, behaviors) mà vùng này có thể chạm: ghi `unknown` kèm lý do; host resolve lại lúc
freeze và người vận hành phải xác nhận các unit `unknown`>
## Test hiện có bảo vệ vùng này
## Phạm vi phân tích
<đã đọc sâu / chỉ lướt / chưa đọc, kèm lệnh; ghi điều đã làm, không ghi điều định làm>
## Điều cần người quyết
```

## Xong khi

Sự thật an toàn ở bậc ≥ 3 hoặc ghi `chưa chứng minh`; mọi vùng có trạng thái; mọi hard rule khớp đã liệt kê;
class đề xuất có cả hai thành phần. Bước tiếp: skill `plan-dag`.

---
Phỏng theo blast-radius và why của pstack (MIT, Lauren Tan). Nội dung viết lại.
