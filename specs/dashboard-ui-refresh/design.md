---
slug: dashboard-ui-refresh
title: An enterprise-grade refresh of the signed-in dashboard in the landing page's visual language
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-11 19:35
updated: 2026-12-11 20:20
---

# Design — An enterprise-grade refresh of the signed-in dashboard in the landing page's visual language

## Approach

Restyle, do not rebuild. Every screen keeps its data, stores, routes and behaviour. The
work is in four steps, each shippable on its own:

1. **Foundations and shell:** tokens, buttons, pills, icons, side menu and the page header row that replaces the top bar.
2. **Genel durum and Servisler.**
3. **Olaylar and Bildirimler.**
4. **Ana sayfa, Kurulum, Ayarlar, Ekip, Geçmiş, Deneyler, first-data state.**

Reference for the look: the landing page on `feature/landing-enterprise` (light first,
soft tints, small radii, no eyebrow labels) and, for density, the dashboards of
established monitoring and incident tools: a visible page title, quiet chrome, tables
for lists, colour only where it carries status. No text, images or brand colours are
copied from any product.

## General structure

One shell and four page types. Every screen is one of the four, so a reader learns the
product once. Patterns are taken from the landing page (look) and from Honeycomb and
Passbolt (layout); see requirements.md → Reference research.

### Shell

```text
┌───────────────┬──────────────────────────────────────────────────────────┐
│ ◉ SentinelAI  │ Page title                         [time]  🔔  (avatar)  │
│ [Demo ortamı▾]│ One plain line about this screen        [Primary action] │
│               ├──────────────────────────────────────────────────────────┤
│ ▣ Genel durum │                                                          │
│ ▣ Servisler   │  page content (one of the four page types)               │
│ ▣ Olaylar   2 │                                                          │
│ ▣ Bildirimler │                                                          │
│ ▣ Deneyler    │                                                          │
│ ───────────── │                                                          │
│ ▣ Kurulum     │                                                          │
│ ▣ Ekip        │                                                          │
│ ▣ Geçmiş      │                                                          │
│ ▣ Ayarlar     │                                                          │
│ ───────────── │                                                          │
│ ▣ Başlarken   │                                                          │
└───────────────┴──────────────────────────────────────────────────────────┘
```

- The project menu moves from the top bar to the top of the side menu (Honeycomb's
  environment switch). "Yeni proje" is inside it.
- The separate top bar goes. The page header row carries the title on the left and, on
  the right, only the time range (where the page has one), the bell and the avatar.
  Avatar menu: name, role, theme, language, reduced motion, tour, guide, "Çıkış yap"
  (Passbolt's compact menu). This saves one full row on every screen and on a phone.
- Menu groups: watch (Genel durum, Servisler, Olaylar, Bildirimler, Deneyler) and set up
  (Kurulum, Ekip, Değişiklik geçmişi, Ayarlar); Başlarken last. Hairlines, no group labels.

### Page type 1 — Overview (Genel durum)

```text
 Summary sentence ................................................ [Olaya bak]
 ┌ Açık olay ┬ Sapma gösteren ┬ Veri gelmeyen ┬ Sapma süresi (1 sa) ┐   one strip
 └───────────┴────────────────┴───────────────┴─────────────────────┘
 ┌ Sistem ritmi — light chart, amber deviation marks ──────────────────┐
 └─────────────────────────────────────────────────────────────────────┘
 Servisler                                  [Yalnızca sapanlar] [Hepsi]
 ┌ Servis ─────── Durum ─── Son 1 saat ─── Not ──────────────────── › ┐
 │ payments-api   ● Sapma   ╱╲╱──╱╲        Yanıt süresi 4 kat         │
 │ orders-api     ● Normal  ───────                                    │
 └─────────────────────────────────────────────────────────────────────┘
```

### Page type 2 — List and details (Olaylar, Bildirimler, Ekip, Değişiklik geçmişi)

```text
 [Tümü 7] [Açık 1] [İncelemede 0] [Çözüldü 6]          [Servis ▾] [Ara]   filters on top
 ┌ list / table ──────────────┐ ┌ details of the selected row ───────────┐
 │ ● Açık  inventory-api …    │ │ Title            ● Kritik ● Açık        │
 │ ● Çözüldü reporting-…      │ │                    [Üstlen] [Çözüldü]   │
 │                            │ │ finding · Sentinel önerisi · evidence   │
 └────────────────────────────┘ └─────────────────────────────────────────┘
```

- Olaylar keeps its full-height detail column. Ekip and Değişiklik geçmişi open a narrow
  details panel beside the selected row (Passbolt). Bildirimler is a list only; a row
  opens the incident.

### Page type 3 — Object detail (Servisler)

```text
 [inventory-api ▾]  ● Normal   Stoğu ayırır ve düşer      [1 sa][6 sa][24 sa] [Dün]
 Summary sentence with the incident link
 ┌ Yanıt süresi ──────────┐ ┌ Hatalar ────────────────┐   two columns ≥ 1100 px
 └────────────────────────┘ └─────────────────────────┘
 ┌ Trafik ────────────────┐ ┌ Kaynaklar ──────────────┐
 Bağlantılar (chips) · Son olaylar (table)
```

### Page type 4 — Settings (Ayarlar, Kurulum)

```text
 Bildirim kanalları · Kişisel bildirimler · Kurumsal giriş · Görünüm      section links
 ─────────────────────────────────────────────────────────────────────────
 Label                                   control
 One line that explains it               [switch] / [select] / [⋯]
 ─────────────────────────────────────────────────────────────────────────
```

- Kurulum uses the same page type with a three-step stepper on top.

### Time range on Genel durum (requester, 2026-12-11)

- The page header row of Genel durum shows `[1 sa][6 sa][24 sa]`, the same segmented
  control and wording as Servisler; default 1 sa; the choice lives in the view (not the URL).
- Range → series request: 1 sa = 60 min / 1 m, 6 sa = 360 min / 5 m, 24 sa = 1440 min /
  15 m (`bucketFor` in `ServiceDetailView.vue`, moved to `telemetry/` and shared).
- Follows the range: rhythm chart and its axis words, service sparklines, the
  "Sapma süresi" figure, deviation marks, and the incident list used for the summary.
- Stays "now": status pills, open-incident count, silent-service count (the overview
  endpoint returns the latest state, not a window).
- The 30-second refresh reloads the chosen range. No new endpoint, store or parameter.

## Foundations

### Type scale (Geist, one family)

| Token | Size / line height | Weight | Use |
|---|---|---|---|
| `--text-xs` | 12 / 16 | 500 | Table headers, axis labels, meta |
| `--text-sm` | 13 / 18 | 400–500 | Secondary text, pills |
| `--text-base` | 14 / 20 | 400–500 | Body, table cells, buttons |
| `--text-md` | 16 / 24 | 600 | Card and section titles |
| `--text-lg` | 20 / 28 | 600 | Summary sentence, incident title |
| `--text-xl` | 24 / 32 | 600, −0.02 em | Page title (`h1`) |
| `--text-num` | 28 / 32 | 600, tabular | Key figures |

Numbers use `font-variant-numeric: tabular-nums`. No uppercase labels (the settings menu
head "AYARLAR" goes). Replaces 14 sizes (11–29 px, including 12.5 px).

### Radius, spacing, elevation

- Radius: `--radius-sm` 4 px (pills, chips, inputs inside tables), `--radius-md` 6 px
  (buttons, inputs, segmented tabs, menu items), `--radius-lg` 8 px (cards, panels,
  tables, menus), `--radius-xl` 12 px (dialogs only). `999px` only for dots and the
  avatar. Replaces 15 values.
- Spacing: 4 px grid; page gap 24 px, card padding 20 px (16 px under 560 px),
  section gap 32 px.
- Elevation: borders, not shadows. One shadow token for floating menus and dialogs.

### Buttons

One set in `dashboard.css`, sentence case, 6 px radius, like the landing page:

| Variant | Look | Use |
|---|---|---|
| `dash-btn` (primary) | Filled `--color-primary`, 36 px | One per view: the main action |
| `dash-btn--secondary` | White, 1 px `--color-control-line` | Other actions |
| `dash-btn--ghost` | No border until hover | Row actions, "Daha fazla" |
| `dash-btn--danger` | Red ink on white, red fill on confirm | Remove, close incident confirm |
| `dash-btn--sm` | 32 px | Inside tables and cards |

Arrows (`→`) leave buttons; links keep them only for "see all". Disabled state keeps 55 %
opacity and the not-allowed cursor.

### Status colours from the landing tints

The four tints in `styles/public.css` move to `tokens.css` as shared roles (light and
dark values unchanged), then the dashboard maps them to meaning, one meaning per tint:

| Tint | Meaning in the dashboard | Examples |
|---|---|---|
| Green | Healthy, resolved, done | "Normal" pill, resolved incident, setup step done |
| Amber | Deviation, open, needs attention | "Sapma var" pill, open incident, active experiment banner |
| Blue | Neutral information, in progress | "İnceleniyor" pill, info notices, active menu item |
| Violet | Sentinel's suggestion and grouping | "Ne yapılabilir" box, incident spanning several services |

Grey stays for no data. Red (`--color-bad`) only for critical severity and errors. A
`StatusPill.vue` (dot + text on the soft tint, `--radius-sm`, `--text-sm`) replaces the
mix of `StatusGlyph`, coloured text and `::before` dots. Colour is never the only signal:
every pill has text.

### Page header

New `PageHeader.vue` rendered by `DashboardLayout.vue` from route meta: `h1` title
(`--text-xl`), one plain line underneath (`--text-base`, muted) and an actions slot on
the right. No label above the title. The sr-only `h1` goes. Screens that need a contextual
title (a service name, an incident) render their own `h2` below the header.

### Shell

- **Side menu** (248 px → 232 px): project menu on top, then the groups in General
  structure → Shell, each item with a 16 px line icon. Items 36 px high, `--radius-md`, `--text-base`
  weight 500. Active item: blue soft tint ground, heading-coloured text and a 2 px blue
  mark on the left; not a navy fill. Unread count as a small grey/blue pill.
- **No separate top bar**: the page header row holds the bell and the avatar menu (see
  General structure → Shell). The upgrade offer becomes a small secondary button at the
  bottom of the side menu. Icon buttons are 32 px squares with `--radius-md`.
- **Phones**: one row with menu button, page title, bell and avatar; the project menu is
  inside the side menu sheet.
- **Content width** stays 1200 px; tables may use the full width.
- **Focus**: one style everywhere, 2 px `--color-focus` outline, 2 px offset.

### Motion

Keep: one 160 ms page fade, skeleton shimmer, live dot, chart line drawing on first load
only, menu pop. Remove: `dash-rise` stagger on every block, arrow nudges, icon rotation,
padding slide on row hover, meter fill animation, pulsing "thinking" text (a static
skeleton already shows progress). Reduced-motion rules stay.

### Dark theme

Same layout. Cards on `--color-card` (#16191f), tints use the existing dark values from
`public.css`. The six navy "scene" panels already blend into the near-black page; they
become ordinary cards with the same hairline.

## Screen by screen

### Genel durum (`OverviewView.vue`)

Today: summary card, navy rhythm band with four figures, then a grid of equal service cards.

- Page header "Genel durum", line "Seçilen aralıkta servislerinizin durumu.", range
  control (1 sa, 6 sa, 24 sa), action
  "Olaya bak" when an incident is open (moves out of the summary card).
- **Summary strip**: the status sentence (`--text-lg`) and the suggestion as a violet
  inline note, without a card frame.
- **Key figures row**: one bordered strip split by dividers, four cells (Açık olay,
  Sapma gösteren servis, Veri gelmeyen servis, Son bir saatte sapma süresi) with
  `--text-num` values and an amber or green pill where it matters. Not four cards.
- **Rhythm chart** on a white card, blue line, amber deviation segments and marks, grey
  dashed gaps . Axis labels in `--text-xs`.
- **Services as a table** instead of a card grid: Servis (name + role), Durum (pill),
  Son 1 saat (sparkline), Not, link. Deviating services sort first. Removes the repeated
  "Sakin, her zamanki ritminde" lines: the note column is empty when the service is normal.
- Active experiment notice becomes an amber banner with one link.

### Servisler (`ServiceDetailView.vue`)

Today: underline tabs of every service, header, blue "Sentinel:" strip, one full-width
panel per measurement.

- Page header "Servisler"; with a service selected, a sub-header: service name (`h2`,
  `--text-lg`), status pill, role line; range tabs and "Dünle karşılaştır" on the right.
- Service switcher becomes a compact select (searchable when there are more than eight
  services) instead of a tab row that wraps.
- Summary line without the "Sentinel:" prefix, as a plain sentence with the incident link.
- Measurement panels in a two-column grid at ≥ 1100 px (traffic, errors, response time,
  resource panels), each with its state pill in the panel header.
- Dependencies stay as chips (`--radius-sm`), the current service on a blue tint, not navy.
- Recent incidents as a small table (title, started, status pill).

### Olaylar (`IncidentsView.vue`, `IncidentWorkspace.vue`, `IncidentRow.vue`)

The list + detail layout stays; it is the right pattern.

- Page header "Olaylar", line "Açık ve çözülen olaylar, en yenisi üstte.".
- List: status tabs with the light active style, sized to fit four labels with counts
  (or a select under 1100 px); each row has a status pill, title,
  services and time; the selected row has a 2 px blue left mark. "Sentinel inceledi"
  becomes a small violet "Öneri hazır" pill.
- Detail header: title (`h2`, `--text-lg`), pills for severity and status, time range,
  and the actions "Üstlen" (secondary) and "Çözüldü olarak kapat" (primary) at the top
  right instead of at the bottom of a long page.
- **Finding** moves from a navy panel to a white card: the measured change as the lead
  sentence, detection time and level as two figures, and "Ne yapılabilir" as a violet
  tinted box with numbered steps. "Yeniden iste" as a secondary button.
- Measurement chart, evidence table and affected services keep their content; the
  "Kayıt ayrıntıları" disclosure gets the standard card style.

### Bildirimler (`NotificationsView.vue`, `NotificationBell.vue`)

- Page header "Bildirimler", line from today's intro, actions "Tümünü okundu say"
  (secondary) and a link to notification settings.
- Inbox as a table-like list in one card: unread dot, text, event, severity pill, time.
  The blue "Yeni" pill goes (the dot and bold text already say it).

### Ayarlar (`SettingsView.vue`)

- Page header "Ayarlar". One column with a short in-page section list (Bildirim kanalları,
  Kişisel bildirimler, Kurumsal giriş, Görünüm). Sections as setting rows: label and one line on the left,
  control on the right, hairline between rows (the common enterprise settings layout).
- Channel rows: name, type, events, an on/off switch and a "⋯" menu with Test, Düzenle,
  Kaldır, instead of four small buttons per row.

### Kurulum (`SetupView.vue`)

- Page header "Kurulum", line "Servislerinizi bağlayın ve anahtarları yönetin."; the navy
  intro becomes the header line, the uppercase "DEMO" label becomes a grey "Demo" pill next
  to the project name, and "izliyorum" becomes "5 servis izleniyor".
- Three steps as a vertical stepper; a finished step has a green tint and check.
- Code blocks in a monospace stack (`ui-monospace`), `--radius-lg`, copy button inside.
- Plan and keys as plain tables.

### Deneyler (`ExperimentsView.vue`, demo only)

- Page header "Deneyler", line "Demo ortamında bir servise kontrollü arıza verin.".
- Fault choices as a radio list of rows (name + one line) instead of tiles.
- The navy live flow becomes a white card with a vertical timeline; the running step has
  an amber tint.

### Ekip and Değişiklik geçmişi (`TeamView.vue`, `HistoryView.vue`)

- Page headers with actions ("Üye davet et", "Dışa aktar").
- Members and audit entries as tables (time, person, what changed); roles as grey pills;
  retention and export as setting rows under the table, not side cards.
- Each audit event gets a plain sentence ("Deney hedefleri değiştirildi", "Servis haritası
  güncellendi") and the actor's name when known ("Sistem" for automatic changes); the raw
  event code stays in the export only. Copy-only change; the API already returns the code.

### Ana sayfa (`HomeView.vue`) and first data (`FirstSteps.vue`)

- Ana sayfa becomes "Başlarken" (same `/ana-sayfa` path, last in the menu); sign-in opens
  Genel durum. No navy flow, no grid of screen cards. A short
  "Başlarken" checklist (connect, first data, invite team, set notifications) with a green
  done state, and the terms as a collapsible glossary.
- `FirstSteps` uses the same checklist look.

## Copy rules

- Statements in the third person or imperative: "Son bir saatte 6 dakika sapma görüldü",
  not "… gördüm". First-person verbs checked by the test: `gördüm`, `buldum`, `düşünüyorum`,
  `bakıyorum`, `öneriyorum`, `I saw`, `I found`, `I think`, `I'm looking`, `I suggest`.
- "Sentinel" appears only as the name of the suggestion area ("Sentinel önerisi").
- Landing banned words apply (see `landing-enterprise-redesign` design.md → Copy rules).
- No method, engine, detector, model or record-ID text (standing rule).
- Page lines say what the screen is for in one sentence; no exclamation marks, no emoji.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: presentation only; no data stored, changed or deleted`
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: no new API call; existing role checks and route guards unchanged`

### Mutation, audit and logging

- Status: `not_applicable: existing actions keep their endpoints and audit entries; only their buttons move`

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry change`

### Operational safety

- Status: `not_applicable: frontend only; no container restart; rollback is a revert per step`

## Probe findings

- `frontend/src/styles/dashboard.css` — 63 lines; `.dash-btn` 46 px / 10 px radius,
  navy active menu item (`--color-heading` fill).
- Dashboard views and components use 15 radius values and 14 font sizes (grep count,
  2026-12-11); buttons 36/38/40/46 px.
- `--color-scene` navy panels: `RhythmBand`, `IncidentWorkspace` (finding), `HomeView`
  (flow), `FirstSteps`, `SetupView`, `ExperimentsView`.
- `DashboardLayout.vue` — the only `h1` is `sr-only`; no screen shows its title.
- `TopBar.vue` — seven controls, round icons, sign-out as its own pill.
- `IncidentRow.vue` — "Sentinel inceledi" text and `::before` dots for status.
- `tests/views/sentinel-copy.test.ts` and `overview-view.test.ts` — copy and overview
  tests to extend; `landing-page.test.ts` has the banned-word list to share.
- Landing tints live in `styles/public.css` (`.landing-tint-1..4`); public pages scope
  `.dark` to a wrapper, the dashboard puts it on `<html>`, so shared roles go in `tokens.css`.
- Overlapping specs: `presentation-ux-improvements` (active, one task left: commit
  trailer) touched the incident list and overview; `incident-notifications` (active)
  owns `NotificationsView`/`SettingsView`. This spec changes their look only.
- Browser audit (2026-12-11, demo project, dark theme, 1440 px and 375 px; light theme
  from the real captures in `frontend/public/landing/*.webp`):
  - Every screen opens with a muted intro line and no title; the first heading the eye
    meets is a card title.
  - Olaylar: the four status tabs do not fit the list column ("İncelemede 0" runs into
    "Açık 1").
  - Servisler: the response-time chart draws flagged dots far above an almost flat line
    with most of the plot empty; panels are full width, so one service is a long scroll.
  - Bildirimler: every unread row repeats a "Yeni" pill beside the dot.
  - Deneyler: eight equal fault tiles; the live flow says "Bu deneyde sapmayı yakaladım".
  - Kurulum: an uppercase "DEMO" label above the heading (the eyebrow pattern removed from
    the landing) and "5 servisinizi izliyorum." in first person.
  - Değişiklik geçmişi: entries read "Biri bir değişiklik yaptı (fault.targets_changed)",
    an unnamed actor and a raw event code.
  - Ayarlar: notification channels, SSO, personal notifications and appearance sit in two
    uneven columns of cards; native checkboxes.
  - 375 px: the top bar takes two rows and seven controls before any content.

## Rejected alternatives

| Option | Why not |
|---|---|
| Adopt a component library (PrimeVue, Vuetify, shadcn-vue) | New dependency and a second visual language; tokens + a few components cover it |
| Keep the navy scenes and only fix spacing | The navy blocks are the main source of the "template" look next to the new landing |
| Card grid for services with fewer words | Still equal cards; a table scales to many services and sorts by status |
| Full rebuild of screens and stores | Behaviour is tested and correct; risk without user benefit |

## API and data contract

- None. No endpoint, schema, store or route changes.

## Impact analysis

- Changed: dashboard styles, dashboard view templates, two new presentational components, copy.
- Possibly affected: tour anchors (`data-tour`), view tests that select by class, the
  landing screenshots (they show the old dashboard and should be recaptured after step 4).
- Risk: visual regressions in less-used states (errors, empty, demo-only); mitigated by
  AC6 screen-by-state checks.
- Recommendation: ship in the four steps above, foundations first.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-11 | Requester answers: light rhythm chart, neutral voice, Genel durum after sign-in, own menu icons, one PR with four commits, sign-out in the account menu | Review of the draft |
| 2026-12-11 | Genel durum gets the 1 sa / 6 sa / 24 sa range; existing endpoints and buckets | Requester answer to open question 7 |
| 2026-12-11 | General structure: one shell, four page types; project menu in the side menu, no separate top bar, filters on top of lists, details beside the row, settings as rows | Requester asked for Honeycomb and Passbolt as layout references |
| 2026-12-11 | Draft opened from a code audit, product captures and a live audit of every screen (dark, 1440 and 375 px) | Requester signed in to the session browser |
| 2026-12-11 | After a first pass the requester asked for 3–4 whole-page options in the style of Honeycomb, 1Password and Passbolt. Four static mock-ups were shown: A analysis, B health score, C list + detail, D status page | Requester: the first pass did not feel enterprise enough |
| 2026-12-11 | Option A (analysis) chosen for Genel durum. It has a query bar (service, measure), the range and a copy-link button in the header, four figures, one line per service with deviation shading and the incident start, a deviation map, and a table showing response time "now / usually". The old rhythm strip and summary panel were removed. No API change: `/telemetry/series` already takes `metric` and returns per-service lines and deviations | Requester chose A and asked to fix the mock-up's font distortion and the "p95" wording |
| 2026-12-11 | Side menu kept as built. The header bell was removed (Bildirimler stays in the side menu with its count) and a settings button was added next to the account avatar | Requester |
| 2026-12-11 | "p95" is no longer a visible label. Response time is explained once as "the slowest 5% of requests", and the table shows "Şimdi / Normalde". Percentages use the Turkish form (%0,1) | Requester: plain wording; memory: plain UI language |
| 2026-12-11 | UX audit fixes: service chart lines no longer use a draw animation (the app's "Hareketi azalt" froze it and hid the line); the overview smoothing no longer lets an edge spike set the scale; incident labels drop "(p95)"; the overview figure is "Süren olay" because it counts open and investigating incidents; figure notes wrap on phones; the overview header shows when data was last loaded. |
| 2026-12-11 | Service page states agree: chart pills say "Şu an normal" because they judge the latest value, and a service still marked as deviating whose charts are back in range reads "Sapma işareti sürüyor, ama ölçümler şu an olağan aralıkta". Request-count charts (service Trafik, overview İstek sayısı) drop the last bucket while it is still filling, so a partial minute no longer looks like a fall. |
| 2026-12-12 | Manual checks: pop-up menus that announce `aria-haspopup` now move with arrow keys (shared `useMenuKeys`), and the overview figures draw their dividers with grid gaps so the 2×2 layout has no broken corner. |
| 2026-12-12 | Top bar added above the page header (after Datadog and Passbolt): project › page on the left, a "search and go" box in the middle (⌘K / Ctrl K; pages, services, recent incidents already loaded, no new API), language switch, settings and an account chip with name and role on the right. The account menu gains Ayarlar and loses the language row. Type weights are limited to 400/500/600, bare `small` uses `--text-xs`, and base.css `dd` weight no longer leaks in. Copy: fault names are lower-case inside sentences, "normal aralık" is used everywhere, and stiff "Sentinel ... karşılaştırdı" sentences are plain. |
| 2026-12-12 | Top bar follows Passbolt more closely: the project › page breadcrumb is removed and search moves to the left; a theme button (moon/sun) joins language and settings; the settings icon is a gear in the bar and the side menu; the account chip shows a person icon instead of initials, and the theme row leaves the account menu. "Bağlantıyı kopyala" is removed from Genel durum (it copied the page address and was unclear); range and measure still live in the address. |

## Rules consulted

- `CLAUDE.md`, `specs/README.md`, `frontend/.ai/README.md`, `frontend/.ai/frontend-ai-rules.md`,
  `frontend/.ai/project-conventions.md`
- `specs/landing-enterprise-redesign/` (on `feature/landing-enterprise`)
- Memory: plain UI language (no method/engine/detector labels)
