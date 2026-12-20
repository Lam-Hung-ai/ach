// Helper `ach-e2e` cho hidden e2e (do harness sở hữu). Dùng trong spec:
//
//   import { test, expect } from "ach-e2e";
//   test("hai người cùng thấy", async ({ actor, ach }) => {
//     const owner = await actor("Chủ sở hữu");      // Page có context riêng, được quay video riêng
//     const member = await actor("Thành viên");
//     await owner.goto("/login");
//     const letters = await ach.mailbox();          // thư app đã "gửi" (token xác thực nằm trong body)
//   });
//
// Mỗi actor là một người dùng riêng (cookie riêng) và một video riêng `NN-<tên>.webm`; góc trên bên phải
// mỗi trang có nhãn tên actor (trong closed shadow root, không ảnh hưởng getByText/getByRole).
import { test as base, expect } from "@playwright/test";

export { expect };

const API = (process.env.ACH_API_URL || "http://127.0.0.1:8765").replace(/\/+$/, "");
const BASE = (process.env.ACH_BASE_URL || "http://127.0.0.1:3000").replace(/\/+$/, "");
const SIZE = { width: 1280, height: 720 };

function slug(s) {
  return (
    String(s)
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/đ/g, "d")
      .replace(/Đ/g, "D")
      .replace(/[^A-Za-z0-9]+/g, "-")
      .replace(/^-|-$/g, "")
      .toLowerCase() || "actor"
  );
}

function banner(label) {
  const mount = () => {
    if (document.getElementById("__ach_actor")) return;
    const host = document.createElement("div");
    host.id = "__ach_actor";
    host.style.cssText = "position:fixed;top:6px;right:6px;z-index:2147483647;pointer-events:none";
    const root = host.attachShadow({ mode: "closed" });
    const tag = document.createElement("div");
    tag.textContent = label;
    tag.style.cssText =
      "font:600 13px system-ui,sans-serif;background:rgba(17,17,17,.78);color:#fff;padding:4px 10px;border-radius:6px";
    root.appendChild(tag);
    document.documentElement.appendChild(host);
  };
  // Sau load: không chen vào DOM trước khi React hydrate.
  if (document.readyState === "complete") mount();
  else window.addEventListener("load", mount, { once: true });
}

export const test = base.extend({
  actor: async ({ browser }, use, testInfo) => {
    const made = [];
    const make = async (label) => {
      const context = await browser.newContext({
        baseURL: BASE,
        viewport: SIZE,
        locale: "vi-VN",
        recordVideo: { dir: testInfo.outputPath(`raw-${made.length + 1}`), size: SIZE },
      });
      await context.addInitScript(banner, String(label));
      const page = await context.newPage();
      made.push({ label: String(label), context, page });
      return page;
    };
    await use(make);
    let i = 0;
    for (const m of made) {
      i += 1;
      const video = m.page.video();
      await m.context.close();
      if (video) {
        await video.saveAs(testInfo.outputPath(`${String(i).padStart(2, "0")}-${slug(m.label)}.webm`));
        await video.delete();
      }
    }
  },
  ach: async ({ playwright }, use) => {
    const api = await playwright.request.newContext({ baseURL: API });
    await use({
      apiURL: API,
      baseURL: BASE,
      api,
      mailbox: async () => (await api.get("/__ach/mailbox")).json(),
    });
    await api.dispose();
  },
});
