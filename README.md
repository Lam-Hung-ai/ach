# ACH: Autonomous Coding Agent Harness

Bản MVP chạy trên Docker Sandboxes (`sbx`): người vận hành điều từng bước, agent (Claude Code, Codex) làm từng vai
trong sandbox riêng, host là cổng duy nhất quyết định (guard, verifier, gate, deliver).

| Thư mục | Vùng | Ai sở hữu |
| --- | --- | --- |
| `ach-harness/` | CLI `ach`, skill (rulesync), lệnh verifier, launcher black-box, runner e2e, template sandbox | Harness owner |
| `ach-policy/` | Policy: risk class, hard rule, vùng cấm, network, obligation, nghiệm thu video | Policy owner |
| `vault/` | Hidden test, regression, eval (chỉ README vào git) | Policy owner |
| `runtime/` | Event, evidence, video, snapshot, state, staging clone (không vào git) | `ach` |
| `org-knowledge/` | Tri thức dùng chung (P1) | Domain owner |
| `ach.yaml` | Cấu hình máy chạy: repo dự án, template, xác thực agent | Người vận hành |
| `full_stack_ai_agent/` | Repo dự án, git riêng: clone vào đây (không nằm trong repo này) | Team |

Bắt đầu: [`ach-harness/README.md`](ach-harness/README.md) (thiết lập một lần, từng bước một work item, mục "Chạy
nhanh"). Trước việc lớn: `ach-harness/bin/ach doctor` rồi `ach-harness/bin/ach smoke`.

Thiết lập trên máy mới:

```bash
git clone git@github.com:Lam-Hung-ai/ach.git && cd ach
git clone git@github.com:Lam-Hung-ai/full_stack_ai_agent.git
ach-harness/bin/ach policy-sync --apply && sbx daemon restart
ach-harness/bin/ach template-build --tag ach-dev:v2
ach-harness/bin/ach doctor && ach-harness/bin/ach smoke
```

Lịch sử của `ach-harness/` và `ach-policy/` (trước đây là hai repo riêng) được giữ nguyên khi gộp vào repo này.
