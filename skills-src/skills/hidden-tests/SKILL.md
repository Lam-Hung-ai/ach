---
name: hidden-tests
description: ACH hidden-writer. Viết hidden test hành vi từ contract (trước khi executor bắt đầu) vào /ach/hidden kèm MANIFEST.yaml có covers, seam, kỳ vọng trên base và chữ ký lỗi; test API là black-box gọi HTTP; sửa theo kết quả ach hidden-baseline. Executor không bao giờ thấy các test này. Gọi với <WID>.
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
| `e2e`, `command`, `migration`, `manual` | | | `gaps` (không có runner) |

Ở risk ≥ R1, AC `Kiểm: api` chỉ được tính Met khi có test **black-box** pass (hoặc người vận hành `WAIVER ac=`).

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
Mọi file phải nằm dưới `backend/tests/hidden/` hoặc `frontend/src/__hidden__/`; file ở chỗ khác làm host từ chối.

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
gaps:
  - {id: AC-3, reason: "chỉ quan sát được trên trình duyệt thật"}
```

Quy tắc host kiểm (`ach hidden-baseline`):
- `kind: api` bắt buộc `check: harness:be-blackbox-hidden`; `be-blackbox-hidden` chỉ cho `kind: api`. `kind: unit`
  dùng `harness:be-pytest-hidden` hoặc `harness:fe-vitest-hidden`.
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
- MANIFEST **chỉ có gaps** (mọi AC là `migration`, `e2e`…): `ach hidden-baseline` đạt khi mọi gap đã có WAIVER đó;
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
