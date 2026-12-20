# Corner checklist (tùy biến cho full_stack_ai_agent)

Phần lớn lỗi lọt qua một vòng requirements kỹ không phải là thiếu tính năng. Chúng là **corner**:
một thành phần gặp một điều kiện bất thường (danh sách rỗng, cùng một tên viết hai kiểu, giá trị chứa
ký tự phân cách, store tạm thời không tới được). Hỏi thêm không tìm ra chúng. Quét từng thành phần
qua một danh sách điều kiện cố định thì tìm ra.

## Cách dùng

1. **Chốt hình dạng triển khai trước.** Repo này là dịch vụ **nhiều tenant**: organization →
   workspace → folder/conversation/file, có share công khai. Giữ mọi dòng về danh tính, tenant, dữ
   liệu cá nhân.
2. **Liệt kê thành phần** mà yêu cầu nêu tên (endpoint, màn hình, job, tool của agent). Không tự
   thêm thành phần.
3. **Ghép mỗi thành phần với các bề mặt nó chạm** (các mục dưới). Thành phần không đọc file thì bỏ
   mục "File và path".
4. **Mỗi điều kiện áp dụng phải kết thúc ở một trong ba chỗ:** một AC kiểm được; một dòng
   `[assumption]` kèm lý do không cần AC; một non-goal. Không có lựa chọn thứ tư.
5. Chỉ hỏi người điều bạn không thể biết. Điều kỹ thuật có mặc định hợp lý thì ghi thành AC hoặc
   giả định để người sửa, không biến thành câu hỏi. Điều nghiệp vụ (tiền, quyền, trạng thái, ai được
   thấy gì) thì luôn hỏi hoặc trích nguồn.

Corner bị bỏ im lặng là corner sẽ hỏng khi lên production.

## Điều kiện theo bề mặt

### Danh tính, tenant, quyền (luôn quét)
- **Tenant isolation:** không truy vấn, cache key, object key trên RustFS, log hay job nào vượt
  qua `organization_id`. Mọi repository lọc theo tenant (backend/AGENTS.md §11).
- **Quyền theo từng đối tượng:** mọi đọc và ghi kiểm quyền của người gọi trên chính đối tượng đó,
  kể cả list, search, export, share và tải file. Đoán được ID không có nghĩa là được truy cập (IDOR).
- **Hai tầng phân quyền:** kiểm membership/role ở dependency và kiểm quyền trên resource ở service.
- **Quyền bị thu hồi khi đang đăng nhập:** có hiệu lực trong một khoảng thời gian ngắn đã nêu.
- **Phiên hết hạn giữa chừng:** công việc tiếp tục sau khi đăng nhập lại, không mất dữ liệu.
- **Share công khai** (`/s/[token]`): chỉ lộ đúng thứ được share; token thu hồi được; không lộ
  thông tin tenant khác.
- **Dữ liệu nhạy cảm trong log, URL, thông báo, export, trace:** bị loại hoặc che.
- **Secret** (API key của provider LLM): chỉ đọc lúc chạy, không log, không trả về client.

### Lưu trữ và trạng thái (PostgreSQL, Redis, RustFS)
- **Ghi nhiều bước bị ngắt:** tất cả hoặc không có gì (một transaction, hoặc outbox).
- **Sửa đồng thời:** không mất thay đổi trong im lặng; xung đột được phát hiện.
- **Ràng buộc DB là nguồn sự thật:** unique, FK, check nằm trong schema, không chỉ trong code.
- **Migration:** dữ liệu cũ còn đọc được; bản cũ và mới cùng chạy được trong lúc rollout; rollback
  không làm hỏng dữ liệu.
- **Store không tới được:** báo lỗi, không mất ghi đã nhận, tự phục hồi.
- **Cache và nguồn:** có giới hạn độ tươi; nguồn thắng.
- **Xóa:** xóa cha thì con ra sao (cascade, chặn, mồ côi) đã được nêu; file trên RustFS được dọn.

### Đồng thời, job, phiên
- **Hai người cùng thao tác một đối tượng:** kết quả như chạy tuần tự.
- **Job chạy hai lần hoặc chồng lên nhau:** chạy hai lần bằng chạy một lần (idempotent).
- **Bị kill giữa chừng:** khởi động lại sạch, không áp dụng nửa vời.
- **Response cũ đến sau:** chỉ kết quả của request mới nhất được áp dụng.
- **Double submit:** không tạo bản ghi trùng.
- **Run của agent bị dừng hoặc tiếp tục** (LangGraph checkpoint, ask_user): trạng thái và tin nhắn
  khớp nhau sau khi resume.

### Mạng và dịch vụ ngoài (LLM provider, SearXNG, Gotenberg, crawl)
- **Gọi chậm hoặc treo:** mọi lời gọi có timeout; chỉ tính năng phụ thuộc bị suy giảm.
- **Dịch vụ sập:** nói rõ, phần còn lại dùng được.
- **Status lỗi hoặc body lạ:** kiểm status và content type trước khi dùng.
- **Retry:** không lặp side effect (idempotency key, backoff có giới hạn).
- **Rate limit:** tôn trọng, báo người dùng khi kết quả bị trễ.
- **Nội dung lấy về là dữ liệu không tin cậy:** không đổi được chỉ dẫn hay quyền của agent; URL trỏ
  vào mạng nội bộ bị chặn (SSRF, DNS rebinding).

### File và object storage (upload, RustFS, export)
- **Thoát khỏi gốc** (symlink, `..`, tên trong archive): không đọc hay ghi ngoài thư mục hoặc prefix dự định.
- **Hai cách viết cùng một tên** (hoa thường, Unicode normalization, khoảng trắng cuối): coi là một.
- **File ghi dở hoặc upload dở:** không bao giờ được đọc như file hoàn chỉnh; tự ghi thì ghi rồi đổi tên.
- **Object key do client cung cấp:** host dựng key, client không chọn bucket hay prefix.
- **Export:** ký tự phân cách, xuống dòng, encoding (BOM, CRLF) và công thức spreadsheet (`=`, `+`, `-`, `@`)
  được escape.

### Phiên bản và triển khai
- **Lệch phiên bản backend và client sinh ra** (`frontend/src/generated`) trong lúc rollout: client cũ chịu
  được field mới; API không đổi kiểu hay xóa field mà không có bước chuyển tiếp.
- **Cùng người dùng ở nhiều tab hoặc thiết bị:** thao tác ở tab này phản ánh hoặc bị từ chối an toàn ở tab kia.
- **Việc kẹt** (job, run của agent): có timeout hoặc heartbeat để phát hiện và giải phóng.
- **Lưu giữ và xóa:** chỉ giữ dữ liệu cần, trong thời hạn đã nêu, xóa được theo yêu cầu.

### Văn bản và định dạng
- **Rỗng hoặc chỉ có khoảng trắng:** xử lý nhất quán.
- **Rất dài, emoji, ký tự kết hợp, RTL, ký tự ẩn:** lưu và hiển thị không vỡ; so sánh theo một quy
  tắc chuẩn hóa đã nêu (case, Unicode normalization).
- **Markup hoặc chuỗi điều khiển:** escape theo đích (HTML, Markdown render, công thức spreadsheet).
- **Một bản ghi hỏng giữa các bản ghi tốt:** bỏ qua và đếm; phần còn lại vẫn xử lý.
- **Input độc** (archive bomb, file rất lớn, MIME giả): parse với giới hạn an toàn.

### Danh tính của đối tượng
- **Hai thứ trùng tên:** tách bạch, đủ ngữ cảnh để phân biệt.
- **Một thứ nhiều tên** (đổi tên, di chuyển): không bị đếm hai lần.
- **Tham chiếu treo** (folder cha đã xóa, conversation đã share rồi xóa): hiển thị là hỏng hoặc đã
  lưu trữ.
- **ID ngoài** (UUIDv7, ID của provider): coi là chuỗi mờ.

### Số, thời gian, tiền
- **Biên:** 0, 1, âm, tối đa, đầu mút mở hay đóng.
- **Không biết khác 0:** "không biết", "không áp dụng" và 0 tách biệt.
- **Tiền và chi phí token:** số nguyên đơn vị nhỏ hoặc decimal; không dùng float.
- **Múi giờ:** lưu instant có offset; ranh giới ngày theo một múi giờ đã nêu.
- **Hạn và hết hạn** (invite, reset password, share token): một đồng hồ tin cậy; hành vi đúng tại
  đúng thời điểm hết hạn.

### Danh sách
- **Rỗng:** nói rõ vì sao (không có, bị lọc, không có quyền).
- **Rất nhiều:** phân trang hoặc giới hạn đã nêu; thứ tự xác định có tiebreaker ổn định.
- **Một phần nguồn lỗi:** hiện phần đã tải, không trình bày như đầy đủ.

### Màn hình và input (frontend)
- **Loading, rỗng, lỗi** là ba trạng thái khác nhau, mỗi trạng thái nói điều gì đã xảy ra.
- **Input không hợp lệ:** nêu trường và cách sửa, giữ nguyên những gì người dùng đã gõ.
- **Thao tác phá hủy:** xác nhận nêu rõ thứ bị ảnh hưởng, hoặc có undo.
- **Quy tắc ở client:** cũng được enforce ở server.
- **Stream bị ngắt** (SSE `/agent`): UI không treo, hiển thị được phần đã nhận và lỗi.
- **Input chưa lưu khi chuyển trang hoặc phiên hết hạn:** không bị bỏ trong im lặng.
- **Bàn phím và trợ năng:** mọi chức năng dùng được bằng bàn phím; trạng thái không chỉ thể hiện bằng màu.

### Cấu hình và môi trường
- **Thiếu hoặc sai setting:** mặc định có tài liệu, hoặc lỗi khi khởi động nêu tên key.
- **Chạy được từ clone sạch:** không phụ thuộc file bị gitignore hay cache cục bộ.

### Output của AI và agent
- **Output sai cấu trúc:** validate theo schema; lỗi thì retry hoặc báo.
- **Tool call của agent có hậu quả:** trong phạm vi quyền của người dùng, được log.
- **Vượt context:** chia nhỏ hoặc từ chối rõ ràng, không cắt âm thầm.
- **Khẳng định không có nguồn:** gắn với nguồn đã xác định hoặc đánh dấu là không chắc.
- **Thao tác có hậu quả do agent đề xuất:** người xác nhận trước khi thực hiện.

## Bổ sung danh sách

Khi một lỗi lọt tới test hoặc production mà không điều kiện nào ở đây mô tả nó, đề xuất điều kiện
mới qua skill `retro` (candidate kèm bằng chứng lỗi thật). Danh sách lớn lên từ lỗi thật, không từ việc hỏi
thêm.

---
Ý tưởng gốc: corner checklist của AI-DLC. Nội dung đã được viết lại và tùy biến cho repo này.
