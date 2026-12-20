"""ach smoke: runner black-box API chạy được (app thật dưới achapp, test dưới achrunner, chỉ HTTP)."""

import os
import time
from uuid import uuid4

import httpx

BASE = os.environ["ACH_BASE_URL"]
ORIGIN = {"Origin": "http://127.0.0.1:3000"}


def test_health_register_and_mailbox():
    with httpx.Client(base_url=BASE, timeout=30) as c:
        assert c.get("/health").status_code == 200
        email = f"smoke-{uuid4().hex[:10]}@example.com"
        r = c.post("/api/v1/auth/register", headers=ORIGIN,
                   json={"email": email, "name": "Người thử", "password": "Mat-khau-rat-dai-2026!"})
        assert r.status_code == 201, r.text
        for _ in range(40):
            if any(email in x.get("to", "") for x in c.get("/__ach/mailbox").json()):
                return
            time.sleep(0.25)
        raise AssertionError("không thấy thư xác thực trong /__ach/mailbox")
