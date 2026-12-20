"""ACH black-box launcher (do harness sở hữu, không phải code của candidate).

Chạy app của candidate thành HTTP server thật để hidden test API gọi từ BÊN NGOÀI tiến trình:
- chạy dưới user `achapp` (không sudo), cwd = <cây candidate>/backend:
    uv run --frozen --no-sync python /opt/ach/blackbox_app.py --port 8765
- runner hidden test là user `achrunner` khác, chỉ gọi HTTP; app không đọc được test và không ghi được kết quả.

Môi trường giống tests/fixtures (database, client, storage, mail) để app không cần dịch vụ ngoài: PostgreSQL tạm,
Redis giả trong tiến trình, storage và mailer giả. Hai route phụ cho test black-box:
- GET  /__ach/mailbox            thư app đã "gửi" (purpose, to, subject, body)
- PUT  /__ach/storage?url=<url>  thay cho PUT của trình duyệt lên presigned URL
`tests/support` và `tests/fixtures` là đường dẫn được bảo vệ (executor không sửa được), nên lấy từ cây candidate vẫn
bằng bản ở plan commit.
"""

import argparse
import os
import sys

sys.path.insert(0, os.getcwd())

ENV = {
    "ALLOWED_ORIGINS": '["http://localhost:3000"]',
    "LOG_FORMAT": "text",
    "JWT_SECRET": "ach-blackbox-only-signing-key-at-least-32-bytes",
    "COOKIE_SECURE": "false",
    "REGISTRATION_ENABLED": "true",
    "AUTH_RATE_LIMIT": "10000",
    "SMTP_HOST": "",
    "SEARXNG_URL": "",
    "CRAWL4AI_URL": "",
    "CRAWL4AI_API_TOKEN": "",
    "TAVILY_API_KEY": "",
    "EXA_API_KEY": "",
    "GOTENBERG_URL": "",
    "LANGFUSE_PUBLIC_KEY": "",
    "LANGFUSE_SECRET_KEY": "",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()

    from tests.support.postgres import apply_schema, setup_checkpoints, temporary_postgres

    with temporary_postgres(prefix="ach-blackbox-") as (url, connection):
        os.environ.update(ENV, DATABASE_URL=url.replace("postgresql://", "postgresql+psycopg://", 1))
        from app.config.settings import get_settings

        get_settings.cache_clear()
        apply_schema(connection)
        setup_checkpoints(url)

        import fakeredis
        import uvicorn
        from fastapi import Request, Response

        from app.common import redis
        from app.common.dependencies.storage import optional_storage, required_storage
        from app.common.email import get_mailer
        from app.main import app
        from tests.fixtures.storage import FakeStorage

        server = fakeredis.FakeServer()
        redis.create_redis = lambda: fakeredis.FakeAsyncRedis(server=server)
        storage = FakeStorage()
        app.dependency_overrides[required_storage] = lambda: storage
        app.dependency_overrides[optional_storage] = lambda: storage
        letters: list = []

        class CaughtMailer:
            async def send(self, letter):
                letters.append(letter)

        app.dependency_overrides[get_mailer] = CaughtMailer

        @app.get("/__ach/mailbox", include_in_schema=False)
        async def ach_mailbox() -> list[dict]:
            return [{k: str(getattr(x, k, "")) for k in ("purpose", "to", "subject", "body")} for x in letters]

        @app.put("/__ach/storage", include_in_schema=False)
        async def ach_storage(url: str, request: Request) -> Response:
            storage.put(url, await request.body(), request.headers.get("content-type", "application/octet-stream"))
            return Response(status_code=200)

        uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port, lifespan="on",
                                      log_level="warning")).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
