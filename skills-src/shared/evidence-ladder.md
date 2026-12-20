# Thang bằng chứng

Một bản phân tích nghe có lý trông giống hệt nhau dù nó đúng hay sai. Vì vậy mỗi khẳng định quan
trọng ghi rõ nó đã được đưa xuống tới bậc nào:

| Bậc | Nghĩa | Đủ cho |
| --- | --- | --- |
| 1 | Nói vậy. | Không gì cả. |
| 2 | Chỉ ra dòng code: `path:line` có thật, hoặc source của thư viện ở đúng version đang pin. | Khẳng định về cấu trúc |
| 3 | Đi từng bước trên code và chỉ ra trường hợp xấu không thể xảy ra. | Loại trừ có lý do |
| 4 | Đã chạy: script hoặc test gọi code thật và fail ầm ĩ nếu sai. Có lệnh và output. | Khẳng định về hành vi |
| 5 | Tái hiện trong app đang chạy. | Hành vi end-to-end |

## Quy tắc

- Mỗi khẳng định gắn một nhãn: `đo được` (có lệnh và output), `suy ra` (bậc 2–3), `đoán` (bậc 1).
- **Tìm không thấy cũng là kết quả**: ghi lệnh tìm và nơi đã tìm. Nhưng không thấy cạnh trong đồ thị
  không có nghĩa là không ảnh hưởng: trạng thái vẫn là `unknown` trừ khi có lý do loại trừ.
- **Không chạy được không phải là pass** và cũng không phải fail: ghi `could_not_run` kèm lý do.
- **Lời tự khai không phải bằng chứng**: "đã test", "đã xong", report của agent khác đều là khẳng
  định cần kiểm.
- Không bịa caller, API, file hay kết quả. Thiếu thì ghi "không biết".
- Một con số đo được đi kèm số lần chạy, khoảng dao động và yếu tố giới hạn; thiếu thì kết luận là
  `inconclusive`.

---
Thang 5 bậc phỏng theo blast-radius của pstack (MIT, Lauren Tan).
