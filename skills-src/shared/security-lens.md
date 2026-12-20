# Lens bảo mật

Bật khi `brief.yaml: lenses` có `security`: diff chạm module có risk tag `authn`, `authz`, `tenant`,
`secrets`, `public_access`, `pii`; hoặc risk ≥ R2; hoặc task type `security-patch`. Chỉ xét luồng dữ liệu mà
diff thay đổi.

## Checklist code an toàn
- [ ] Input được validate (type, độ dài, khoảng, định dạng) ở ranh giới (schema Pydantic, Zod).
- [ ] Không tin `organization_id`, `workspace_id`, `role`, `owner_id` đến từ body hay query (mass
      assignment); lấy từ phiên và membership.
- [ ] SQL qua SQLAlchemy có tham số; không nội suy chuỗi.
- [ ] Output được encode theo đích (HTML, Markdown render, URL, header).
- [ ] Mọi endpoint cần bảo vệ đều kiểm authentication; mặc định từ chối.
- [ ] Kiểm quyền trên **đúng resource** được truy cập, kể cả list, search, export, download, share (IDOR).
- [ ] Kiểm quyền chạy **trước** side effect, không phải sau khi đã ghi hay gửi.
- [ ] Helper kiểm quyền không bị no-op với principal hay vai trò này (đọc thân helper, đừng tin tên).
- [ ] Mọi truy vấn lọc theo `organization_id`; cache key, object key và job cũng mang tenant.
- [ ] Object key và bucket do host dựng, không do client chọn; URL ký sẵn cho object riêng tư có hạn ngắn.
- [ ] Không log password, token, API key, nội dung tin nhắn nhạy cảm; lỗi đăng nhập được audit.
- [ ] Lỗi trả về không lộ chi tiết nội bộ (stack trace, SQL, path).
- [ ] Upload kiểm loại, kích thước; tên file không dùng để dựng path.
- [ ] URL do người dùng hoặc model cung cấp không trỏ được vào mạng nội bộ (SSRF, DNS rebinding).
- [ ] Rate limit ở đăng nhập, reset password và thao tác tốn kém.
- [ ] Secret đọc từ môi trường hoặc store; không hard-code; không trả về client.
- [ ] Token (share, invite, reset) đủ ngẫu nhiên, có hạn, thu hồi được, so sánh constant-time; logout thu hồi phiên.
- [ ] Cookie `HttpOnly`, `Secure`, `SameSite`; CORS chỉ cho origin dự kiến.
- [ ] Không deserialize dữ liệu không tin cậy bằng cơ chế thực thi được (pickle, checkpoint lạ).
- [ ] Dependency mới: có thật sự cần không, tên có giống typosquat không (backend/AGENTS.md §31).

## STRIDE trên luồng thay đổi
Với mỗi luồng dữ liệu hoặc ranh giới tin cậy mà diff chạm: Spoofing (giả danh) · Tampering (sửa dữ liệu) ·
Repudiation (chối bỏ, thiếu audit) · Information disclosure (lộ thông tin) · Denial of service · Elevation of
privilege (leo quyền). Chỉ ghi mối đe dọa có đường đi cụ thể trong code, kèm `path:line`.

## Mức độ (khả năng × tác động)
- `high`: vượt tenant, IDOR, leo quyền, lộ secret, injection, SSRF tới mạng nội bộ, kiểm quyền sau side effect.
- `medium`: thiếu rate limit, lỗi lộ chi tiết nội bộ, log dữ liệu nhạy cảm, cookie hoặc CORS lỏng.
- `low`: phòng thủ chiều sâu còn thiếu nhưng chưa có đường khai thác.

Chuỗi prompt injection dùng làm dữ liệu test cho lớp phòng thủ của app (`modules/ai`, `modules/llm`) không phải
finding. Không chép secret thấy trong diff vào findings.
