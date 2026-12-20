# Diễn tập migration trong sandbox (thay cho docker ở backend/AGENTS.md §32)

Sandbox không có Docker. Dùng PostgreSQL 18 có sẵn trong template (`/usr/lib/postgresql/18/bin`).

1. `allowed_paths` phải gồm `db/migrations/**`, `db/schema/schema.sql`,
   `backend/src/app/database/generated_tables.py`; thiếu thì `replan_needed`.
2. `dbmate new <tên>` (chạy từ gốc repo). File có `-- migrate:up` và `-- migrate:down`; không `BEGIN;`/`COMMIT;`.
   Luôn dùng `--no-dump-schema`.
3. Mỗi lần diễn tập dùng một cluster tạm **mới** và giữ nó chạy cho tới hết bước 4:
   ```bash
   D=$(mktemp -d); P=55433; U="postgresql://tester@127.0.0.1:$P/probe"
   initdb -D $D/data -A trust -U tester --no-locale -E UTF8 >/dev/null
   pg_ctl -D $D/data -l $D/pg.log -o "-p $P -h 127.0.0.1 -k $D" -w start
   createdb -h 127.0.0.1 -p $P -U tester probe
   # Schema TRƯỚC migration lấy từ commit bắt đầu của node, không từ worktree (worktree có thể đã là schema đích).
   git show "$ACH_START_COMMIT:db/schema/schema.sql" > /tmp/schema-before.sql
   psql "$U" -q -v ON_ERROR_STOP=1 -f /tmp/schema-before.sql
   psql "$U" -q -v ON_ERROR_STOP=1 -f /tmp/seed.sql                # dữ liệu biên mà migration phải xử lý
   awk '/^-- migrate:up/{f=1;next} /^-- migrate:down/{f=0} f' db/migrations/<file>.sql > /tmp/up.sql
   psql "$U" -q -v ON_ERROR_STOP=1 --single-transaction -f /tmp/up.sql
   ```
   Soi bằng SQL rằng dữ liệu đã chuyển đúng, và thử ghi vào đường mà constraint hay trigger mới phải chặn: chặn
   được mới coi là xong. Thử cả phần down rồi up lại. **Chưa dừng cluster.**
4. Sinh lại file generated từ một DB sạch trên cùng cluster đang chạy, đã apply đủ migration:
   ```bash
   createdb -h 127.0.0.1 -p $P -U tester fresh
   dbmate --url "postgres://tester@127.0.0.1:$P/fresh?sslmode=disable" --migrations-dir db/migrations --no-dump-schema up
   export DATABASE_URL="postgresql+psycopg://tester@127.0.0.1:$P/fresh" JWT_SECRET=ci-only-placeholder-secret-not-used-0123456789
   (cd backend && uv run --frozen db export --clean && uv run --frozen db generate)
   pg_ctl -D $D/data stop && rm -rf "$D"
   ```
   Hai lệnh chỉ đọc DB và ghi file; chạy trên DB chưa apply đủ migration sẽ tạo file lệch. Chạy lại diễn tập thì
   bắt đầu lại từ bước 3 với cluster mới.
5. `uv run --frozen pytest -q tests/integration/test_migrations.py` phải pass (test được bảo vệ: chạy, không sửa).
   Ghi lệnh rollback đã diễn tập (phần down) và kết quả vào `ROLLBACK_STRATEGY` trong `/ach/handoff/attestations.yaml`.

File tạm (`schema-before.sql`, `seed.sql`, `up.sql`) để ở `/tmp`, không để trong repo.
