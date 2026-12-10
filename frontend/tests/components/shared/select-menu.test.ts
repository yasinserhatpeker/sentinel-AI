import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const SRC = fileURLToPath(new URL("../../../src/", import.meta.url));

function vueFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? vueFiles(path) : path.endsWith(".vue") ? [path] : [];
  });
}

// Native <select> lists render with the operating system's look, so every dropdown goes
// through SelectMenu, which matches the top bar menus in both themes.
describe("dropdowns", () => {
  it("use SelectMenu instead of a native select", () => {
    const offenders = vueFiles(SRC).filter((path) => /<select[\s>]/.test(readFileSync(path, "utf8")));
    expect(offenders).toEqual([]);
  });

  it("keep native required validation and the combobox pattern", () => {
    const source = readFileSync(join(SRC, "components/shared/SelectMenu.vue"), "utf8");
    expect(source).toContain('role="combobox"');
    expect(source).toContain('role="listbox"');
    expect(source).toMatch(/<input v-if="required"[^>]*required/);
  });
});
