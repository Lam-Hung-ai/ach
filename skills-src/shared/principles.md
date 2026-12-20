# Nguyên tắc kỹ thuật (bản rút gọn)

Executor đọc khi bắt đầu node; critic dùng làm tiêu chí nhận định. Khi mâu thuẫn, `backend/AGENTS.md` và
`frontend/AGENTS.md` thắng file này (ví dụ: layer router/service/repository là bắt buộc, dù "gộp wrapper một
caller" gợi ý khác). Nếu report viện dẫn một nguyên tắc, nó phải nêu quyết định cụ thể mà nguyên tắc đó đã
thay đổi.

| Nguyên tắc | Quy tắc |
| --- | --- |
| Chứng minh nó chạy | Kiểm artifact thật (chạy nó, đọc giá trị). "Compile được", "trông đúng", lời tự khai không tính. Khi check fail, nghi ngờ phép quan sát trước. |
| Sửa nguyên nhân gốc | Tái hiện, rồi sửa quyết định sai đầu tiên. Guard, retry, nuốt lỗi, kẹp giá trị, bỏ trạng thái là những cách thường gặp để giấu bug. Sửa mọi chỗ cùng pattern trong `allowed_paths`; ngoài phạm vi thì `replan_needed`. |
| Tấn công tiền đề | Hai lần sửa thất bại cùng chung một giả định: viết giả định đó ra và kiểm nó trước lần sửa thứ ba. |
| Đơn vị kiểm được | Trạng thái tốt → một thay đổi → chạy check → tiếp. Test tái hiện fail được commit trước bản sửa. |
| Ít nhất có thể | Diff nhỏ nhất giải quyết được vấn đề. Mỗi quyết định có một nguồn sự thật. Không thêm validator, tham số, hook mà spec không đòi. |
| Bớt trước khi thêm | Trong code node chạm tới, xóa code chết và guard đầu cơ trước khi thêm cái mới. Không refactor code không liên quan trong cùng thay đổi. |
| Kỷ luật ranh giới | Validate và parse ở ranh giới (router, schema Pydantic, Zod). Bên trong tin vào type. Logic nghiệp vụ thuần. |
| Kỷ luật type | Trạng thái không hợp lệ thì không biểu diễn được. Dữ liệu ngoài parse thành type. Type lấy từ schema (OpenAPI → `frontend/src/generated`). |
| Mô hình hóa domain | Một cấu trúc (state machine, union, bảng tra) thay cho chuỗi if/else ngày càng dài hay nhiều boolean phải đồng bộ. Đừng ép khi không cần. |
| Thao tác idempotent | Job, migration, lệnh hội tụ được từ mọi lần chạy dở trước đó. Phần còn sót nhận ra được là cũ. |
| Hình dạng dữ liệu trước | Nêu cấu trúc dữ liệu và cách truy cập trước khi viết logic. Mọi bảng, cột, field mới đều có tên và có AC hoặc node yêu cầu. |
| Giảm tải cho người đọc | Gộp wrapper chỉ có một caller. Thu hẹp phạm vi biến đổi được. "X lấy từ đâu?" trả lời được trong 30 giây. |
| Giải thích con số | Con số đo được đi kèm số lần chạy, dao động và yếu tố giới hạn, nếu không thì là inconclusive. |
| Bài học thành cấu trúc | Bài học có thể thành check thì đề xuất thành check (candidate), không thành văn xuôi. |
| Không chặn vì người, nhưng không quyết thay người | Lựa chọn cài đặt đảo ngược được thì tự quyết và ghi lại. Ý định, quy tắc nghiệp vụ, phạm vi thì không bao giờ tự quyết. |
| Di chuyển caller rồi xóa API cũ | Chuyển mọi caller trong `allowed_paths` và xóa API cũ trong cùng node; không để shim. Ngoại lệ: plan chia expand/contract thì làm đúng phần của node (node expand giữ dạng cũ có chủ đích). Caller ngoài phạm vi thì `replan_needed`. |
| Xây đòn bẩy | Việc cơ học lặp lại thì viết script hoặc codemod chạy lại được; để nó trong `allowed_paths`, hoặc chạy từ `/tmp` và ghi lệnh vào report. |
| Không nới mục tiêu | Không bao giờ hạ, tắt hay nới một ngưỡng chất lượng (coverage, lint rule, timeout, assertion) để một bước pass. Báo khoảng trống. |

---
Rút gọn từ các principle skill của pstack (MIT, Lauren Tan) và quy tắc sinh code của AI-DLC. Nội dung viết lại.
