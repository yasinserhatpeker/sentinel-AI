import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const SRC = fileURLToPath(new URL("../../src/", import.meta.url));
// The demo system's services. The dashboard learns every service from the API (service list,
// service map, fault targets); naming one here would tie the product to that system again
// (spec demo-services-decoupling).
const DEMO_SERVICES = /\b(orders-api|payments-api|inventory-api|notifications-api|reporting-worker)\b/;

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? sourceFiles(path) : /\.(ts|vue)$/.test(path) ? [path] : [];
  });
}

describe("monitored systems", () => {
  it("are never named in dashboard code", () => {
    const offenders = sourceFiles(SRC).filter((path) => DEMO_SERVICES.test(readFileSync(path, "utf8")));
    expect(offenders).toEqual([]);
  });
});
