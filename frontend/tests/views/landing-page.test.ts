import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// Spec landing-enterprise-redesign: copy rules, claim sources and links on the landing page.
const SRC = new URL("../../src/", import.meta.url);
const REPO = new URL("../../../", import.meta.url);
const read = (path: string, base = SRC) => readFileSync(fileURLToPath(new URL(path, base)), "utf8");

const page = read("components/public/LandingPage.vue");
const landingFiles = [page, read("components/public/landing/LandingCapability.vue")];
const copy = page.slice(page.indexOf("const translations"), page.indexOf("} as const;"));

describe("landing copy rules", () => {
  it("uses none of the banned marketing words in either language", () => {
    const banned = /yapay zek[aâ] destekli|AI-powered|sorunsuz|seamless|güçlendir|empower|unlock|kilidini aç|devrim|revolution|next-generation|yeni nesil|tek tıkla|world-class|dünya standartlarında|best-in-class|game-changer/i;
    expect(copy).not.toMatch(banned);
  });

  it("makes no popularity, customer or certificate claim", () => {
    expect(copy).not.toMatch(/en çok tercih|most popular|müşterilerimiz|our customers|trusted by|SOC ?2|ISO ?27001|GDPR uyumlu|GDPR compliant/i);
    expect(page).not.toMatch(/planBadge/);
  });

  it("says nothing about AI services or where analysis runs", () => {
    expect(copy).not.toMatch(/yapay zek|üçüncü taraf|third-party|\bLLM\b/i);
  });

  it("writes headings without question or exclamation marks", () => {
    const headings = [...copy.matchAll(/\b\w*(?:Title|title|Label|label)\w*: "([^"]*)"/g)].map((match) => match[1]!);
    expect(headings.length).toBeGreaterThan(14);
    for (const heading of headings) expect(heading, heading).not.toMatch(/[?!]\s*$/);
  });
});

// Every security and data claim points at the document that makes it true.
const CLAIM_SOURCES: Record<string, [string, RegExp]> = {
  sso: ["docs/guides/sso.md", /Enterprise plan can let its people sign in/],
  roles: ["backend/sentinel/models/workspaces.py", /OWNER = "owner"[\s\S]*ADMIN = "admin"[\s\S]*OPERATOR = "operator"[\s\S]*VIEWER = "viewer"/],
  audit: ["docs/guides/operator-access.md", /api\/audit\/v1\/export/],
  measurements: ["docs/security/data-inventory.md", /request and response headers and bodies/],
  code: ["docs/security/data-inventory.md", /Source code, files, folders, archives or repository access/],
  retention: ["docs/telemetry/feature-pipeline.md", /varsayılan 3 gün/],
  advisory: ["CLAUDE.md", /Model output is advisory and never an automatic authorization/],
};

describe("landing claims", () => {
  const ids = [...copy.matchAll(/\{ id: "(\w+)", title:/g)].map((match) => match[1]!);

  it("lists each claim in both languages", () => {
    expect(ids.length).toBe(14);
    expect(new Set(ids)).toEqual(new Set(Object.keys(CLAIM_SOURCES)));
  });

  it("maps every claim to a source that still says it", () => {
    for (const [id, [path, phrase]] of Object.entries(CLAIM_SOURCES)) {
      const file = fileURLToPath(new URL(path, REPO));
      expect(existsSync(file), `${id}: ${path}`).toBe(true);
      expect(readFileSync(file, "utf8"), `${id}: ${path}`).toMatch(phrase);
    }
  });
});

describe("landing links", () => {
  const routes = [...read("router/index.ts").matchAll(/path: "([^"]+)"/g)].map((match) => match[1]!);

  it("point to existing routes", () => {
    const targets = landingFiles.flatMap((source) => [...source.matchAll(/\bto(?:="|: ")(\/[^"?#]*)/g)].map((match) => match[1]!));
    expect(targets.length).toBeGreaterThan(5);
    for (const target of targets) expect(routes, target).toContain(target);
  });

  it("point to anchors that exist on the page", () => {
    const anchors = [...page.matchAll(/href="#([\w-]+)"/g)].map((match) => match[1]!);
    expect(anchors.length).toBeGreaterThan(5);
    for (const anchor of anchors) expect(page, anchor).toContain(`id="${anchor}"`);
  });
});
