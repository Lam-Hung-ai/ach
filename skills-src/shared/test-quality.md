# Chất lượng test

Một test là một khẳng định về điều người dùng của code quan sát được qua interface: giá trị trả
về, lỗi, trạng thái đọc lại được, tác động lên hệ thống ngoài. Helper private, thứ tự gọi nội bộ và
dữ liệu trung gian là cài đặt.

## Phép thử hai chỉnh sửa tưởng tượng

Với mỗi test, tưởng tượng hai chỉnh sửa:

- **Làm hỏng hành vi** (sai một giá trị, bỏ hoặc nhân đôi một side effect). Test vẫn pass thì nó không
  chứng minh gì. Nguyên nhân thường gặp: assertion lỏng; giá trị kỳ vọng tính bằng chính code đang
  test; assert trên dữ liệu chính test tự dựng.
- **Đổi cài đặt bên trong** mà giữ nguyên mọi kết quả quan sát được. Test fail thì nó bị gắn vào cài
  đặt.

Giữ test bắt được chỉnh sửa thứ nhất và sống sót qua chỉnh sửa thứ hai. Viết lại hoặc bỏ phần còn lại.

## Quy tắc

- **Đi qua interface công khai** ở seam cao nhất có thể. Ở repo này: test API qua client fixture
  (`backend/tests/fixtures/client.py`), không gọi thẳng repository rồi query DB để kiểm.
- **Kỳ vọng lấy từ nguồn độc lập:** literal đã biết đúng, ví dụ tính tay, contract. Không tính lại
  kỳ vọng theo cách code tính (`assert add(a, b) == a + b` là tautology).
- **Mock chỉ ở ranh giới hệ thống:** API ngoài, thời gian, ngẫu nhiên. DB dùng PostgreSQL thật của
  test (`tests/support/postgres.py`). Không mock module của chính mình.
- **Mock không được trôi:** hành vi của mock lấy từ response ghi lại, tài liệu hoặc type của dependency
  thật, không từ trí tưởng tượng.
- **Dữ liệu cho test đường lỗi** bắt đầu từ một giá trị hợp lệ và chỉ đổi đúng trường đang test.
  Dựng dữ liệu từ schema hoặc factory của dự án.
- **"Điều này không bao giờ xảy ra"** đi cặp với một case nó có xảy ra.
- **Test chặn cần đối chứng dương.** Test "bị từ chối" (404, 403, dữ liệu không đổi) trên route hay hành vi
  mới cũng pass khi route chưa tồn tại. Trong cùng test, cho actor hợp lệ làm đúng thao tác và assert thành
  công trước, rồi mới assert actor kia bị chặn và đọc lại thấy dữ liệu không đổi.
- **Mỗi thay đổi hành vi có test cho điều code phải làm và điều nó phải chặn.** Bug-fix: regression test fail
  trên base, pass sau bản sửa.
- **Helper có sẵn của repo** (đọc trước khi viết): fixture `client`, `db` (reset bảng), `make_user`,
  `make_organization`, `add_member`, `assign_role`, `login` trong `backend/tests/fixtures/`; `scripted_model`
  cho model giả; `fakeredis`; `storage`, `mailbox`; `background.drain()` thay cho ngủ chờ job. Frontend: MSW,
  `// @vitest-environment jsdom` cho test DOM.
- **Assert loại lỗi mà caller rẽ nhánh** (status code, error code), không assert nguyên văn message.
- **Side effect là hành vi:** bản ghi được tạo, event được phát, file được ghi; đọc lại qua interface.
- **Không ngủ để chờ:** dùng điều kiện, clock giả hoặc hook có sẵn; test phụ thuộc thời gian là test
  chập chờn.
- **Một test, một lý do để fail.** Tên test nói hành vi: `test_member_cannot_rename_folder_in_other_org`.

## Test tồi tệ hơn không có test

Không viết test khi nó chủ yếu kiểm mock, mã hóa chi tiết cài đặt, phụ thuộc thời gian hay trạng thái
toàn cục, cần hạ tầng đắt cho một sửa nhỏ, hoặc sẽ bị xóa ngay sau khi chứng minh bản sửa. Ghi lý do
không viết vào report.

## Môi trường chạy là một phần của bằng chứng

Test chạy trong Node hay jsdom là bằng chứng integration, không phải bằng chứng trình duyệt. Sandbox hiện
không có trình duyệt và không có check Playwright: AC đòi trình duyệt thật là `gap` (hidden-tests) hoặc
"không chạy được" (report), không bao giờ Met nhờ test jsdom.

---
Ý tưởng tổng hợp từ pstack (principle-test-behavior-not-implementation, tdd; MIT, Lauren Tan) và
mattpocock/skills (tdd; MIT, Matt Pocock). Nội dung viết lại.
