# ach-policy

Policy của ACH cho repo `full_stack_ai_agent`. Chủ sở hữu: Policy owner.
Agent không ghi vùng này. Sandbox của planner và plan-reviewer được mount read-only tại `/ach/policy`
(impact chấm điểm theo `score_to_class`, plan-review kiểm lại).

| File | Nội dung |
| --- | --- |
| `hard-rules.yaml` | Glob path → risk class tối thiểu (`rules`), sàn theo loại việc (`task_type_floor`: bug-fix R1, security-patch R2, migration R3), path tính là đổi API (`interface_paths`: cần `## Interface delta` và `CHECK-CONTRACT-OPENAPI`), loại thay đổi tự nâng risk (`change_kinds`) |
| `obligations.yaml` | Obligation nào được waive (`REPRODUCTION`, `DEPENDENCY_RESCAN`, `CRITIC_INDEPENDENCE`, `PLAN_REVIEW`) và ai waive; mọi obligation khác không waive được. `task-types.yaml` trong repo dự án chỉ mô tả, quyền waive nằm ở đây |
| `modules.yaml` | Risk tag, class tối thiểu theo module; cũng là bảng path → module cho scope `module:<m>` |
| `protected-paths.yaml` | Vùng Executor không được ghi (kể cả `.gitattributes` và chính thư mục hidden), test được bảo vệ, cấu hình verifier, dependency (pyproject/package.json thuộc cả hai nhóm) |
| `thresholds.yaml` | Tầng kiểm chứng theo class, critic, người duyệt (R3 một người, R4 hai người), ngân sách sandbox |
| `network.yaml` | Allowlist mạng theo vai và theo agent, sbx settings bắt buộc |
| `read-policy.yaml` | Phạm vi đọc |

## Ma trận quyền ở MVP (do `ach` thực thi bằng mount của sbx)

| Vai | Sandbox | Repo | ach-policy | vault | runtime |
| --- | --- | --- | --- | --- | --- |
| Planner (diagnose, clarify, impact, plan-dag) | `--clone` của staging | Ghi trên clone; host chỉ nhận các file hồ sơ trong `work/<WID>/` và so `request.md` với sha host ghi | `/ach/policy` ro | ✗ | `/ach/decisions` ro: mọi quyết định của chính work item; của item khác chỉ phạm vi `project`/`module:<m>`, không nới kiểm chứng |
| Plan-reviewer (plan-review) | session dir | `/ach/plan` ro (commit planner nộp) | `/ach/policy` ro | ✗ | `/ach/prior` ro; `brief.yaml` có danh sách WAIVER |
| Hidden-writer (hidden-tests) | session dir | `/ach/repo` ro (cây plan) | ✗ | `/ach/hidden` rw (chỉ work item này) | `/ach/baseline` ro (sau `hidden-baseline`) |
| Executor (execute-node) | `--clone` của staging | Ghi trên clone, kiểm bằng guard | ✗ | ✗ | `/ach/handoff` rw, `/ach/feedback` ro (có `context.md`) |
| Critic (critic) | session dir | `/ach/plan`, `/ach/base`, `/ach/candidate` ro | ✗ | ✗ | `/ach/evidence` (đã lọc hidden), `/ach/prior` ro; `attestations.yaml` chép vào session |
| Summary (evidence-summary) | session dir | `/ach/plan` ro | ✗ | ✗ | `/ach/evidence` (đã lọc), `/ach/critic`, `/ach/handoff` ro (bản chụp do host chép, không mount thẳng chỗ agent ghi); `gate.yaml` chép vào session |
| Retro (retro) | session dir | `/ach/repo` ro | ✗ | ✗ | retro bundle ro (do `ach mine` trích, đã lọc hidden) |
| Exception card | session dir | `/ach/plan` ro | ✗ | ✗ | `facts.yaml` do host sinh; evidence (đã lọc), handoff, critic ro (bản chụp) khi có `--node` |
| Knowledge bootstrap | session dir | `/ach/repo` ro (clone có lịch sử) | ✗ | ✗ | ✗ |
| Verifier, probe, curate, merge-check (không phải agent) | sandbox mới mỗi lần, chặn host model API; hidden API black-box ở sandbox riêng (app dưới `achapp`, test dưới `achrunner`), hidden in-process ở sandbox khác | cây xuất đúng blob của git tree (không qua `git archive`) | ✗ | bản chụp hidden và regression đã khóa | host ghi evidence; log của probe/curate ngoài mount |

Mọi sandbox đi từ **staging clone** (`runtime/staging/<project>`), không đi từ repo
làm việc của người. Staging chỉ chứa file đã commit, nên `backend/.env` và các
file bị ignore không bao giờ vào sandbox.

Host chép output của agent (handoff, `out/`, hidden test) chỉ khi là file thường nằm trong thư mục được cấp;
symlink bị bỏ qua.

Đổi bất kỳ file nào ở đây cần PR do Policy owner duyệt.
