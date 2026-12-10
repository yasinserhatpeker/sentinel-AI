<script setup lang="ts">
import OwlMark from "../components/shared/OwlMark.vue";
import { homeCopy } from "../onboarding/home-copy";
import { defineCopy } from "../i18n";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import { greetingFor } from "../onboarding/greeting";
import { useSessionStore } from "../stores/session";
import { useTourStore } from "../stores/tour";

const copy = defineCopy({
  tr: { about: "SentinelAI hakkında", tour: "Turu başlat", toOverview: "Genel duruma git", flow: "Akış", screens: "Ekranlar", terms: "Terimler", notes: "Bilinmesi gerekenler" },
  en: { about: "About SentinelAI", tour: "Start the tour", toOverview: "Go to overview", flow: "How it works", screens: "Screens", terms: "Terms", notes: "Good to know" },
});
const home = computed(() => homeCopy());
const tour = useTourStore();
const session = useSessionStore();
// Local-time greeting before Sentinel's sentence; refreshed each minute while the page is open.
const now = ref(new Date());
let clock: number | undefined;
const greeting = computed(() => `${greetingFor(now.value)}${session.username ? `, ${session.username}` : ""}.`);
onMounted(() => { clock = window.setInterval(() => { now.value = new Date(); }, 60_000); });
onBeforeUnmount(() => window.clearInterval(clock));
</script>

<template>
  <section class="home-intro dash-scene dash-rise" style="--rise-delay: 60ms" :aria-label="copy().about">
    <OwlMark :size="112" />
    <div class="home-intro-text">
      <p class="dash-say">{{ greeting }} {{ home.intro.say }}</p>
      <p class="dash-note">{{ home.intro.note }}</p>
      <div class="home-intro-actions">
        <button type="button" class="dash-btn" @click="tour.start()">{{ copy().tour }} <span class="dash-arrow" aria-hidden="true">→</span></button>
        <RouterLink class="dash-link" to="/genel-durum">{{ copy().toOverview }}</RouterLink>
      </div>
    </div>
  </section>

  <section class="home-flow dash-scene dash-rise" style="--rise-delay: 140ms" aria-labelledby="flow-title">
    <h2 id="flow-title">{{ copy().flow }}</h2>
    <ol>
      <li v-for="(step, index) in home.flow" :key="step.title" :style="{ '--rise-delay': `${220 + index * 90}ms` }">
        <span class="home-flow-n" aria-hidden="true">{{ index + 1 }}</span>
        <strong>{{ step.title }}</strong>
        <span>{{ step.text }}</span>
      </li>
    </ol>
  </section>

  <section class="home-block dash-rise" style="--rise-delay: 220ms" aria-labelledby="screens-title">
    <div class="dash-section-head"><h2 id="screens-title">{{ copy().screens }}</h2></div>
    <div class="home-screens">
      <RouterLink v-for="(screen, index) in home.screens" :key="screen.to" class="home-screen dash-rise" :style="{ '--rise-delay': `${300 + index * 70}ms` }" :to="screen.to">
        <strong>{{ screen.title }} <span class="dash-arrow" aria-hidden="true">→</span></strong>
        <span>{{ screen.shows }}</span>
        <small>{{ screen.when }}</small>
      </RouterLink>
    </div>
  </section>

  <div class="home-columns">
    <section class="home-block dash-rise" style="--rise-delay: 300ms" aria-labelledby="terms-title">
      <div class="dash-section-head"><h2 id="terms-title">{{ copy().terms }}</h2></div>
      <dl class="home-terms">
        <div v-for="item in home.terms" :key="item.term"><dt>{{ item.term }}</dt><dd>{{ item.text }}</dd></div>
      </dl>
    </section>
    <section class="home-block dash-rise" style="--rise-delay: 360ms" aria-labelledby="notes-title">
      <div class="dash-section-head"><h2 id="notes-title">{{ copy().notes }}</h2></div>
      <ul class="home-notes">
        <li v-for="note in home.notes" :key="note">{{ note }}</li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.home-intro { display: flex; flex-wrap: wrap; align-items: center; gap: 28px; padding: 30px 32px; border: 1px solid var(--color-line); border-radius: 18px; background: var(--color-card); }
.home-intro-text { display: flex; flex: 1 1 380px; flex-direction: column; gap: 12px; min-width: 0; }
.home-intro-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 18px; margin-top: 6px; }
.home-flow { display: grid; gap: 20px; padding: 26px 28px; border-radius: 18px; background: var(--color-scene); color: var(--color-band-ink); }
.home-flow h2 { margin: 0; font-size: 15px; font-weight: 650; }
.home-flow ol { position: relative; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 20px; margin: 0; padding: 0; list-style: none; }
.home-flow ol::before { content: ""; position: absolute; top: 15px; left: 15px; right: 15px; height: 2px; background: var(--color-band-line); transform-origin: left; animation: home-line 1.2s cubic-bezier(.2, .7, .2, 1) backwards; animation-delay: 240ms; }
.home-flow li { position: relative; display: grid; gap: 6px; align-content: start; animation: dash-rise 460ms cubic-bezier(.2, .7, .2, 1) backwards; animation-delay: var(--rise-delay); }
.home-flow-n { display: grid; width: 32px; height: 32px; place-items: center; margin-bottom: 8px; border: 2px solid var(--color-pulse); border-radius: 50%; background: var(--color-scene); color: var(--color-band-ink); font-size: 14px; font-weight: 700; }
.home-flow li:last-child .home-flow-n { border-color: #f0b27a; }
.home-flow strong { font-size: 15px; font-weight: 650; }
.home-flow li > span:last-child { color: var(--color-band-muted); font-size: 14px; line-height: 1.5; }
.home-block { display: flex; flex-direction: column; gap: 16px; }
.home-screens { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 250px), 1fr)); gap: 14px; }
.home-screen { display: flex; flex-direction: column; gap: 8px; padding: 20px; border-radius: 14px; background: var(--color-surface-alt); color: var(--color-ink); text-decoration: none; transition: background-color 170ms ease; }
@media (hover: hover) { .home-screen:hover { background: var(--color-control-hover); } }
.home-screen strong { color: var(--color-heading); font-size: 17px; font-weight: 700; }
.home-screen span { font-size: 14px; line-height: 1.5; }
.home-screen small { color: var(--color-muted); font-size: 13px; line-height: 1.5; }
@media (hover: hover) { .home-screen:hover .dash-arrow { transform: translateX(4px); } }
.home-columns { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); gap: 28px; align-items: start; }
.home-terms { display: grid; gap: 0; margin: 0; border-top: 1px solid var(--color-line); }
.home-terms div { display: grid; grid-template-columns: 130px minmax(0, 1fr); gap: 16px; padding: 12px 4px; border-bottom: 1px solid var(--color-line); }
.home-terms dt { color: var(--color-heading); font-size: 14px; font-weight: 650; }
.home-terms dd { margin: 0; color: var(--color-ink); font-size: 14px; font-weight: 400; line-height: 1.5; }
.home-notes { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
.home-notes li { padding: 12px 14px; border-radius: 10px; background: var(--color-surface-alt); color: var(--color-ink); font-size: 14px; line-height: 1.5; }
@keyframes home-line { from { transform: scaleX(0); } }
@media (max-width: 900px) {
  .home-flow ol { grid-template-columns: 1fr; }
  .home-flow ol::before { top: 15px; bottom: 15px; left: 15px; right: auto; width: 2px; height: auto; }
  .home-flow li { grid-template-columns: 32px minmax(0, 1fr); column-gap: 14px; }
  .home-flow-n { grid-row: span 2; margin-bottom: 0; }
  .home-columns { grid-template-columns: 1fr; }
  .home-terms div { grid-template-columns: 1fr; gap: 4px; }
}
@media (max-width: 560px) { .home-intro { padding: 20px; gap: 16px; } }
</style>
