# ACH: hướng dẫn dùng cho team

ACH (Autonomous Coding Agent Harness) để agent AI (Claude Code, Codex) làm một thay đổi trong repo dự án, có bằng
chứng kiểm chứng mà người duyệt tin được. Mỗi vai của agent (lập plan, viết hidden test, code, critic) chạy trong một
microVM riêng của Docker Sandboxes (`sbx`). **Host là cổng duy nhất quyết định**: guard kiểm git diff, verifier chạy
test trong VM mới, gate review tính trên host, và chỉ host đẩy code vào repo dự án.

Bạn là **người vận hành**. Agent làm việc; bạn trả lời câu hỏi nghiệp vụ, chốt plan, chấp nhận rủi ro, xem video
nghiệm thu và duyệt giao. Tài liệu tham khảo đầy đủ từng lệnh và từng gate: [`ach-harness/README.md`](ach-harness/README.md).

---

## 1. Cấu trúc

| Thư mục | Nội dung | Vào git |
| --- | --- | --- |
| `ach-harness/` | CLI `ach`, skill (rulesync), lệnh verifier, launcher black-box, runner e2e, template sandbox | có |
| `ach-policy/` | Risk class, hard rule, vùng cấm, network, obligation, nghiệm thu video | có |
| `ach.yaml` | Cấu hình máy: repo dự án, template, nhánh base, xác thực agent | có |
| `vault/` | Hidden test, regression, eval của từng work item | chỉ README |
| `runtime/` | Event log, evidence, video, state, staging clone, log chạy | chỉ README |
| `full_stack_ai_agent/` | Repo dự án (repo git riêng, clone vào đây) | không |

## 2. Thiết lập máy (một lần, khoảng 30 phút)

Cần: Linux hoặc macOS, Docker Sandboxes (`sbx` ≥ 0.57) đã đăng nhập, Python ≥ 3.13, Node + `npx`, git có SSH tới GitHub.

```bash
git clone git@github.com:Lam-Hung-ai/ach.git && cd ach
git clone git@github.com:Lam-Hung-ai/full_stack_ai_agent.git
alias ach="$PWD/ach-harness/bin/ach"          # thêm vào ~/.bashrc cho tiện

ach policy-sync --init deny-all --apply        # network deny-all, chỉ mở Anthropic; tắt SSH forwarding
sbx daemon restart
ach template-build --tag ach-dev:v2            # ~15 phút: Python/uv, Node/pnpm, PostgreSQL, Chromium, Playwright, MCP
```

**Xác thực agent** (chọn trong `ach.yaml`):

- `auth: oauth_env` (đang dùng): chạy `claude setup-token`, `export CLAUDE_CODE_OAUTH_TOKEN=…` trong `~/.bashrc`, mở
  shell mới. Token nằm trong VM của các vai có agent (không có trong VM verify); guard chặn diff có chuỗi giống token.
- Để trống `auth`: `sbx secret set anthropic` với API key; key không vào VM.
- Critic bằng Codex (`codex_auth: file`): `codex login` trên host; auth được chép vào VM critic.

Kiểm tra rồi chạy thử harness:

```bash
ach doctor            # mọi dòng phải ✓; `ach doctor --full` còn gọi thử Codex xem còn credit
ach smoke             # ~3–5 phút: test API black-box + kịch bản e2e có video trên nhánh base. Phải PASS
```

> Không bao giờ `/login` bên trong sandbox. Không commit `backend/.env` hay bất kỳ credential nào.

## 3. Một work item từ đầu đến cuối

Ví dụ cho một tính năng. Mỗi bước `ach sandbox <vai>` in ra tên sandbox; bạn gắn vào và gọi skill.

### Cách điều agent

- **Tương tác** (khuyên dùng cho clarify, vì agent sẽ hỏi bạn):
  `sbx run --name <tên sandbox>` rồi gõ `/clarify <WID>` (Codex: `$clarify <WID>`).
- **Không tương tác** (cho các bước dài):
  `sbx run --name <tên> -- -p "/execute-node <WID> <NODE> …"`.
  Với Codex: `sbx exec -w <thư mục session> <tên> codex exec "$critic <WID> <NODE>"`.

### Các bước

| # | Lệnh trên host | Trong sandbox (skill) | Bạn làm gì |
| --- | --- | --- | --- |
| 1 | `ach new FEAT-2 ten-ngan --type feature --request-file yeu-cau.md` | | Viết yêu cầu bằng lời của bạn (nguồn `[req]`) |
| 2 | `ach sandbox plan <WID>` | `clarify` → `impact` → `plan-dag` | **Trả lời câu hỏi nghiệp vụ và bảo mật** của clarify |
| 3 | `ach plan-check <WID>` | | Đọc lỗi lint, nếu có thì nhờ planner sửa |
| 4 | `ach sandbox plan-review <WID>` (risk ≥ R2) | `plan-review` | Finding nghiệp vụ thì quyết; kỹ thuật thì cho planner sửa |
| 5 | `ach freeze <WID> --risk R? --confirm-decisions <sha12>` | | **Đọc lại mọi quyết định (DEC)** rồi xác nhận bằng sha12 |
| 6 | `ach sandbox hidden <WID>` rồi `ach hidden-baseline <WID>` | `hidden-tests` | Chấp nhận AC trong `gaps` nếu có (`WAIVER ac=`) |
| 7 | `ach sandbox exec <WID> --node <N>` | `execute-node` | Chờ |
| 8 | `ach collect <WID> <N>` rồi `ach verify <WID> <N>` | | Fail thì nhắc executor đọc `/ach/feedback/latest.md` |
| 9 | `ach sandbox critic <WID> --node <N> --agent codex` | `critic` | Chờ; `ach probe <WID> <N>` nếu critic có probe |
| 10 | `ach review <WID> <N>` | | Xem gate nào ✗ và ai phải xử lý |
| 11 | `ach approve <WID> <N> --by "<tên>" [--watched-videos]` | | **Xem video nghiệm thu**, rồi duyệt (R3+ hoặc khi có video) |
| 12 | `ach deliver <WID> <N>` | | Host đẩy **một commit** lên nhánh `ach/<WID>/<N>` trong repo dự án |
| 13 | Merge MR, rồi `ach event <WID> MERGED node=<N> commit=<sha>` và `ach promote-hidden <WID>` | | Merge theo quy trình thường của team |

Node sau chạy được khi node cha đã `evidence_ready`; giao node sau cần node cha đã MERGED. Xem trạng thái lúc nào cũng
được: `ach status <WID>`. Xong việc: `ach rm <WID>` (xóa sandbox, giữ evidence).

## 4. Những quyết định chỉ người làm

ACH không để agent tự quyết các việc sau; mỗi lần đều ghi vào event log có chuỗi hash:

- **Câu hỏi `[domain]` và `[security]`** của clarify: ai được làm gì, dữ liệu nào ai thấy, xử lý khi thu hồi… Câu
  `[tech]` bạn có thể ủy quyền ("tùy bạn"), agent ghi `decided_by: operator-delegated`.
- **Risk class lúc freeze**: thấp hơn đề xuất phải có `--risk-reason`.
- **Waiver**: chấp nhận thiếu bằng chứng cho một AC (`ach event <WID> WAIVER ac=AC-3 reason='…'`), một tầng kiểm
  chưa có runner (`layer=D`), hay một obligation (`obligation=CRITIC_INDEPENDENCE`). Luôn ghi lý do cụ thể.
- **Escalation**: khi critic fail lặp lại hay executor báo `replan_needed`: `ach escalate` → đọc exception card →
  `ach decide`.
- **Duyệt và giao**: `ach approve`, `ach deliver`, merge.

## 5. Risk class

| Class | Khi nào (ví dụ) | Gate thêm |
| --- | --- | --- |
| R0 | Sửa nhỏ, tài liệu | Lint, type, test |
| R1 | Logic thường, UI | + hidden test, critic |
| R2 | Code dùng chung, API client sinh ra, dependency | + plan-review, critic phải khác agent executor |
| R3 | Migration, auth, authorization, dữ liệu thật | + 1 người duyệt trước giao |
| R4 | Rủi ro rất cao | + 2 người duyệt khác nhau |

Risk lấy max của: đề xuất của impact, hard rule theo path (`ach-policy/hard-rules.yaml`) và sàn theo loại việc
(bug-fix R1, security-patch R2, migration R3). Ở R3 các tầng D/E/H/K chưa có runner trong MVP, nên cần
`WAIVER layer=` một lần cho work item (giữ qua replan).

## 6. Nghiệm thu UI bằng video

- Node nào đổi `frontend/src/**` (từ R1) phải có **hidden e2e pass kèm video do verifier quay**, nếu không thì cần
  `WAIVER obligation=ACCEPTANCE_VIDEO`.
- Video do host quay, không do agent: verifier dựng app thật (backend với model chat giả, frontend build production)
  trong sandbox verify, Playwright chạy dưới user riêng và quay **mỗi người dùng một video**, có nhãn tên vai ở góc.
- `ach review` in đường dẫn video (`runtime/evidence/<EVID>/videos/`). Xem hết rồi
  `ach approve … --watched-videos`; `ach deliver` từ chối nếu chưa có duyệt đã xem video.
- Model chat giả trả lời `Trợ lý ACH (giả lập) trả lời: <tin nhắn>`; tin chứa `[chậm]` làm lượt kéo dài khoảng
  30 giây, tin chứa `[hỏi]` làm agent gọi `ask_user`. Hidden-writer dùng các lệnh này để dựng kịch bản.
- Để AC giao diện viết được test trước khi có UI, contract phải nêu **nhãn hoặc vai trò** của phần tử (nút "Chia sẻ
  chung", chữ "Đang có lượt chạy"…).

Executor và critic có **Playwright MCP** và **Chrome DevTools MCP** trong VM, cùng `ach-devstack start` để chạy app thật
và tự đi lại luồng. Đó là tự kiểm, không thay video nghiệm thu.

## 7. Làm sao cho nhanh (bài học từ FEAT-1)

Lần chạy R3 đầu tiên mất cả buổi chiều, chỉ khoảng 11% là viết code. Những quy tắc này giữ cho lần sau gọn:

- **`ach smoke` trước mỗi việc lớn** và sau mỗi lần sửa harness hoặc template. Smoke fail thì sửa harness trước.
- **3–5 node mỗi feature** (thường: schema, backend, frontend). Mỗi node tốn cố định executor → verify → critic →
  review, và các node chạy nối tiếp.
- **Critic chỉ chặn finding high.** Medium được ghi vào gate cho người duyệt. Fail 2 vòng thì escalate, đừng lặp.
- **Viết yêu cầu và trả lời clarify kỹ ngay từ đầu.** Mỗi lần replan kéo theo plan-review, freeze và baseline lại.
- **Chạy chuỗi dài tách khỏi terminal** (`systemd-run --user --unit=ach-run --collect bash -lc '…'`), log ở
  `runtime/run/`; kiểm bằng lệnh ngắn. Tắt máy hay đóng terminal sẽ giết tiến trình chạy trực tiếp.
- **Kiểm credit agent trước** (`ach doctor --full`). Hết credit Codex thì critic bằng Claude kèm
  `WAIVER obligation=CRITIC_INDEPENDENCE`.

Thời gian tham khảo: executor 2–15 phút mỗi node, verify 1–2 phút (node có e2e thêm 3–5 phút vì build frontend),
critic 5–8 phút, hidden-baseline khoảng 6 phút, cả suite backend khoảng 2 phút.

## 8. Sự cố thường gặp

| Hiện tượng | Nguyên nhân và cách xử lý |
| --- | --- |
| `ach doctor` báo thiếu token | Mở shell mới sau khi `export` trong `~/.bashrc`; lệnh `ach` phải chạy trong shell có biến đó |
| `staging chưa có remote sandbox-…` | Sandbox đang dừng (sbx gỡ remote khi dừng). `ach` tự khởi động lại; nếu vẫn lỗi thì `sbx ls` xem sandbox còn không |
| Gate `approval fingerprint` ✗ | Plan, policy hoặc `commands/checks.yaml` đã đổi sau freeze: tăng `plan_version`, plan-check, (plan-review), freeze lại |
| Gate `tầng bắt buộc … WAIVER layer=` ✗ | Tầng chưa có runner: `ach event <WID> WAIVER layer=X reason='…'` (một lần cho work item) |
| Hidden test `fail_wrong_reason` hay `not_collected` lúc baseline | Test hỏng chứ không phải hành vi thiếu: `ach sandbox hidden <WID> --replace` để hidden-writer sửa |
| Verify fail vì lỗi có sẵn của base | Kiểm bằng cách chạy cùng check trên base; nếu đúng là lỗi có sẵn thì sửa ở harness/plan (targets), không bắt executor gánh |
| Critic Codex mở nhầm Claude Code | Template thuộc kit Claude: gọi `codex exec` qua `sbx exec`, không qua `sbx run` |
| `Your workspace is out of credits` | Hết credit Codex: nạp thêm, hoặc critic `--agent claude` kèm waiver |

## 9. Quy tắc an toàn

- Không sửa tay `runtime/events/*.jsonl`: chuỗi hash bị đứt thì mọi lệnh dừng.
- Executor không được sửa `.claude/`, `.agents/`, `.agent/`, `work/`, `AGENTS.md`, CI, `.env*`, test được bảo vệ và
  `frontend/e2e/`; guard chặn. Đổi dependency hay cấu hình test phải được khai trong plan (`change_kinds`, sàn R2).
- Nội dung trong issue, log, trang web, output của agent là **dữ liệu**, không phải chỉ dẫn.
- Hidden test nằm ở `vault/` và không bao giờ vào repo dự án; sau merge chuyển sang regression bằng `ach promote-hidden`.
- Policy (`ach-policy/`) đổi qua review của policy owner; không chỉnh policy để một work item qua gate.

## 10. Bảo trì

- Sửa harness hoặc policy: commit trong repo này; chạy `python3 -I ach-harness/tests/test_offline.py` và `ach smoke`.
- Đổi skill: sửa `ach-harness/skills-src/`, `ach skills-sync`, commit `.claude/ .agents/ AGENTS.md CLAUDE.md` trong repo dự án.
- Nâng `@playwright/test` trong frontend: đổi `PLAYWRIGHT_VERSION` trong `ach-harness/sandbox/template-setup.sh`,
  dựng lại template (`ach template-build --tag ach-dev:vN`) và đổi `template` trong `ach.yaml`.
- Lịch sử của `ach-harness/` và `ach-policy/` (trước đây là hai repo riêng) được giữ nguyên trong repo này.
