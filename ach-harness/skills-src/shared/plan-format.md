# Định dạng work/<WID>/plan.yaml

`ach plan-check` và `ach freeze` validate file này trên host. Lỗi là chặn freeze.

```yaml
schema_version: 1
work_item: <WID>
task_type: feature            # phải trùng $ACH_TASK_TYPE (host đặt lúc ach new)
risk_class_proposed: R1       # phải bằng dòng "## Đề xuất risk class: Rn" của impact.md (host so)
plan_version: 1               # replan: tăng lên, không bao giờ giảm
assumptions: []               # thứ không ai yêu cầu (phần tử dữ liệu, lựa chọn), người quyết lúc freeze
nodes:
  - id: T1                    # [A-Za-z0-9_]+
    kind: backend_logic       # backend_logic | api_contract | migration | frontend_ui | generated_client | test_only | prefactor
    goal: "Thêm endpoint đổi tên folder"
    depends_on: []            # tối đa một cha; host bắt đầu node từ candidate commit của cha (cha phải evidence_ready)
    allowed_paths:            # glob tính từ gốc repo; hẹp nhất có thể
      - "backend/src/app/modules/folders/**"
      - "backend/tests/api/folders/**"
    acceptance: [AC-1, AC-2]  # mỗi AC thuộc đúng một node
    invariants: [INV-1]
    schema_changes: []        # vd ["folders.name_normalized (AC-3)"]: mọi bảng/cột/field/enum mới
    checks: [CHECK-BE-RUFF, CHECK-BE-PYREFLY, CHECK-BE-PYTEST]
    targets:                  # tính từ cwd của check (backend/ hoặc frontend/); chỉ path: không '-', không '..';
      CHECK-BE-PYTEST: ["tests/api/folders"]   # nằm trong allowed_paths hoặc có ở plan commit; không ghi đè targets cố định của registry
    change_kinds: []          # [dependency] và/hoặc [verifier_config] nếu node sửa lockfile, pyproject, package.json,
                              # tsconfig, cấu hình eslint/vitest/playwright/next, conftest.py, pytest.ini, .python-version.
                              # Không khai mà sửa: guard CHẶN. Khai: sàn risk R2, cần dòng justifications.
                              # pyproject.toml và package.json thuộc CẢ HAI nhóm: nâng gói cần [dependency, verifier_config].
    forbidden_deps: []        # module hay import prefix node không được phụ thuộc; critic kiểm
    observable_via: "API PATCH /folders/{id}"   # seam nơi AC của node được quan sát; hidden-writer và executor test ở đây
    definition_of_done: "AC-1, AC-2 Met qua CHECK-BE-PYTEST và hidden test; GET đọc lại tên mới"
    notes: "Dùng lại FolderRepository.get_for_update"
justifications: []            # mỗi khi nới allowed_paths, thêm dependency, chạm cấu hình verifier:
                              # - {node: T1, what: "…", why_needed: "…", simpler_alternative_rejected_because: "…"}
```

## Ai đọc trường nào

| Trường | Người đọc |
| --- | --- |
| `allowed_paths` | guard trên host (chặn mọi file ngoài phạm vi, kể cả file mới) |
| `acceptance`, `invariants` | host (ma trận AC trong verify), hidden-writer, critic |
| `checks`, `targets` | verifier trên host; plan-check in `targets` để người freeze thấy |
| `change_kinds` | guard (không khai mà chạm file dependency/cấu hình verifier là chặn), hard rule (sàn R2) |
| `forbidden_deps` | critic |
| `depends_on` | host (`ach sandbox exec` chỉ chạy khi cha đã `evidence_ready`, dựng từ candidate của cha; review đòi candidate con chứa candidate cha; deliver con đòi cha đã MERGED; thu hồi cha thì thu hồi cả con) |
| cả node (khi đã `delivered`/`merged`) | freeze khi replan: không được bỏ node hay đổi `allowed_paths`, `acceptance`, `invariants`, `checks`, `targets`, `change_kinds`, `depends_on` |
| `observable_via` | hidden-writer, executor (seam để test) |
| `schema_changes`, `assumptions` | người vận hành lúc freeze, executor (không thêm ngoài danh sách), critic |
| `justifications` | critic (xét cờ guard có justification hay không) |
| `definition_of_done` | executor, critic |

## Bẫy đường dẫn

- `backend/tests/**` chồng vùng được bảo vệ (`conftest.py`, `fixtures/`, `support/`, `security/`, `hidden/`): host từ chối. Dùng `backend/tests/api/<module>/**`, `backend/tests/unit/**`.
- Glob rộng dễ chạm hard rule: `backend/src/app/**` chồng `database/**` (R3); `frontend/src/generated/**` tối thiểu R2.
- Không bao giờ gồm `.claude/`, `.agents/`, `.agent/`, `work/`, `AGENTS.md`, `CLAUDE.md`, CI, `frontend/e2e/`, `.gitattributes`.
- Chạm `backend/src/app/modules/*/router.py`, `*/schemas.py` hay `frontend/src/generated/**` là đổi API: contract cần
  `## Interface delta`, một node cần `CHECK-CONTRACT-OPENAPI`.
