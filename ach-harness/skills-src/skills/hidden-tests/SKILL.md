---
name: hidden-tests
description: ACH hidden-writer. Viết hidden test hành vi từ contract (trước khi executor bắt đầu) vào /ach/hidden kèm MANIFEST.yaml có covers, seam, kỳ vọng trên base và chữ ký lỗi; test API là black-box gọi HTTP; test e2e là kịch bản Playwright trên app thật mà verifier quay video làm bằng chứng nghiệm thu; sửa theo kết quả ach hidden-baseline. Executor không bao giờ thấy các test này. Gọi với <WID>.
disable-model-invocation: true
targets: ["*"]
---

# hidden-tests <WID>

Bạn là **Hidden-writer**. Mount:
- `/ach/repo` (chỉ đọc): repo tại plan commit đã freeze. Đọc `/ach/repo/work/<WID>/{contract,decisions,plan}`
  (`.md`/`.yaml`) và `diagnosis.md` nếu là bug-fix.
- `/ach/hidden` (ghi được): thư mục hidden của riêng work item này.
- `/ach/baseline` (chỉ đọc): có khi đã chạy `ach hidden-baseline` ít nhất một lần; bản mới nhất chỉ thấy sau khi
  người vận hành mở lại sandbox bằng `ach sandbox hidden <WID> --replace`. Chứa `evidence.yaml` và log.
- Thư mục hiện tại: ghi chú, `out/contract-gaps.md`.

Sandbox này **không có toolchain**: bạn không chạy được test. `ach hidden-baseline` trên host là lần chạy duy
nhất; viết cẩn thận để test thu thập được và lỗi đúng lý do.

Đọc `references/test-quality.md` và `references/corners.md`.

## Nguyên tắc

- **Chỉ kiểm điều contract nói.** Hành vi contract không nêu thì ghi vào `out/contract-gaps.md`, không viết test.
  Viết từ contract và interface công khai, không từ cài đặt (cài đặt mới chưa tồn tại).
- **Mỗi AC ít nhất một test.** AC có đường lỗi hoặc biên thì có test cho đường đó. Mỗi INV có một test; INV
  tenant (organization khác không thấy, không sửa được) luôn có test.
- **Test chặn cần đối chứng dương**: cho actor hợp lệ làm đúng thao tác và assert thành công, rồi mới assert
  actor kia bị chặn và đọc lại thấy dữ liệu không đổi. Thiếu đối chứng thì test pass cả khi route chưa tồn tại.
- **Bug-fix đã tái hiện** (`diagnosis.md`: `Kết quả: reproduced`): biến repro tối thiểu thành test ở seam đúng mà
  diagnosis chỉ ra, `expect_on_base: fail`, chữ ký lỗi lấy từ diagnosis. Thêm ít nhất một biến thể ngoài repro tối
  thiểu (executor thấy được diagnosis). Không tạo triệu chứng bằng cách ghi thẳng trạng thái hỏng vào DB.
- **Bug-fix chưa tái hiện** (người vận hành đã `WAIVER obligation=REPRODUCTION`, có DEC trong `decisions.md`):
  không có repro để bám. Viết test từ hành vi đúng mà contract nêu; `expect_on_base: fail` chỉ khi contract chỉ rõ
  base đang sai thế nào, và chữ ký lấy từ lỗi contract mô tả (không từ diagnosis); còn lại `pass` kèm
  `why_pass_on_base`. Ghi trong ghi chú rằng không có test tái hiện lỗi gốc.
- **Giữ hành vi** (refactor, "Hành vi hiện tại cần giữ"): `expect_on_base: pass`.
- Corner mà contract xử lý thành AC thì có test; corner chỉ là giả định `Gn` thì không.

## Seam, loại test và oracle

Seam của AC là dòng `Kiểm:` trong contract và `observable_via` của node trong `plan.yaml`:

| `Kiểm:` | Loại | `check` | Chạy thế nào |
| --- | --- | --- | --- |
| `api` | `kind: api` | `harness:be-blackbox-hidden` | **Black-box**: app của candidate chạy thành HTTP server thật (user `achapp`), test chạy ở user khác (`achrunner`), chỉ gọi HTTP |
| `unit` | `kind: unit` | `harness:be-pytest-hidden` (frontend: `harness:fe-vitest-hidden`) | In-process trong pytest/vitest của repo; chỉ là tín hiệu phụ (trace ghi `hidden_inprocess`) |
| `e2e` | `kind: e2e` | `harness:fe-e2e-hidden` | **Black-box trên trình duyệt**: backend + frontend (build production) của candidate chạy dưới `achapp`, Playwright chạy dưới `achrunner`; **mọi test được quay video** làm bằng chứng nghiệm thu |
| `command`, `migration`, `manual` | | | `gaps` (không có runner) |

Ở risk ≥ R1, AC `Kiểm: api` chỉ được tính Met khi có test **black-box** pass (hoặc người vận hành `WAIVER ac=`).
Node đổi UI (`frontend/src/**`, từ R1) chỉ qua `ach review` khi có ít nhất một test `kind: e2e` của node pass kèm
video; người duyệt xem video trước khi giao. Tính năng có giao diện: viết ít nhất một kịch bản e2e đi trọn luồng
chính của AC (kể cả khi AC đó đã có test api), đặt `node` là node làm UI.

Mọi giá trị trong assert (status code, tên field, error code) truy về một câu trong contract, `## Interface delta`
hoặc `decisions.md`; ghi câu đó vào `oracle`. Contract không chốt chi tiết nào thì không assert nó và ghi vào
`out/contract-gaps.md`.

### Test black-box (`kind: api`)

Môi trường chạy (do harness dựng, giống `tests/fixtures` của repo):
- Base URL: `os.environ["ACH_BASE_URL"]` (`http://127.0.0.1:8765`). API dưới `/api/v1/...`, health ở `/health`.
- App dùng PostgreSQL tạm, Redis giả, storage giả, mailer giả. **Một app và một DB dùng chung cho mọi test của lần
  chạy**: mỗi test tự tạo dữ liệu riêng (email, tên ngẫu nhiên bằng `uuid4().hex`), không giả định DB rỗng.
- Runner chỉ có `pytest`, `httpx`, `pytest-timeout`; mỗi test tối đa 120 giây. cwd là `~/hidden/backend`, nơi chỉ có
  file hidden của bạn: không có code app, không có `tests/conftest.py` hay fixture của repo.
- **Không import** `app`, `tests.fixtures`, `tests.support`, `tests.conftest` (host từ chối MANIFEST). Helper chung
  đặt trong `conftest.py` của chính thư mục `<wid_slug>/` (chỉ dùng `httpx`, stdlib).
- Đăng nhập qua API (đăng ký, xác thực, đăng nhập như người dùng thật; đọc luồng ở `/ach/repo/backend/src/app/
  modules/auth/router.py` và test có sẵn ở `/ach/repo/backend/tests/api/` để biết request đúng). POST dùng cookie
  phải gửi header `Origin: http://localhost:3000` (CSRF).
- Route phụ của harness: `GET /__ach/mailbox` trả thư app đã "gửi" (`purpose`, `to`, `subject`, `body`; token nằm
  trong `body`); `PUT /__ach/storage?url=<presigned url>` thay cho PUT của trình duyệt lên URL presigned.
- Không có quyền đọc DB: kiểm "dữ liệu không đổi" bằng cách đọc lại qua API.

### Test e2e (`kind: e2e`): kịch bản nghiệm thu có video

Môi trường (do harness dựng):
- Frontend: `http://127.0.0.1:3000` (base URL của Playwright: `page.goto("/login")`), bản `next build` của
  candidate. Trình duyệt gọi API qua `/api/v1/...` cùng origin (Next chuyển tiếp tới backend). Backend như test
  black-box (DB tạm dùng chung cho cả lần chạy, mailer giả); **model chat giả** tất định:
  - mặc định trả lời đúng chuỗi `Trợ lý ACH (giả lập) trả lời: <tin nhắn cuối của người dùng>`, stream từng từ;
    tên chat là vài từ đầu tin nhắn;
  - tin nhắn chứa `[chậm]`: cùng câu trả lời nhưng lượt kéo dài khoảng 30 giây (dựng "đang có lượt chạy", dừng
    lượt, người thứ hai gửi khi đang chạy);
  - tin nhắn chứa `[hỏi]`: agent gọi `ask_user` một câu `Bạn chọn phương án nào?` với hai lựa chọn `Phương án A`,
    `Phương án B`; sau khi được trả lời, agent viết `Trợ lý ACH (giả lập) đã nhận lựa chọn: <nhãn đã chọn>`.
  Hai lệnh này cũng có trong test black-box `kind: api` (cùng launcher).
- Runner: Playwright (bản `@playwright/test` của `frontend/pnpm-lock.yaml`), Chromium 1280×720, một worker, mỗi
  test tối đa 180 giây, `expect` chờ tối đa 15 giây. cwd là `~/hidden/frontend`: chỉ có file hidden.
- Chỉ import `@playwright/test`, helper `ach-e2e`, `node:*` và file helper của bạn dưới `frontend/e2e/hidden/`
  (host từ chối import khác: không import code app, không `@/…`).

Helper `ach-e2e` (dùng thay `@playwright/test`):

```ts
import { test, expect } from "ach-e2e";

test("thành viên thấy và trò chuyện tiếp trong cuộc trò chuyện được chia sẻ", async ({ actor, ach }) => {
  const owner = await actor("Chủ sở hữu");        // mỗi actor: context (cookie) riêng, video riêng, nhãn tên trên trang
  const member = await actor("Thành viên");
  await owner.goto("/register");
  // … đăng ký qua UI; thư xác thực: (await ach.mailbox()).filter(l => l.to === email) → token trong body
  await test.step("Chủ sở hữu chia sẻ trong tổ chức", async () => { /* … */ });
  await expect(member.getByText("Trợ lý ACH (giả lập) trả lời: Câu hỏi tiếp")).toBeVisible();
});
```

`ach.api` là request context tới backend (`http://127.0.0.1:8765`) cho dữ liệu phụ; `page.request` của một actor
dùng chung cookie với trang đó (gọi `/api/v1/...` qua frontend, POST kèm header `Origin: http://127.0.0.1:3000`).

Viết kịch bản như một **buổi demo cho người nghiệm thu**: video là thứ người duyệt xem.
- Đi qua UI những bước AC nói tới (đăng nhập, bấm, gõ, thấy kết quả); dựng dữ liệu phụ (tài khoản, tổ chức) bằng
  API nếu UI đó không phải điều đang nghiệm thu. Mỗi bước chính là một `test.step("…")` đặt tên tiếng Việt.
- Selector theo vai trò và nhãn nhìn thấy (`getByRole('button', { name: … })`, `getByLabel`, `getByText`). Nhãn của
  UI **mới** lấy từ contract (AC `Kiểm: e2e` phải nêu nhãn hay vai trò của phần tử); contract không chốt nhãn thì
  dùng regex rộng theo nghĩa và ghi vào `out/contract-gaps.md`. Nhãn UI có sẵn đọc ở `/ach/repo/frontend/src`.
- Assert điều người dùng thấy (văn bản, phần tử hiện/ẩn, URL), không assert chi tiết cài đặt (class CSS, test id
  không có trong contract). Chờ bằng `expect(...)`, không `waitForTimeout` để đồng bộ; được thêm `waitForTimeout`
  ngắn (≤ 1 giây) sau bước quan trọng chỉ để video dễ xem.
- Cập nhật giữa hai người (một bên gửi, bên kia thấy): assert bên kia thấy trong giới hạn contract nêu (vd. "trong
  5 giây" thì `toBeVisible({ timeout: 5_000 })`), không reload trang trừ khi contract cho phép.
- Mỗi file một mục trong MANIFEST (không `::`); mọi test trong file tính chung. Chữ ký lỗi trên base thường là
  `expect\(locator\)\.toBeVisible\(\) failed|waiting for getByRole\(.button., \{ name: .Chia sẻ` (khớp đúng phần
  tử mới chưa có), không khớp lỗi đăng nhập hay trang không mở được.

### Test in-process (`kind: unit`)

- Chỉ import thứ đã có trong `/ach/repo`: `pytest`, `httpx`, `tests.fixtures.*`, `tests.support.*`, module đã tồn
  tại. Import symbol mà executor sẽ tạo thì cả file lỗi lúc thu thập, không phải fail vì hành vi.
- Đọc test có sẵn để học fixture (`backend/tests/fixtures/auth.py`: `make_user`, `make_organization`, `add_member`,
  `assign_role`, `login`; `database.py`: `db`). "Không chép" nghĩa là không nhân bản test đã có.
- Test cần giá trị setting khác thì `monkeypatch.setenv` rồi `get_settings.cache_clear()`.

## Đặt file

Backend: `/ach/hidden/files/backend/tests/hidden/__init__.py` (rỗng),
`/ach/hidden/files/backend/tests/hidden/<wid_slug>/__init__.py` (rỗng) và
`/ach/hidden/files/backend/tests/hidden/<wid_slug>/test_*.py`. `wid_slug` khớp `[a-z0-9_]+`. Test black-box và
unit nên ở hai thư mục con khác nhau (`<wid_slug>/api/`, `<wid_slug>/unit/`) vì `conftest.py` của black-box không
được import code app. Test unit không viết `conftest.py`: fixture riêng đặt ngay trong file test.
Frontend (hiếm): `/ach/hidden/files/frontend/src/__hidden__/<wid_slug>/<tên>.test.ts`.
E2E: `/ach/hidden/files/frontend/e2e/hidden/<wid_slug>/<tên>.spec.ts` (helper chung cùng thư mục, vd. `support.ts`).
Mọi file phải nằm dưới `backend/tests/hidden/`, `frontend/src/__hidden__/` hoặc `frontend/e2e/hidden/`; file ở chỗ
khác làm host từ chối.

Verifier đọc junit: test có ID trong MANIFEST mà không có trong junit là `not_collected` (fail), test bị skip là
fail. Hidden test áp cho node và node cha cũng chạy ở node con. Sau merge, `ach promote-hidden` chuyển test của node
đã merge sang `vault/regression/` (đúng bản đã khóa lúc node bắt đầu); chúng chạy ở work item sau khi commit đang
xét đã chứa thay đổi đó (kỳ vọng pass).

## MANIFEST.yaml

```yaml
schema_version: 1
work_item: <WID>
tests:
  - id: HT-1
    covers: [AC-1]
    node: T1                  # AC: bắt buộc, là node có AC đó trong acceptance
    kind: api
    check: harness:be-blackbox-hidden
    path: backend/tests/hidden/<wid_slug>/api/test_rename.py::test_rename_folder_success
    expect_on_base: fail      # fail: hành vi mới; pass: hành vi phải giữ
    failure_signature: 'assert 40[45] == 200'   # nháy đơn; regex Python trên output khi fail trên base
    oracle: "AC-1: PATCH trả 200; GET /folders/{id} đọc lại tên mới"
  - id: HT-2
    covers: [INV-1]           # INV do nhiều node mang: bỏ `node` (chạy ở mọi node) hoặc ghi node: [T1, T2]
    kind: api
    check: harness:be-blackbox-hidden
    path: backend/tests/hidden/<wid_slug>/api/test_tenant.py::test_other_org_cannot_read
    expect_on_base: pass
    oracle: "INV-1: organization khác nhận 404"
  - id: HT-3
    covers: [AC-2]
    node: T1
    kind: unit
    check: harness:be-pytest-hidden
    path: backend/tests/hidden/<wid_slug>/unit/test_name_rules.py::test_trims_whitespace
    expect_on_base: pass
    why_pass_on_base: "hàm normalize đã có, AC-2 chỉ đổi chỗ gọi"
    oracle: "AC-2: tên được trim trước khi lưu"
  - id: HT-4
    covers: [AC-3]
    node: T2                  # node làm UI
    kind: e2e
    check: harness:fe-e2e-hidden
    path: frontend/e2e/hidden/<wid_slug>/share_live.spec.ts
    expect_on_base: fail
    failure_signature: 'waiting for getByRole\(.button., \{ name: .Chia sẻ trong tổ chức'
    oracle: "AC-3: thành viên mở được cuộc trò chuyện được chia sẻ và thấy tin nhắn mới của chủ sở hữu"
gaps:
  - {id: AC-5, reason: "migration dữ liệu cũ: không có runner"}
```

Quy tắc host kiểm (`ach hidden-baseline`):
- `kind: api` bắt buộc `check: harness:be-blackbox-hidden`; `be-blackbox-hidden` chỉ cho `kind: api`. `kind: e2e`
  bắt buộc `check: harness:fe-e2e-hidden` (file `*.spec.ts`, chỉ import được liệt kê ở trên) và ngược lại.
  `kind: unit` dùng `harness:be-pytest-hidden` hoặc `harness:fe-vitest-hidden`.
- File của test black-box và mọi `.py` trong thư mục của nó không được import `app`/`tests.fixtures`/`tests.support`/
  `tests.conftest`; file trong `path` phải tồn tại trong `files/`.
- `path` tính từ gốc repo (`backend/…`), khác `targets` trong plan (tính từ `backend/`). Backend: mỗi mục một hàm
  `file.py::test_x`. Frontend: không dùng `::`, mỗi file một mục.
- Mọi ID trong `covers` thuộc `acceptance`/`invariants` của `node`.
- Test phủ một **AC** mà `expect_on_base: pass` phải có `why_pass_on_base: "…"`. INV thường là `pass` trên base,
  không cần trường này.
- `expect_on_base: fail` cần `failure_signature`. Chữ ký khớp dòng assert khi hành vi chưa có (route chưa có: 404;
  path có mà thiếu method: 405). Không khớp `ImportError`, `AttributeError`, `ModuleNotFoundError`, tên test hay
  đường dẫn. Test frontend luôn cần chữ ký (vitest trả exit 1 cả khi không thấy file test).
- `gaps` chỉ chứa ID có trong contract. Ở risk ≥ R1, mỗi AC trong gaps cần người vận hành ghi
  `ach event <WID> WAIVER ac=<AC> reason=…` (theo plan version hiện tại) thì mới qua `ach review`.
- MANIFEST **chỉ có gaps** (mọi AC là `migration`, `command`…): `ach hidden-baseline` đạt khi mọi gap đã có WAIVER đó;
  không có sandbox nào chạy.

## Sau `ach hidden-baseline`

Executor chỉ được bắt đầu khi baseline pass cho plan hiện tại và đúng nội dung vault hiện tại (risk ≥ R1, hoặc khi
có MANIFEST). Khi node bắt đầu, phần hidden áp cho node đó bị khóa: sửa test của node đã bắt đầu thì verify của node
bị từ chối (người vận hành khôi phục vault hoặc `ach sandbox exec … --restart`). Thêm test cho node khác khi replan
không ảnh hưởng node đã khóa. Sửa test bất kỳ: chạy lại `ach hidden-baseline`.

Có `/ach/baseline/`: đọc kết quả từng test.
- `fail_wrong_reason`, `could_not_run`, `not_collected`: test hỏng (import, fixture, chữ ký, tên test, app không
  lên). Sửa test hoặc chữ ký, không sửa kỳ vọng.
- `expect_on_base: fail` mà pass trên base: test không phân biệt được trước và sau. Thêm đối chứng hoặc bỏ.

## Tự kiểm trước khi kết thúc

- Mỗi test qua phép thử hai chỉnh sửa trong `references/test-quality.md`.
- Mọi AC có test hoặc nằm trong `gaps` kèm lý do; AC `Kiểm: api` có test black-box.
- Test black-box không phụ thuộc thứ tự chạy hay dữ liệu của test khác.

Báo: số test (black-box / unit), bảng AC → test, các gap. Người vận hành chạy `ach hidden-baseline <WID>` trước
khi executor bắt đầu.
