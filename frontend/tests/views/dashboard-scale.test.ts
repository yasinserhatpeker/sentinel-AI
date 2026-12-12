import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// Spec dashboard-ui-refresh, AC1–AC4 and AC9: source-level guards for the signed-in dashboard.
const SRC = fileURLToPath(new URL("../../src/", import.meta.url));
const PUBLIC_VIEWS = /(Landing|Login|Signup|Contact|NotFound|Join)View\.vue$/;
const files = [
  ...readdirSync(join(SRC, "views")).filter((name) => name.endsWith(".vue") && !PUBLIC_VIEWS.test(name)).map((name) => join(SRC, "views", name)),
  ...readdirSync(join(SRC, "components/dashboard")).filter((name) => name.endsWith(".vue")).map((name) => join(SRC, "components/dashboard", name)),
  ...readdirSync(join(SRC, "components/settings")).filter((name) => name.endsWith(".vue")).map((name) => join(SRC, "components/settings", name)),
];
const read = (file: string) => readFileSync(file, "utf8");
const style = (file: string) => read(file).replace(/^[\s\S]*?(?=<style)/, "");
const short = (file: string) => file.slice(SRC.length);

describe("dashboard scale (AC1)", () => {
  it("uses the type scale tokens instead of pixel font sizes", () => {
    const leftovers = files.flatMap((file) => [...style(file).matchAll(/font-size:\s*[0-9.]+px/g)].map((match) => `${short(file)}: ${match[0]}`));
    expect(leftovers).toEqual([]);
  });

  it("uses the radius tokens; only round dots keep 999px or 50%", () => {
    const leftovers = files.flatMap((file) => [...style(file).matchAll(/border-radius:\s*([0-9.]+)px/g)]
      .filter((match) => Number(match[1]) < 999)
      .map((match) => `${short(file)}: ${match[0]}`));
    expect(leftovers).toEqual([]);
  });
});

describe("no dark scene panels (AC2)", () => {
  it("keeps the navy scene background off dashboard panels; code snippets may stay dark", () => {
    const leftovers = files.flatMap((file) => read(file).split("\n")
      .filter((line) => /dash-scene|--color-scene|--color-band-/.test(line) && !line.includes(".setup-snippet pre"))
      .map((line) => `${short(file)}: ${line.trim().slice(0, 80)}`));
    expect(leftovers).toEqual([]);
  });
});

describe("visible page title (AC3)", () => {
  it("renders the page label as the h1 in the dashboard header", () => {
    expect(read(join(SRC, "views/DashboardLayout.vue"))).toMatch(/<h1[^>]*>\{\{ pageLabel \}\}<\/h1>/);
  });
});

describe("neutral voice (AC4)", () => {
  const firstPerson = /\b(gördüm|buldum|düşünüyorum|bakıyorum|öneriyorum|izliyorum|yakaladım|başlarım|gösteririm|toplarım|çıkarırım|Ben Sentinel|I saw|I found|I think|I'm looking|I suggest|I'm watching|I'll|I caught|I'm Sentinel)\b/;
  const copyFiles = [
    ...files,
    ...["onboarding/home-copy.ts", "onboarding/tour.ts", "incidents/sentinel-voice.ts", "telemetry/owl-status.ts", "workspace/team.ts"].map((name) => join(SRC, name)),
  ];

  it("has no first-person sentences in dashboard copy", () => {
    const leftovers = copyFiles.flatMap((file) => read(file).split("\n")
      .filter((line) => firstPerson.test(line) && !line.trim().startsWith("//") && !line.trim().startsWith("*"))
      .map((line) => `${short(file)}: ${line.trim().slice(0, 80)}`));
    expect(leftovers).toEqual([]);
  });

  it("shows no raw audit codes for unknown history entries", () => {
    expect(read(join(SRC, "workspace/team.ts"))).not.toMatch(/other: \(action/);
  });
});

describe("overview time range (AC9)", () => {
  it("reloads the chart series when the range changes and offers 1, 6 and 24 hours", () => {
    const view = read(join(SRC, "views/OverviewView.vue"));
    expect(view).toMatch(/<SegmentedTabs v-model="range"/);
    expect(view).toMatch(/watch\(\[range, metric\], \(\) => \{ void loadSeries\(\); \}\)/);
    expect(view).toMatch(/rangeMinutes\[range\.value\]/);
    expect(view).toContain('"1h", "6h", "24h"');
  });
});

describe("chart lines without motion", () => {
  it("draws the service chart line without a dash animation that reduced motion would freeze", async () => {
    const { readFileSync } = await import("node:fs");
    const source = readFileSync(new URL("../../src/components/dashboard/HoverChart.vue", import.meta.url), "utf8");
    expect(source).not.toMatch(/stroke-dashoffset|pathLength/);
  });
});

describe("pop-up menus and the keyboard", () => {
  it("give every aria-haspopup menu arrow-key movement", () => {
    const menus = ["AccountMenu", "ProjectMenu", "RowMenu"].map((name) => readFileSync(new URL(`../../src/components/dashboard/${name}.vue`, import.meta.url), "utf8"));
    for (const source of menus) {
      expect(source).toMatch(/useMenuKeys\(/);
      expect(source).toMatch(/@keydown="menuKeys"/);
    }
  });
});

describe("type weights", () => {
  it("keeps to 400, 500 and 600 so headings and labels do not drift", () => {
    const sources = [...files, join(SRC, "styles/dashboard.css")];
    const leftovers = sources.flatMap((file) => [...read(file).matchAll(/font-weight:\s*(\d+)/g)]
      .filter((match) => ![400, 500, 600].includes(Number(match[1])))
      .map((match) => `${short(file)}: ${match[0]}`));
    expect(leftovers).toEqual([]);
  });
});

describe("top bar", () => {
  it("shows search, language, theme, settings and the signed-in person", () => {
    const layout = read(join(SRC, "views/DashboardLayout.vue"));
    for (const piece of ["dash-topbar", "<QuickJump", "<LanguageSwitch", "<ThemeToggle", "<AccountMenu", 'to="/ayarlar"']) expect(layout).toContain(piece);
    const account = read(join(SRC, "components/dashboard/AccountMenu.vue"));
    expect(account).toMatch(/account-name[\s\S]*displayName[\s\S]*roleLabel/);
  });
});

describe("incident side panel and narrow screens (AC10)", () => {
  const workspace = readFileSync(join(SRC, "components/dashboard/IncidentWorkspace.vue"), "utf8");
  const view = readFileSync(join(SRC, "views/IncidentsView.vue"), "utf8");
  it("opens the detail as a modal dialog below the two-column width, closable and returning focus", () => {
    expect(workspace).toContain("(max-width: 1180px)");
    expect(workspace).toContain(":is=\"narrow ? 'dialog' : 'article'\"");
    expect(workspace).toContain("showModal()");
    expect(workspace).toContain('@cancel.prevent="closePanel()"');
    expect(workspace).toMatch(/data-incident="\$\{returnTo\}"\]`\)\?\.focus\(\)/);
  });
  it("does not jump into the newest incident on a narrow screen", () => {
    expect(view).toMatch(/function openNewest\(\) \{\n  if \(incidents\.list\[0\] && !narrowScreen\(\)\)/);
  });
});

describe("saved views (spec dashboard-saved-views-and-ownership)", () => {
  it("deleting a view resets the list filters", () => {
    const bar = readFileSync(join(SRC, "components/dashboard/SavedViewBar.vue"), "utf8");
    const workspace = readFileSync(join(SRC, "components/dashboard/IncidentWorkspace.vue"), "utf8");
    expect(bar).toMatch(/toasts\.success\(copy\(\)\.removed\);\n\s*emit\("removed"\);/);
    expect(workspace).toContain('@removed="clearFilters"');
    expect(workspace).toMatch(/function clearFilters\(\) \{\n\s*filters\.value = \{ \.\.\.NO_FILTERS \};/);
  });
});
