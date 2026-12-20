"""ACH black-box launcher (do harness sở hữu, không phải code của candidate).

Chạy app của candidate thành HTTP server thật để hidden test API gọi từ BÊN NGOÀI tiến trình:
- chạy dưới user `achapp` (không sudo), cwd = <cây candidate>/backend:
    uv run --frozen --no-sync python /opt/ach/blackbox_app.py --port 8765
- runner hidden test là user `achrunner` khác, chỉ gọi HTTP; app không đọc được test và không ghi được kết quả.

Môi trường giống tests/fixtures (database, client, storage, mail) để app không cần dịch vụ ngoài: PostgreSQL tạm,
Redis giả trong tiến trình, storage và mailer giả. Model chat là model giả tất định của harness (không gọi provider
nào; xem install_echo_model: trả lời lặp tin nhắn, "[chậm]" kéo dài lượt ~30 giây, "[hỏi]" gọi ask_user). Hai route
phụ cho test black-box:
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


SLOW_TAG = "[chậm]"
ASK_TAG = "[hỏi]"
ASK_QUESTION = "Bạn chọn phương án nào?"


def install_echo_model() -> None:
    """Thay model giả tải (AGENT_FAKE_MODEL) bằng model tất định, đọc được trong video nghiệm thu:
    - mặc định: "Trợ lý ACH (giả lập) trả lời: <tin nhắn>", stream từng từ (~0,04 giây/từ);
    - tin nhắn có "[chậm]": cùng câu trả lời nhưng kéo dài ~30 giây (dựng "đang có lượt chạy");
    - tin nhắn có "[hỏi]": gọi tool ask_user một câu "Bạn chọn phương án nào?" với "Phương án A"/"Phương án B";
      sau khi người dùng trả lời: "Trợ lý ACH (giả lập) đã nhận lựa chọn: <nhãn đã chọn hoặc chữ đã gõ>".
    Tên chat (build_title_model) là vài từ đầu của câu hỏi."""
    import asyncio
    import json
    import re
    from uuid import uuid4

    from langchain_core.messages import AIMessage, AIMessageChunk
    from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

    from app.modules.ai.models import fake

    base = fake.LoadTestModel

    def text_of(m) -> str:
        c = m.content
        if isinstance(c, list):
            c = " ".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in c)
        return " ".join(str(c).split())

    def last_human(messages) -> str:
        for m in reversed(messages):
            if getattr(m, "type", "") == "human":
                return text_of(m)
        return ""

    def answer_of(tool_message) -> str:
        try:
            data = json.loads(tool_message.content)
            got = []
            for a in data.get("answers") or []:
                got += list(a.get("selected") or []) + ([a["typed"]] if a.get("typed") else [])
            return ", ".join(got) or "(trống)"
        except (TypeError, ValueError, AttributeError):
            return text_of(tool_message)[:200]

    class EchoModel(base):
        word_delay: float = 0.04

        @property
        def _llm_type(self) -> str:
            return "ach-echo"

        def _plan(self, messages):
            """(văn bản, tool_calls, giây/từ)."""
            text = last_human(messages)
            if self.words and self.words < 10:          # build_title_model(): LoadTestModel(words=4)
                quoted = re.search(r"<<<\s*(.*?)\s*>>>", text, re.S)     # prompt đặt tên bọc câu hỏi trong <<< >>>
                return " ".join((quoted.group(1) if quoted else text).split()[:6]) or "Cuộc trò chuyện", [], 0
            last = messages[-1] if messages else None
            if getattr(last, "type", "") == "tool":
                return "Trợ lý ACH (giả lập) đã nhận lựa chọn: " + answer_of(last), [], self.word_delay
            if ASK_TAG in text:
                call = {"name": "ask_user", "id": f"call_ach_{uuid4().hex[:10]}", "args": {"questions": [{
                    "question": ASK_QUESTION, "header": "Phương án",
                    "options": [{"label": "Phương án A", "description": "Lựa chọn thứ nhất", "recommended": True},
                                {"label": "Phương án B", "description": "Lựa chọn thứ hai"}]}]}}
                return "", [call], 0
            reply = REPLY_PREFIX + (text[:400] or "(trống)")
            if SLOW_TAG in text:
                words = len(re.findall(r"\S+", reply)) or 1
                return reply, [], max(0.3, 30.0 / words)
            return reply, [], self.word_delay

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            text, calls, _ = self._plan(messages)
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text, tool_calls=calls))])

        @staticmethod
        def _call_chunk(calls):
            return ChatGenerationChunk(message=AIMessageChunk(content="", tool_call_chunks=[
                {"name": c["name"], "args": json.dumps(c["args"], ensure_ascii=False), "id": c["id"], "index": i}
                for i, c in enumerate(calls)]))

        def _stream(self, messages, stop=None, run_manager=None, **kwargs):
            text, calls, _ = self._plan(messages)
            if calls:
                yield self._call_chunk(calls)
                return
            for w in re.split(r"(\s+)", text):
                if w:
                    yield ChatGenerationChunk(message=AIMessageChunk(content=w))

        async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
            text, calls, delay = self._plan(messages)
            if calls:
                yield self._call_chunk(calls)
                return
            for w in re.split(r"(\s+)", text):
                if not w:
                    continue
                if delay and w.strip():
                    await asyncio.sleep(delay)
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
