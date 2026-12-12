<script setup lang="ts">
import { homeCopy } from "../onboarding/home-copy";
import { defineCopy } from "../i18n";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import { greetingFor } from "../onboarding/greeting";
import { usePeopleStore } from "../stores/people";
import { useSessionStore } from "../stores/session";
import { useTourStore } from "../stores/tour";

const copy = defineCopy({
  tr: { about: "SentinelAI hakkında", tour: "Turu başlat", toOverview: "Genel duruma git", flow: "Akış", screens: "Ekranlar", terms: "Terimler", notes: "Bilinmesi gerekenler" },
  en: { about: "About SentinelAI", tour: "Start the tour", toOverview: "Go to overview", flow: "How it works", screens: "Screens", terms: "Terms", notes: "Good to know" },
});
const home = computed(() => homeCopy());
const tour = useTourStore();
const session = useSessionStore();
const people = usePeopleStore();
// The name given at sign-up, not the e-mail address the account signs in with.
const greetName = computed(() => people.profile?.name?.trim().split(/\s+/)[0] || (session.username.includes("@") ? "" : session.username));
// Local-time greeting before Sentinel's sentence; refreshed each minute while the page is open.
const now = ref(new Date());
let clock: number | undefined;
const greeting = computed(() => `${greetingFor(now.value)}${greetName.value ? `, ${greetName.value}` : ""}.`);
onMounted(() => { clock = window.setInterval(() => { now.value = new Date(); }, 60_000); });
onBeforeUnmount(() => window.clearInterval(clock));
</script>

<template>
  <Teleport defer to="#dash-head-actions">
    <button type="button" class="dash-btn dash-btn--secondary" @click="tour.start()">{{ copy().tour }}</button>
    <RouterLink class="dash-btn" to="/genel-durum">{{ copy().toOverview }}</RouterLink>
  </Teleport>

  <section class="home-intro" :aria-label="copy().about">
    <p class="home-say">{{ greeting }} {{ home.intro.say }}</p>
    <p class="dash-note">{{ home.intro.note }}</p>
  </section>

  <section class="home-block" aria-labelledby="flow-title">
    <h2 id="flow-title" class="home-title">{{ copy().flow }}</h2>
    <ol class="home-flow">
      <li v-for="(step, index) in home.flow" :key="step.title">
        <span class="home-flow-n" aria-hidden="true">{{ index + 1 }}</span>
        <strong>{{ step.title }}</strong>
        <span>{{ step.text }}</span>
      </li>
    </ol>
  </section>

  <section class="home-block" aria-labelledby="screens-title">
    <h2 id="screens-title" class="home-title">{{ copy().screens }}</h2>
    <table class="dash-table home-screens">
      <tbody>
        <tr v-for="screen in home.screens" :key="screen.to">
          <th scope="row"><RouterLink class="home-screen-link" :to="screen.to">{{ screen.title }}</RouterLink></th>
          <td>{{ screen.shows }}</td>
          <td class="home-when">{{ screen.when }}</td>
        </tr>
      </tbody>
    </table>
  </section>

  <div class="home-columns">
    <section class="home-block" aria-labelledby="terms-title">
      <h2 id="terms-title" class="home-title">{{ copy().terms }}</h2>
      <dl class="home-terms">
        <div v-for="item in home.terms" :key="item.term"><dt>{{ item.term }}</dt><dd>{{ item.text }}</dd></div>
      </dl>
    </section>
    <section class="home-block" aria-labelledby="notes-title">
      <h2 id="notes-title" class="home-title">{{ copy().notes }}</h2>
      <ul class="home-notes">
        <li v-for="note in home.notes" :key="note" class="dash-notice">{{ note }}</li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.home-intro { display: grid; gap: 6px; max-width: 760px; }
.home-say { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 500; line-height: 1.5; }
.home-block { display: grid; gap: 12px; }
.home-title { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 600; }
.home-flow { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0; margin: 0; padding: 0; overflow: hidden; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); list-style: none; }
.home-flow li { display: grid; gap: 4px; align-content: start; padding: 16px; }
.home-flow li + li { border-left: 1px solid var(--color-line); }
.home-flow-n { display: grid; width: 24px; height: 24px; place-items: center; margin-bottom: 6px; border-radius: 50%; background: var(--select-bg); color: var(--select-ink); font-size: var(--text-xs); font-weight: 600; }
.home-flow li:last-child .home-flow-n { background: var(--color-heading); color: var(--color-on-heading); }
.home-flow strong { color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.home-flow li > span:last-child { color: var(--color-muted); font-size: var(--text-sm); line-height: 1.5; }
.home-screen-link { color: var(--color-link); font-weight: 600; text-decoration: none; white-space: nowrap; }
@media (hover: hover) { .home-screen-link:hover { text-decoration: underline; } }
.home-when { color: var(--color-muted); }
.home-columns { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); gap: 24px; align-items: start; }
.home-terms { display: grid; margin: 0; border-top: 1px solid var(--color-line); }
.home-terms div { display: grid; grid-template-columns: 130px minmax(0, 1fr); gap: 16px; padding: 10px 4px; border-bottom: 1px solid var(--color-line); }
.home-terms dt { color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.home-terms dd { margin: 0; color: var(--color-ink); font-size: var(--text-base); line-height: 1.5; }
.home-notes { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
@media (max-width: 900px) {
  .home-flow { grid-template-columns: 1fr; }
  .home-flow li + li { border-left: 0; border-top: 1px solid var(--color-line); }
  .home-columns { grid-template-columns: 1fr; }
  .home-terms div { grid-template-columns: 1fr; gap: 4px; }
  .home-screens td.home-when { display: none; }
}
</style>
