"""ACH black-box launcher (do harness sở hữu, không phải code của candidate).

Chạy app của candidate thành HTTP server thật để hidden test API gọi từ BÊN NGOÀI tiến trình:
- chạy dưới user `achapp` (không sudo), cwd = <cây candidate>/backend:
    uv run --frozen --no-sync python /opt/ach/blackbox_app.py --port 8765
- runner hidden test là user `achrunner` khác, chỉ gọi HTTP; app không đọc được test và không ghi được kết quả.

Môi trường giống tests/fixtures (database, client, storage, mail) để app không cần dịch vụ ngoài: PostgreSQL tạm,
Redis giả trong tiến trình, storage và mailer giả. Model chat là model giả của harness (không gọi provider nào):
câu trả lời là "Trợ lý ACH (giả lập) trả lời: <tin nhắn cuối của người dùng>", stream từng từ; tên chat là vài từ
đầu của tin nhắn. Hai route phụ cho test black-box:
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
    "ALLOWED_ORIGINS": '["http://localhost:3000","http://127.0.0.1:3000"]',
    "AGENT_FAKE_MODEL": "true",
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


REPLY_PREFIX = "Trợ lý ACH (giả lập) trả lời: "


def install_echo_model() -> None:
    """Thay model giả tải (AGENT_FAKE_MODEL) bằng model lặp lại tin nhắn: tất định, đọc được trong video nghiệm thu."""
    import asyncio
    import re

    from langchain_core.messages import AIMessage, AIMessageChunk
    from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

    from app.modules.ai.models import fake

    base = fake.LoadTestModel

    def last_human(messages) -> str:
        for m in reversed(messages):
            if getattr(m, "type", "") == "human":
                c = m.content
                if isinstance(c, list):
                    c = " ".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in c)
                return " ".join(str(c).split())
        return ""

    class EchoModel(base):
        word_delay: float = 0.04

        @property
        def _llm_type(self) -> str:
            return "ach-echo"

        def _reply(self, messages) -> str:
            text = last_human(messages)
            if self.words and self.words < 10:          # build_title_model(): LoadTestModel(words=4)
                quoted = re.search(r"<<<\s*(.*?)\s*>>>", text, re.S)     # prompt đặt tên bọc câu hỏi trong <<< >>>
                return " ".join((quoted.group(1) if quoted else text).split()[:6]) or "Cuộc trò chuyện"
            return REPLY_PREFIX + (text[:400] or "(trống)")

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self._reply(messages)))])

        def _stream(self, messages, stop=None, run_manager=None, **kwargs):
            for w in re.split(r"(\s+)", self._reply(messages)):
                if w:
                    yield ChatGenerationChunk(message=AIMessageChunk(content=w))

        async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
            for w in re.split(r"(\s+)", self._reply(messages)):
                if not w:
                    continue
                await asyncio.sleep(self.word_delay)
                chunk = ChatGenerationChunk(message=AIMessageChunk(content=w))
                if run_manager:
                    await run_manager.on_llm_new_token(w, chunk=chunk)
                yield chunk

    fake.LoadTestModel = EchoModel


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()

    from tests.support.postgres import apply_schema, setup_checkpoints, temporary_postgres

    with temporary_postgres(prefix="ach-blackbox-") as (url, connection):
        os.environ.update(ENV, DATABASE_URL=url.replace("postgresql://", "postgresql+psycopg://", 1))
        from app.config.settings import get_settings

        get_settings.cache_clear()
        install_echo_model()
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
