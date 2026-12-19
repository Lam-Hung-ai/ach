# ACH workspace

Autonomous Coding Agent Harness, bản MVP (P0) chạy trên Docker Sandboxes, người vận hành điều từng bước.

| Thư mục | Vùng | Ai sở hữu |
| --- | --- | --- |
| `full_stack_ai_agent/` | Repo dự án | Team |
| `ach-policy/` | Policy: risk, vùng cấm, network, ngưỡng | Policy owner |
| `ach-harness/` | CLI `ach`, skill, lệnh verifier, template sandbox | Harness owner |
| `vault/` | Hidden test, regression, eval | Policy owner |
| `runtime/` | Event, evidence, snapshot, state, staging clone | `ach` |
| `org-knowledge/` | Tri thức dùng chung (P1) | Domain owner |

Bắt đầu: `ach-harness/README.md`.
