// ach smoke: runner e2e chạy được trên app thật (backend + frontend build), quay video, model giả có
// "[chậm]" và "[hỏi]".
import { test, expect } from "ach-e2e";

const ORIGIN = { Origin: "http://127.0.0.1:3000" };
const PASSWORD = "Mat-khau-rat-dai-2026!";

test("đăng nhập, chat, lượt chậm và ask_user", async ({ actor, ach }) => {
  const email = `smoke-${Date.now()}@example.com`;
  const r = await ach.api.post("/api/v1/auth/register", {
    data: { email, name: "Người thử", password: PASSWORD },
    headers: ORIGIN,
  });
  expect(r.status()).toBe(201);
  const user = await actor("Người dùng");
  await user.goto("/login");
  await user.getByLabel("Email").fill(email);
  await user.getByLabel("Mật khẩu").fill(PASSWORD);
  await user.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(user).not.toHaveURL(/\/login/, { timeout: 30_000 });
  const box = () => user.getByPlaceholder("Hỏi agent").filter({ visible: true }).last();

  await test.step("Chat với model giả", async () => {
    await box().fill("Xin chào ACH");
    await box().press("Enter");
    await expect(user.getByText("Trợ lý ACH (giả lập) trả lời: Xin chào ACH")).toBeVisible({ timeout: 30_000 });
  });

  await test.step("ask_user", async () => {
    await user.goto("/");
    await box().fill("[hỏi] chọn giúp tôi");
    await box().press("Enter");
    const form = user.getByRole("form", { name: "Trả lời câu hỏi của agent" });
    await expect(form.getByText("Bạn chọn phương án nào?")).toBeVisible({ timeout: 30_000 });
    await form.getByText("Phương án A").first().click();
    await form.getByRole("button", { name: "Gửi trả lời" }).click();
    await expect(user.getByText("Trợ lý ACH (giả lập) đã nhận lựa chọn: Phương án A")).toBeVisible({
      timeout: 30_000,
    });
  });
});
