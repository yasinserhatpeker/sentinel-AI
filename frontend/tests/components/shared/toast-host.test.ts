import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// The source folder this test reads from (tests mirror the src/ layout).
const SOURCE_DIR = new URL("../../../src/components/shared/", import.meta.url);

const file = (path: string) => fileURLToPath(new URL(path, SOURCE_DIR));
const read = (path: string) => readFileSync(file(path), "utf8");

describe("toast host", () => {
  it("announces errors assertively and other results politely", () => {
    const host = read("./ToastHost.vue");
    expect(host).toContain('{ key: "alert", role: "alert", live: "assertive", items: errors.value }');
    expect(host).toContain('{ key: "status", role: "status", live: "polite", items: others.value }');
    expect(host).toContain(':aria-label="copy().close"');
    expect(host).toContain('close: "Bildirimi kapat"');
    expect(host).toContain('close: "Dismiss notification"');
    expect(host).toContain("prefers-reduced-motion");
  });

  it("is mounted once and replaces the old toast and the hidden project notice", () => {
    expect(read("../../App.vue").match(/<ToastHost \/>/g)).toHaveLength(1);
    expect(existsSync(file("../dashboard/UndoToast.vue"))).toBe(false);
    expect(read("../dashboard/ProjectMenu.vue")).not.toContain('class="sr-only" role="status"');
  });

  it("reports a failed sign-in as a toast instead of an inline line", () => {
    const login = read("../../views/LoginView.vue");
    expect(login).not.toContain('role="alert"');
    expect(login).toContain("toasts.error(");
    // auth.ts throws a plain Error whose message is the API code, so wrong credentials get their own text.
    expect(login).toContain("error instanceof Error ? error.message");
  });
});
