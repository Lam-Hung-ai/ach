# ach-harness: ACH MVP trên Docker Sandboxes

Harness cho giai đoạn P0 (shadow): người vận hành điều từng bước. Mọi vai agent chạy Claude Code (hoặc Codex) trong
sandbox sbx (microVM) riêng. Guard, lint, verifier, event writer và các gate là code tin cậy chạy trên host
(`bin/ach`): agent không với tới.

```
ach-harness/
├── bin/ach                      CLI của người vận hành (Python ≥ 3.13, PyYAML)
├── skills-src/                  NGUỒN DUY NHẤT của skill và bootstrap
│   ├── skills/<12 skill>/SKILL.md
│   ├── shared/*.md              reference dùng chung (corners, test-quality, …)
│   ├── shared.yaml              reference nào chép vào skill nào
│   └── rules/ach-bootstrap.md   bootstrap → vùng rào trong AGENTS.md của repo
├── rulesync.jsonc               cấu hình rulesync (Claude Code + Codex)
├── commands/checks.yaml         lệnh tin cậy của verifier (command_ref: harness:<id>) và cấu hình black-box
├── sandbox/template-setup.sh    toolchain cho template sbx (ach-dev:v1), user achapp/achrunner, /opt/ach-runner
├── sandbox/blackbox_app.py      launcher chạy app candidate thành HTTP server cho hidden test black-box
├── THIRD_PARTY_NOTICES.md
└── .build/                      (gitignore) bản ráp và bản render của skill
```

Thêm vào PATH: `export PATH="$HOME/code/ach/ach-harness/bin:$PATH"`.

## Skill

| Skill | Vai | Sandbox | Ra |
| --- | --- | --- | --- |
| `diagnose` | planner (bug-fix) | clone, nhánh plan, template | `work/<WID>/diagnosis.md`, `probes/` |
| `clarify` | planner | clone, nhánh plan, `/ach/decisions` ro | `contract.md`, `decisions.md` |
| `impact` | planner | clone, nhánh plan, `/ach/policy` ro | `impact.md` |
| `plan-dag` | planner | clone, nhánh plan | `plan.yaml` |
| `plan-review` | reviewer độc lập | session, `/ach/{plan,policy,prior}` ro | `out/findings.yaml` |
| `hidden-tests` | hidden-writer | session, `/ach/repo` ro, `/ach/hidden` rw | `vault/hidden/<WID>/` (black-box API + unit) |
| `execute-node` | executor | clone, nhánh node, template | code, `/ach/handoff/{handoff.md,report.md,attestations.yaml}` |
| `critic` | critic độc lập | session, `/ach/{plan,base,candidate,evidence,prior}` ro | `out/findings.yaml`, `out/probes/` |
| `evidence-summary` | tóm tắt | session, `gate.yaml`, `/ach/{plan,evidence,critic,handoff}` ro (bản chụp) | `out/summary.md` |
| `retro` | learning | session, retro bundle ro | `out/candidates/*.md` |
| `exception-card` | escalation | session, `facts.yaml` | `out/card.md`, `out/card.yaml` |
| `knowledge-bootstrap` | brownfield | session, repo ro (có lịch sử) | `out/candidates/*.md` (unit schema 3, `check-<slug>.md`), codekb, `verify.md` |

Sửa skill: sửa trong `skills-src/`, rồi `ach skills-sync` (ráp reference dùng chung, chạy rulesync, sinh
`.claude/skills/` và `.agents/skills/` trong repo, bootstrap vào vùng rào của `AGENTS.md`), rồi commit trong
repo dự án. `ach skills-sync --check` báo drift (exit 1). Bản render cho session dir tự làm mới khi `skills-src`
đổi. Rulesync version pin trong `ach.yaml`.

Claude Code gọi skill bằng `/tên`, Codex bằng `$tên`. Mọi skill có `disable-model-invocation`: chỉ chạy khi
người gọi.

## Thiết lập một lần

```bash
ach doctor                                   # xem còn thiếu gì (Python ≥ 3.13, sbx, policy, chuỗi event, kg-check)
ach policy-sync --init deny-all --apply      # network deny-all + chỉ mở Anthropic; settings bảo mật; lỗi thì exit 1
sbx daemon restart                           # để ssh.agentForwardingEnabled=false có hiệu lực
sbx secret set anthropic                     # API key, proxy chèn vào; agent chỉ thấy sentinel (hoặc auth: oauth_env, dưới)
ach template-build                           # ~15 phút: uv/Python 3.14, Node 24/pnpm, PostgreSQL 18, dbmate, Chromium +
                                             # Playwright, MCP trình duyệt, codex, user achapp/achrunner. Template cũ: dựng lại.
ach skills-sync                              # sinh skill vào repo dự án
# commit thay đổi của repo ach (harness, policy) và khung ACH trong repo dự án (sandbox chỉ thấy file đã commit), rồi:
ach doctor
ach smoke                                    # ~3–5 phút: chạy thử runner black-box API + e2e có video trên base
```

Credential: **không** `/login` trong sandbox. Hai cách, chọn trong `ach.yaml`:
- Mặc định (bỏ trống `auth`): API key qua proxy, `sbx secret set anthropic`. Credential không vào VM.
- `auth: oauth_env`: token subscription từ `claude setup-token`, export trên host (`CLAUDE_CODE_OAUTH_TOKEN`). Proxy
  của sbx chỉ chèn `x-api-key` nên không dùng được cho OAuth token (đã thử: 401). Host truyền token bằng
  `sbx create -e CLAUDE_CODE_OAUTH_TOKEN` (chỉ tên biến, giá trị không lên dòng lệnh) vào VM của các vai có agent
  (plan, plan-review, hidden, exec, critic, summary, retro, escalate, bootstrap) và bỏ `apiKeyHelper` của kit
  claude. Sandbox verify/probe/curate không bao giờ nhận token. Đánh đổi: token nằm trong VM nơi agent có sudo.
  Bù lại: network deny-all (chỉ host Anthropic), guard CHẶN diff và plan có chuỗi giống credential, host che
  chuỗi đó (theo mẫu và theo đúng giá trị token) mỗi khi đọc hay chép output của agent. Chạy `ach` từ shell đã có
  biến (mở shell mới sau khi sửa `~/.bashrc`). Codex: dùng cơ chế secret/proxy của sbx nếu có cho OpenAI; nếu không, coi sandbox codex là có giữ
credential và không dùng codex cho vai đọc repo hay tài liệu không tin cậy (retro, bootstrap, exception-card).

Trước khi tạo bất kỳ sandbox nào, host kiểm (preflight): global policy đã khởi tạo, không phải `allow-all` hay
`balanced`, và xác nhận được `ssh.agentForwardingEnabled=false`. Không xác nhận được thì dừng.

Repo gốc `~/code/ach` có `.gitignore` loại `runtime/*` (trừ README) và `vault/{hidden,regression,eval}`: dữ liệu chạy
và hidden test không bao giờ vào git.

## Một work item, từng bước

Tên sandbox dạng `ach-<yymmdd>-<id>-<hash4>-<vai>…`: dùng đúng tên CLI in ra ở dòng "Gắn vào sandbox".

| # | Lệnh trên host | Trong sandbox | Gate trên host |
| --- | --- | --- | --- |
| 1 | `ach new FEAT-1 doi-ten-folder --type feature --request "…"` (hoặc `--request-file f.md`, `--attach spec.md`) | | host ghi `work/<WID>/request.md` và sha256 vào event (nguồn `[req]`) |
| 2 | `ach sandbox plan <WID>` → `sbx run --name <tên in ra>` | (bug-fix: `diagnose`) → `clarify` → `impact` → `plan-dag` | `/ach/decisions`: mọi quyết định của chính work item, và phạm vi `project`/`module:<m>` của item khác |
| 3 | `ach plan-check <WID>` | | guard nhánh plan: chỉ các file hồ sơ trong `work/<WID>/` (`diagnosis, contract, decisions, impact, plan, replan-*, probes/`), `request.md` khớp sha; lint contract (dòng `- **AC-n**`, tag nguồn, `[doc:]` không trỏ code hay knowledge, `[req]` cần request); `impact.md` có `## Đề xuất risk class` bằng `risk_class_proposed`; chạm interface API cần `## Interface delta` và `CHECK-CONTRACT-OPENAPI`; sàn risk theo task type; `kg-check`; in `targets` và sha12 của `decisions.md` |
| 4 | risk ≥ R2: `ach sandbox plan-review <WID>` | `plan-review` (có `/ach/policy`, `/ach/prior`) | |
| 5 | `ach freeze <WID> --risk R1 --confirm-decisions <sha12> [--risk-reason "…"] [--accept-assumptions] [--ack-unknown-units]` | | chỉ nhận đúng commit đã plan-check; in mọi DEC, người xác nhận bằng sha12; risk = max(chọn, hard rule, sàn task type, risk hiện tại); thấp hơn đề xuất cần `--risk-reason`; verdict plan-review do host tính (finding cũ không nêu là còn mở), chụp lại findings; unit mandatory `unknown` hoặc khớp mà chưa effective cần `--ack-unknown-units`; replan không được bỏ hay đổi node đã giao |
| 6 | `ach sandbox hidden <WID>` | `hidden-tests` | |
| 7 | `ach hidden-baseline <WID>` (sửa: `ach sandbox hidden <WID> --replace` để thấy `/ach/baseline` mới) | | MANIFEST (`kind: api` ↔ `be-blackbox-hidden`, test black-box không import app, file nằm dưới thư mục hidden, covers, chữ ký, `why_pass_on_base`, gaps là ID contract); test "mới" fail **đúng lý do**; chỉ có gaps: đạt khi mọi gap có `WAIVER ac=` |
| 8 | `ach sandbox exec <WID> --node T1` | `execute-node` | risk ≥ R1 (hoặc có MANIFEST): baseline pass cho plan và vault hiện tại; khóa hidden của node (bản chụp `hidden-locked/<node>`); node có cha: cha `evidence_ready`, bắt đầu từ candidate của cha; ghi `/ach/feedback/context.md` |
| 9 | `ach collect <WID> T1` | | guard git diff: vùng cấm (kể cả `.gitattributes`), scope, symlink, `[DEBUG-`, dependency/cấu hình verifier không khai `change_kinds` (chặn), test có sẵn sửa mà không khai (cờ), unit mandatory khớp diff mà chưa giao (chặn, giao lại qua `context.md`); exit ≠ 0 khi chặn |
| 10 | `ach verify <WID> T1` | | check thấy được trên cây sạch; hidden API **black-box** ở sandbox riêng (app dưới `achapp`, test dưới `achrunner`, chỉ HTTP); hidden unit/vitest ở sandbox khác (in-process, tín hiệu phụ); hidden của node tổ tiên và regression đã merge vào commit này; junit; exit ≠ 0 khi fail |
| 10b | fail → gắn lại sandbox exec: "đọc /ach/feedback/latest.md" | | lặp 9–10 |
| 11 | `ach sandbox critic <WID> --node T1 --agent codex` | `critic` | từ R2 agent critic phải khác executor (hoặc `WAIVER obligation=CRITIC_INDEPENDENCE`) |
| 12 | (tùy chọn) `ach probe <WID> T1` | | probe in-process của critic (chỉ file dưới thư mục hidden) trên candidate và base, cùng luật chữ ký; gắn với phiên critic; log host nằm ngoài mount |
| 13 | `ach review <WID> T1` | | EVIDENCE_READY: evidence khớp tree, approval fingerprint, baseline đúng digest node; mọi AC Met (hidden, hoặc `WAIVER ac=` từ R1); AC `Kiểm: api` có hidden black-box pass từ R1; tầng bắt buộc thiếu cần `WAIVER layer=<X>`; node cha đạt; handoff không `blocked`/`replan_needed`; critic theo plan version hiện tại, verdict **do host tính**; ghi `review/<node>.yaml` |
| 14 | (tùy chọn) `ach sandbox summary <WID> --node T1` | `evidence-summary` | |
| 15 | R3/R4, obligation human (migration) hoặc evidence có video nghiệm thu: xem video rồi `ach approve <WID> T1 --by "<tên>" --watched-videos [--note …]` (R4: hai người khác nhau) | | APPROVED gắn với tree, evidence và sha256 của video đã xem |
| 16 | `ach deliver <WID> T1` | | tính lại **toàn bộ** gate lúc giao (đổi policy, vault, critic, probe, cha thì thu hồi); node cha đã MERGED (giao cha, merge, ghi MERGED trước); base trôi: merge commit với base mới, verify lại (`mode: merge`, cùng luật trace), duyệt lại trên tree hợp nhất; đẩy **một commit do host tạo** từ đúng tree đã verify lên `ach/<WID>/<node>` |
| 17 | merge MR; `ach event <WID> MERGED node=T1 commit=<sha>`; `ach promote-hidden <WID>` | | MERGED: node đã giao, commit nằm trên nhánh chính và **tree của nó bằng đúng tree đã giao** (fast-forward, merge commit, squash đều được nếu base chưa đi tiếp; base đi tiếp thì `ach deliver` lại rồi merge bản mới); promote lấy bản hidden đã khóa của node đã merge, gắn `merged_commit` |
| 18 | `ach mine <WID>` → `ach sandbox retro <WID>` | `retro` | bundle đã lọc hidden; diff fail→pass, recurrence theo chữ ký, incident, quyết định đáng thành BR |
| 19 | `ach curate list\|check\|decide <WID> …` | | check đề xuất phải fail **đúng chữ ký** trên commit lỗi, pass trên commit sửa **và** nhánh chính; lần chứng minh mới nhất quyết định; `--as unit` cần bằng chứng hoặc nguồn có thẩm quyền |
| 20 | `ach rm <WID>` | | xóa sandbox, giữ evidence |

Base trôi và **xung đột** khi deliver: `ach sandbox exec <WID> --node T1 --rebase` mở attempt mới mà điểm bắt đầu
là bản host merge base mới vào; diff cũ ở `/ach/feedback/previous-candidate.patch` để executor áp lại (executor
không bao giờ tự rebase). Bắt đầu lại trên cùng base (hidden đổi sau khi node bắt đầu, hay hướng làm sai):
`--restart`. Cả hai tạo nhánh mới `…-a<n>`; node đã giao thì quyền giao bị thu hồi và nhánh đã đẩy bị gỡ.

Node phụ thuộc: `ach sandbox exec <WID> --node T2` chỉ chạy khi T1 đã `evidence_ready`, bắt đầu từ candidate của T1
(sau replan, host tự merge plan commit mới vào). Review của T2 đòi candidate T2 chứa candidate hiện tại của T1;
deliver T2 đòi T1 đã giao. Tối đa một cha.

Mọi `ach sandbox <vai>` nhận `--agent claude|codex` (mặc định `agent:` trong `ach.yaml`, không có thì claude) và
`--replace`; `ach escalate` và `ach bootstrap` cũng nhận `--agent`. Chạy critic bằng agent khác executor là cách rẻ
nhất để có góc nhìn độc lập.

Bất cứ lúc nào: `ach status [<WID>]`. Mọi lần đọc event (mọi gate) đều kiểm chuỗi hash: log bị sửa thì mọi lệnh
dừng; `ach doctor` kiểm mọi luồng event, kể cả `knowledge`.

Escalation: `ach escalate <WID> --reason "…" [--node T1] [--agent …]` → skill `exception-card` →
`ach decide <WID> ESC-0001 <A|B|C> --scope <work_item|module:<m>|project> [--weakens-control yes|no] [--supersede] --note "…"`.
Phạm vi rộng hơn work item cần `out/card.yaml` hợp lệ và `--weakens-control`; host còn tự coi phương án là nới kiểm
chứng nếu lệnh của nó chứa `WAIVER`, `--waive`, `--accept-assumptions`, `--ack-unknown-units`, `--risk R0`,
`ABANDONED`; phương án nới kiểm chứng chỉ được phạm vi `work_item`. Lệnh trong thẻ được in kèm nhãn không tin cậy.
Quyết định lại cùng ESC cần `--supersede`. Phạm vi rộng tạo candidate cho `ach curate`.

Knowledge:
- `ach kg-check [--ref <ref>]`: kiểm unit trong `.agent/knowledge/` (schema 3, ID duy nhất, tiền tố ID khớp type
  CON/BR/INV/PAT/ANTI/XM/ARCH/CV, owner khác rỗng, unit mandatory BR/INV/CON có authority có thẩm quyền, `enforced_by`
  có trong check registry, `behaviors` có trong behavior registry, `relationships` trỏ tới unit có thật, không có
  `restricted`, `INDEX.md` liệt kê đúng ID). `plan-check` và `doctor` gọi nó.
- `ach kg-approve <UNIT-ID> --pr <ref> --by "<tên>"`: sau khi PR unit đã merge, ghi `KNOWLEDGE_APPROVAL_RECORDED` cho
  digest của unit trên origin/<base>. Chỉ unit đã approve mới là căn cứ (effective).
- `ach kg-revoke <UNIT-ID> --reason "…" --by "<tên>" [--digest <sha>]`: thu hồi approval; unit hết effective.
- Brownfield: `ach bootstrap <module>` → skill `knowledge-bootstrap` → `ach curate list bootstrap:<module>/<timestamp>`
  (cùng `check`, `decide`).

Curation: `ach curate check <WID> --candidate <path> [--check harness:<id>] [--target …] [--fail-commit …]
[--pass-commit …] [--failure-signature '<regex>']`. Check chạy test (pytest, vitest) bắt buộc có chữ ký lỗi (trong
`proof` hoặc cờ). `ach curate decide <WID> --candidate <path> --as check|unit|work-item|question|harness|drop`.

Event của người vận hành (`ach event <WID> <TYPE> key=value…`). WAIVER gắn với `plan_version` lúc ghi (ghi trước lần
freeze đầu thì chỉ có hiệu lực tới lần replan đầu); waiver `ac=`/`layer=`/`regression=` hết hiệu lực khi replan.
Obligation nào waive được nằm ở `ach-policy/obligations.yaml` (REPRODUCTION, DEPENDENCY_RESCAN, CRITIC_INDEPENDENCE,
PLAN_REVIEW), không ở repo dự án.
- `WAIVER ac=AC-3 reason=…`: chấp nhận AC không có hidden test (risk ≥ R1).
- `WAIVER layer=F reason=…`: chấp nhận tầng kiểm chứng bắt buộc còn thiếu.
- `WAIVER obligation=REPRODUCTION reason=…`: bug-fix không tái hiện được mà vẫn đi tiếp (planner ghi DEC nêu nó).
- `WAIVER obligation=CRITIC_INDEPENDENCE reason=…`: từ R2, critic chạy cùng agent với executor.
- `WAIVER regression=<id> reason=…`: hành vi cũ đổi có chủ đích, regression ẩn đó không còn đúng.
- `MERGED node=T1 commit=<sha>` (tree phải bằng tree đã giao), `ROLLED_BACK node=T1 reason=…` (node thành
  `rolled_back`), `NOTE kind=incident text=…` (incident đi vào retro), `ABANDONED reason=…` (thu hồi mọi node đã
  sẵn sàng hay đã giao, chặn mọi gate sau đó).

Executor khai trong `/ach/handoff/attestations.yaml`: `test_changes` (mọi test có sẵn đã sửa hay xóa, kèm `ref`
AC/INV/DEC) và `obligations` (obligation `attested` của loại việc, kèm `evidence` không rỗng). Host kiểm định dạng và
chép cho critic như dữ liệu không tin cậy.

## Chạy nhanh (bài học lần chạy đầu, FEAT-1)

Lần chạy R3 đầu tiên mất cả buổi chiều, chỉ khoảng 11% là viết code. Quy tắc để lần sau nhanh hơn:

- **Chạy thử harness trước việc lớn:** sau mỗi lần sửa harness/template, chạy `ach smoke` (khoảng 5 phút). Lệnh này
  dựng app thật trong sandbox verify, chạy một test API black-box và một kịch bản e2e có video (model giả `[chậm]`,
  `[hỏi]`). Smoke fail thì sửa harness trước, đừng mở work item.
- **`ach doctor --full`** kiểm thêm Codex còn gọi được (credit), nếu `ach.yaml` có `codex_auth: file`.
- **Ít node:** plan 3–5 node (schema, backend, frontend). Mỗi node tốn cố định executor → verify → critic → review
  và các node nối tiếp nhau.
- **Critic chỉ chặn high;** medium ghi vào gate cho người duyệt. Fail quá 2 vòng thì `ach review` nhắc
  `ach escalate`: người quyết, không lặp executor ↔ critic.
- **Sửa harness giữa chừng không bắt replan:** approval fingerprint chỉ gồm plan, policy và `commands/checks.yaml`,
  không gồm revision code harness. Waiver tầng (`layer=`) giữ qua replan; waiver `ac=`/`regression=` thì không.
- **Chạy chuỗi dài tách khỏi phiên điều khiển:** `systemd-run --user --unit=ach-run --collect bash -lc '…'`, log ở
  `runtime/run/`; kiểm bằng lệnh ngắn (`systemctl --user is-active ach-run`, `tail runtime/run/progress.log`), đừng để
  một lệnh chờ dài sở hữu tiến trình.

## Nghiệm thu UI bằng video và MCP trình duyệt

- **Video do host quay, không do agent.** Hidden-writer viết kịch bản Playwright (`kind: e2e`,
  `harness:fe-e2e-hidden`, file dưới `frontend/e2e/hidden/`, helper `ach-e2e`). Verifier dựng app thật trong
  sandbox verify: backend bằng launcher của harness (PostgreSQL tạm, mailer giả, model chat giả trả lời
  `Trợ lý ACH (giả lập) trả lời: <tin nhắn>`) và frontend `next build`, cả hai dưới user `achapp`. Playwright chạy dưới
  `achrunner`, chỉ tới được cổng 3000/8765, và quay video từng actor. Host lấy video về
  `runtime/evidence/<EVID>/videos/` kèm sha256.
- Node đổi `frontend/src/**` từ R1 (`ach-policy/hard-rules.yaml: acceptance_video`): `ach review` đòi một hidden e2e
  của node PASS kèm video, hoặc `WAIVER obligation=ACCEPTANCE_VIDEO`. `ach review` in đường dẫn video; `ach deliver`
  đòi một APPROVED có `--watched-videos` trên đúng evidence đó (cả ở R1/R2).
- **Executor và critic** có Playwright MCP và Chrome DevTools MCP (cài trong template, chạy offline) cùng
  `ach-devstack start [repo]` để chạy app thật trong VM và tự đi lại luồng. Critic dùng template, budget executor và
  mạng tải dependency (`network.yaml: role_allow.critic`); critic chạy code candidate trong VM của nó.
- Template `ach-dev:v2` có Chromium (Playwright 1.65.2 khớp lockfile frontend), `/opt/ach-e2e`, `@playwright/mcp`,
  `chrome-devtools-mcp`. Nâng `@playwright/test` trong frontend thì đổi `PLAYWRIGHT_VERSION` trong
  `sandbox/template-setup.sh` và dựng lại template.

## Task type và risk class

Task type quyết định **bước nào chạy**; risk class quyết định **độ sâu kiểm chứng**. Không gộp hai trục.

| Task type | Sàn risk | Bước đặc thù |
| --- | --- | --- |
| bug-fix | R1 | `diagnose` trước `clarify` (`Kết quả:` đúng một giá trị); hidden test tái hiện `expect_on_base: fail` có `failure_signature`; executor commit test trước bản sửa; attested `AFFECTED_IMPLEMENTATION` |
| feature | – | chạm interface API: `## Interface delta` và `CHECK-CONTRACT-OPENAPI`; attested `ARCHITECTURE_CONSTRAINTS` |
| refactor | – | mục "Hành vi hiện tại cần giữ" không rỗng; hidden test `expect_on_base: pass`; attested `CALLERS` |
| migration | R3 | `## Kế hoạch migration`; diễn tập trên PostgreSQL dùng một lần; attested `ROLLBACK_STRATEGY`; `ach approve` |
| security-patch | R2 | `## Ràng buộc bảo mật`; critic luôn bật lens bảo mật; attested `ADVISORY_FACTS`, `REACHABILITY` |

| | R0 | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- | --- |
| tầng bắt buộc (`thresholds.yaml`) | A B C | + F G | + D E J | + H K | + I |
| plan-review | – | – | bắt buộc | bắt buộc | bắt buộc |
| hidden test cho mọi AC | – | bắt buộc (hoặc `WAIVER ac=`); AC `api` cần black-box | như R1 | như R1 | như R1 |
| baseline pass trước executor | khi có MANIFEST | bắt buộc | bắt buộc | bắt buộc | bắt buộc |
| critic | – | bắt buộc | + lens bảo mật, agent khác executor | như R2 | như R2 |
| `ach approve` trước deliver | – | – | – | một người | hai người |

Tầng bắt buộc chưa có check thì `ach review` chặn cho tới khi có `WAIVER layer=<X>`. Ở R0, AC không có hidden test
chỉ Met khi có một check chạy test (không phải lint/typecheck) pass; không thì Unverified. `CHECK-BE-SECURITY` thuộc
tầng G. Hard rule, sàn task type, guard và risk hiện tại chỉ nâng risk, không bao giờ hạ.

Phạm vi pilot đề xuất: bắt đầu với R0–R1 (feature nhỏ, bug-fix), một work item một lúc. Các tầng D/E/F/H/I/K chưa có
runner nên R1 trở lên luôn cần `WAIVER layer=` cho F (và hơn thế ở R2+): đó là quyết định có ý thức, không phải thủ tục.

## Bảo đảm và giới hạn đã biết của MVP

Bảo đảm (chạy trên host):
- Executor không thấy hidden test, policy, secret của host hay `.env`; không ghi được `.git` của repo thật.
- Planner chỉ ghi được đúng các file hồ sơ trong `work/<WID>/`; `request.md` được so với sha host ghi; mọi thay đổi
  khác ở plan commit bị chặn trước khi thành base của executor. DEC `decided_by: operator` được người vận hành xác
  nhận lại lúc freeze bằng sha của `decisions.md`; freeze chỉ nhận đúng commit đã plan-check.
- Contract lint: mọi AC, INV, non-goal có nguồn; `[code:]` không làm căn cứ cho hành vi mới; giả định cần DEC;
  `[K:]` chỉ trỏ tới unit effective.
- Guard chặn vùng cấm (kể cả `.gitattributes`), test được bảo vệ, ngoài `allowed_paths`, symlink thoát repo,
  submodule, lịch sử viết lại, `[DEBUG-` còn sót, file dependency hay cấu hình verifier khi node không khai
  `change_kinds`; gắn cờ mọi dòng nới oracle và test có sẵn bị sửa mà không khai.
- Host chỉ chép và đọc file thường từ output của agent (handoff, `out/`, hidden, probe), không đi theo symlink; ghi
  file của host ở chỗ sandbox có thể chạm tới bằng `O_NOFOLLOW`; log và kết quả của probe/curate nằm ngoài mount.
  Output của critic và handoff được chụp lại trước khi mount cho vai khác.
- Cây chạy verifier xuất đúng blob của git tree (không qua `git archive`, nên `.gitattributes` không làm cây chạy
  khác tree đã định danh).
- Verifier đọc check registry tại plan commit, gọi thẳng binary, chạy trong sandbox mới không có model API.
  `targets` của plan không ghi đè targets cố định của registry và chỉ là path. Kết quả lấy từ junit (exit 0 mà 0 case
  pass là `no_tests`; junit có failure là `fail`). Evidence ghi `pending` trước, gắn snapshot. Chạy không được là
  `could_not_run`, không bao giờ là pass.
- Hidden test API là **black-box**: app của candidate chạy dưới user `achapp` (không sudo), test cài cho `achrunner`
  (home 700) **trước** khi code candidate chạy trong sandbox đó, chỉ gọi HTTP; junit do `achrunner` ghi, host đọc
  qua `sudo -u achrunner`. Hidden được chụp một lần (lint, digest, chạy, event cùng một bản), khóa theo node khi
  node bắt đầu.
- Critic gắn với commit, tree và plan version; finding sai chỉ được loại bằng probe của chính phiên critic đó, có đối
  chứng ở base.
- Delivery: gate tính lại lúc giao; approval gắn với tree và evidence sẽ giao; base trôi thì verify lại merge commit;
  giao **một commit do host tạo** từ đúng tree đã verify (lịch sử trung gian của agent không rời staging); MERGED
  được đối chiếu với git; regression chỉ lấy từ bản hidden đã khóa và chỉ chạy trên commit đã chứa thay đổi đó.
- Event chỉ-thêm, có khóa file, chuỗi hash được kiểm ở **mọi** lần đọc, che secret; `ach event` chỉ nhận event của
  người vận hành. State ghi nguyên tử.

Giới hạn (P1):
- Black-box runner và việc tiến trình nền (`setsid nohup`) sống qua `sbx exec` mới kiểm bằng đọc code: phải nghiệm
  thu trên sbx thật trước pilot.
- Hidden unit và vitest vẫn chạy in-process cùng code candidate (sandbox riêng, file hidden được khôi phục trước mỗi
  test): chỉ là tín hiệu phụ (`hidden_inprocess`).
- Verifier vẫn cài toolchain từ lockfile của candidate; chỉ được phép khi node khai `change_kinds` (sàn R2, critic
  xét). Toolchain pin từ plan commit chưa làm.
- Danh tính người duyệt chỉ là tên gõ vào `--by` (R4 "hai người" là hai chuỗi khác nhau).
- Resolver knowledge chỉ khớp `activation.paths`; selector khác là `unknown`, người xác nhận. Chưa có context receipt,
  epoch, giao qua SessionStart, revalidate theo `revalidate_on`.
- Hook trong sandbox không đáng tin (agent có sudo trong VM); mọi gate ở host.
- Tầng D/E/F/H/I/K chưa có check (Playwright, perf, …): mỗi tầng bắt buộc còn thiếu cần `WAIVER layer=`.
- Chưa có: lệnh `ach incident` riêng, mining transcript của agent, retry theo tiến độ do host đo, reconcile state với
  event khi resume.
- `backend/AGENTS.md` (131 KB) vượt giới hạn 32 KiB mặc định của Codex: `ach` tự đặt `project_doc_max_bytes` trong
  `~/.codex/config.toml` của sandbox Codex.
- Event store và evidence nằm trên đĩa local, chưa có object lock hay backup.

Thêm sau vòng kiểm cuối:
- Log của sandbox black-box không chứa dữ liệu ẩn (lệnh chuyển test được che); evidence cho critic/summary/retro dựng
  theo allowlist (chỉ log check thấy được và setup thấy được).
- Runner `achrunner` bị iptables chặn mọi kết nối trừ `127.0.0.1:<port app>` (DB tạm, egress); không cô lập được thì
  không chạy test black-box. App phải còn sống (PID) trong suốt health check có deadline.
- `ach review` từ chối node merged/rolled_back; `ach curate decide` quyết định lại cần `--supersede`; mở phiên critic
  mới thu hồi quyền giao cũ.
