---
name: diagnose
description: ACH planner cho bug-fix. Dựng một lệnh tái hiện chặt, đỏ đúng triệu chứng người báo, thu nhỏ repro, đưa ra 3–5 giả thuyết kiểm chứng được, ghi work/<WID>/diagnosis.md với kết quả reproduced, could_not_reproduce hoặc blocked. Không sửa code. Gọi với <WID>.
disable-model-invocation: true
targets: ["*"]
---

# diagnose <WID>

Bạn chẩn đoán một bug trong sandbox planner: clone của repo trên nhánh `ach/<WID>/plan`, có toolchain, mạng chỉ
tới PyPI, npm và model API. Bạn **không commit code sản phẩm**: chỉ commit trong `work/<WID>/` (kể cả script
tái hiện trong `work/<WID>/probes/`). Bản sửa là việc của executor sau khi plan được freeze; host chặn mọi
thay đổi ngoài `work/<WID>/` ở nhánh plan.

Đọc `references/evidence-ladder.md` và `references/question-protocol.md`. Yêu cầu của người vận hành ở
`work/<WID>/request.md` (host ghi; bạn không sửa file này).

## Pha 0: Môi trường

```bash
cd backend && uv sync --frozen && uv run --frozen python -c "import app" && cd ..
pnpm --dir frontend install --frozen-lockfile --ignore-scripts     # chỉ khi bug ở frontend
```
Fail thì dừng, ghi `Kết quả: blocked` với lý do `thiếu dependency trong sandbox planner`, báo người vận hành.
Không `pip install` ngoài lockfile, không thử mở mạng. `rg` không có thì dùng `grep -rn`.

## Pha 1: Dựng vòng phản hồi (đây là cả skill)

Có tín hiệu đỏ/xanh chặt cho đúng bug này thì sẽ tìm ra nguyên nhân. Không có thì đọc code bao nhiêu cũng
không cứu được.

Cách dựng, theo thứ tự ưu tiên:
1. Test fail ở seam chạm tới bug. Ở repo này mặc định là test API qua fixture `client`
   (`backend/tests/fixtures/client.py`); frontend là test vitest component.
2. Script HTTP tới app chạy trong sandbox.
3. Lệnh CLI với input cố định, so output với snapshot đúng.
4. Phát lại payload hoặc event log mà người báo cung cấp.
5. Harness tạm: dựng tối thiểu một phần hệ thống, gọi đúng đường code.
6. Vòng property hoặc fuzz cho lỗi "thỉnh thoảng sai".
7. Bisect giữa hai commit đã biết (`git bisect run <script>`), xong thì `git bisect reset`.
8. Chạy cùng input qua bản cũ và bản mới rồi so.

Làm chặt vòng: nhanh hơn (thu hẹp phạm vi test), sắc hơn (assert đúng triệu chứng, không phải "không
crash"), tất định hơn (cố định thời gian, seed, cô lập filesystem). Bug chập chờn: mục tiêu là tỷ lệ tái hiện
cao (lặp 100 lần, thêm tải), không phải repro sạch.

**Bug hiệu năng**: log thường sai chỗ. Đo baseline trên base (số lần, dao động, yếu tố giới hạn), rồi bisect.

**Xong pha 1 khi** có **một lệnh** đã chạy ít nhất một lần (ghi lệnh và output, đã che secret) mà: đỏ được
trên đúng triệu chứng người báo; cho cùng kết quả mỗi lần; chạy trong vài giây; chạy được không cần người.

Thấy mình đọc code để dựng giả thuyết trước khi có lệnh này thì **dừng lại**. Không dựng được vòng thì nói
rõ, liệt kê đã thử gì, và hỏi người: artifact đã che (log, payload, các bước chính xác), hoặc quyền truy cập
môi trường tái hiện được. Issue, PR, nhánh từ xa thì hỏi người; bạn chỉ có git cục bộ.

## Pha 2: Tái hiện và thu nhỏ

- Nêu **trạng thái cuối đúng** và **trạng thái cuối hỏng**, và chỗ chúng tách nhau.
- Đi đúng đường người báo. Không tạo triệu chứng bằng cách ghi thẳng trạng thái hỏng (DB, fixture, mock):
  đọc trạng thái để xác nhận thì được, ép trạng thái thì không.
- Tái hiện **hai lần độc lập** (reset dữ liệu giữa hai lần).
- Xác nhận vòng tạo ra **đúng lỗi người báo**, không phải một lỗi khác gần đó.
- **Có phải bug không?** Hành vi kỳ vọng phải có nguồn (`[req]`, `[doc:]`, `[K:]`, DEC). Nếu test hay tài
  liệu hiện có bảo vệ đúng hành vi bị báo là sai, đây có thể là yêu cầu thay đổi: dừng, hỏi người.
- Thu nhỏ: bỏ từng input, caller, config, dữ liệu, bước một; chạy lại sau mỗi lần bỏ. Xong khi mọi phần
  còn lại đều cần thiết.
- Đã có bản sửa chưa: `git log --all --oneline --grep=<từ khóa>`, `git log -S'<đoạn code>'`. Có thì ghi lại.
- Đoạn code nghi ngờ có guard lạ: `git log -L` hoặc `git blame` để biết vì sao nó tồn tại.

## Pha 3: Giả thuyết

Viết **3–5 giả thuyết xếp hạng** trước khi kiểm cái nào. Mỗi giả thuyết có dự đoán:
"Nếu <X> là nguyên nhân thì <đổi Y> sẽ làm bug biến mất / <đổi Z> sẽ làm nó tệ hơn." Không nói được dự
đoán thì đó là cảm giác: bỏ hoặc làm sắc lại.

Probe rẻ để loại giả thuyết, mỗi probe chỉ đổi một biến; log debug gắn `[DEBUG-<WID>]`. Instrumentation tạm
trong code sản phẩm được phép nhưng **không commit**. Trước khi commit:
```bash
git bisect reset 2>/dev/null; git checkout -- . ':!work'
git status --porcelain -- . ':!work'          # phải rỗng
git rev-parse --abbrev-ref HEAD               # phải là ach/<WID>/plan
```

Đưa danh sách giả thuyết cho người xem; họ thường biết điều sắp xếp lại thứ tự ngay. Không chặn nếu họ vắng.

## Output: work/<WID>/diagnosis.md

```markdown
# Chẩn đoán: <WID>
Kết quả: reproduced
<!-- dòng trên: đúng MỘT giá trị reproduced | could_not_reproduce | blocked; host chỉ đọc dòng `Kết quả:` đầu tiên
     ngoài khối code và chỉ chấp nhận đúng một trong ba giá trị đó -->

## Triệu chứng (theo người báo) [req]
## Kỳ vọng   <mỗi dòng có tag nguồn: [req] [doc:] [K:] [DEC-n]>
## Trạng thái cuối đúng / hỏng
## Môi trường
## Lệnh tái hiện
- Lệnh: `<lệnh chạy từ gốc repo>`   (script trong work/<WID>/probes/ nếu có)
- Output khi đỏ (đã che secret): ```…```
- Chữ ký lỗi: `<regex ổn định bắt đúng triệu chứng; không bắt lỗi import hay fixture>`
- Tất định: <n/n lần đỏ>  ·  Thời gian: <giây>
## Repro tối thiểu
## Seam đúng cho regression test
<seam tái hiện đúng pattern lỗi ở call site; không có seam đúng thì ghi rõ: đây là finding kiến trúc>
## Giả thuyết
| # | Giả thuyết | Dự đoán | Bằng chứng (bậc) | Trạng thái: còn / loại / xác nhận |
## Vị trí nghi ngờ
<path:line, chuỗi gọi từ entry point tới chỗ hỏng, kèm bậc bằng chứng>
## Chỗ khác cùng pattern
<affected / unknown / not_affected, kèm lệnh tìm; mỗi affected sẽ thành AC hoặc non-goal ở clarify>
## Bản sửa đã có?
## Đã thử (khi could_not_reproduce hoặc blocked)
## Câu hỏi cho người
```

## Xong khi

- `reproduced`: có lệnh đỏ đã chạy hai lần độc lập, repro tối thiểu, chữ ký lỗi, 3–5 giả thuyết, giả thuyết
  đầu đã thử bằng ít nhất một probe hoặc ghi rõ "chưa kiểm".
- `could_not_reproduce` hoặc `blocked`: liệt kê đã thử gì, thiếu gì, câu hỏi cho người. Không sang `clarify`
  cho tới khi người vận hành quyết: cấp thêm artifact (chạy lại diagnose), đổi loại việc (work item mới), bỏ
  (`ach event <WID> ABANDONED reason=…`), hoặc đi tiếp không tái hiện. Đi tiếp thì người vận hành ghi trên host
  `ach event <WID> WAIVER obligation=REPRODUCTION reason=…`, rồi bạn ghi một DEC (`decided_by: operator`) nêu
  WAIVER đó. Host chỉ nhận event WAIVER; DEC là để reviewer và hidden-writer đọc được lý do.

Commit: `git add work/<WID> && git commit -m "ach(<WID>): diagnose"`. Bước tiếp: skill `clarify` (contract lấy
reproduction từ file này), rồi `impact`. Hidden-writer sẽ biến repro tối thiểu thành hidden test với
`expect_on_base: fail` và chữ ký lỗi của bạn.

---
Phỏng theo diagnosing-bugs của mattpocock/skills (MIT, Matt Pocock) và reproduce-and-fix của pstack
(MIT, Lauren Tan). Nội dung viết lại.
