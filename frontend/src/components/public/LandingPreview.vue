<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";

const props = defineProps<{ locale: "tr" | "en" }>();
const host = ref<HTMLElement | null>(null);
const progress = ref(0);
const scenario = ref(0);
const stage = computed(() => Math.min(3, Math.floor(progress.value * 4)));
const stepProgress = computed(() => Math.max(0, Math.min(1, progress.value * 4 - stage.value)));
const scenarios = {
  tr: [
    { request: "POST", signal: "1000 ms", description: "POST isteği veritabanına gider. Yanıt 1000 milisaniyeye uzayınca Sentinel sapmayı fark eder. Ekip uyarıyı ve önce nereye bakacağını görür." },
    { request: "İŞ", signal: "120 iş", description: "Servis kuyruğa iş bırakır. Bekleyen iş sayısı 120'ye çıkınca Sentinel birikmeyi fark eder. Ekip uyarıyı ve önce nereye bakacağını görür." },
    { request: "GET", signal: "%18", description: "GET istekleri API'ye ulaşır. Sunucu hataları yüzde 18'e çıkınca Sentinel artışı fark eder. Ekip uyarıyı ve önce nereye bakacağını görür." },
    { request: "YÜK", signal: "%92 CPU", description: "Serviste işlem yükü artar. İşlemci kullanımı yüzde 92'ye çıkınca Sentinel değişimi fark eder. Ekip uyarıyı ve önce nereye bakacağını görür." },
  ],
  en: [
    { request: "POST", signal: "1000 ms", description: "A POST request reaches the database. When the response takes 1000 milliseconds, Sentinel notices the slowdown. The team sees the alert and what to check first." },
    { request: "JOB", signal: "120 jobs", description: "A service puts work on the queue. When the backlog reaches 120 jobs, Sentinel notices the buildup. The team sees the alert and what to check first." },
    { request: "GET", signal: "18%", description: "GET requests reach the API. When server errors rise to 18 percent, Sentinel notices the increase. The team sees the alert and what to check first." },
    { request: "RUN", signal: "92% CPU", description: "The service gets busier. When CPU usage reaches 92 percent, Sentinel notices the change. The team sees the alert and what to check first." },
  ],
} as const;
const current = computed(() => scenarios[props.locale][scenario.value]!);
const errorMark = computed(() => (props.locale === "tr" ? "HATA" : "ERROR"));
// One plain sentence under the scene says what is happening right now, using the
// same values the picture shows. Orange marks the sentences where something is wrong.
const narration = {
  tr: [
    ["Bir POST isteği veritabanına gidiyor.", "Yanıt süresi 1000 ms'ye çıktı. Bu, servisin her zamanki hızının çok üstünde.", "Sentinel sapmayı fark etti ve ilgili sinyalleri tek bir olayda topladı.", "Ekip uyarıyı ve önce nereye bakacağını görüyor."],
    ["Servis kuyruğa yeni işler bırakıyor.", "Bekleyen iş sayısı 120'ye çıktı. Kuyruk normalde birkaç saniyede boşalıyor.", "Sentinel birikmeyi fark etti ve ilgili sinyalleri tek bir olayda topladı.", "Ekip uyarıyı ve önce nereye bakacağını görüyor."],
    ["GET istekleri API'ye ulaşıyor.", "İsteklerin yüzde 18'i sunucu hatasıyla dönüyor.", "Sentinel hata artışını fark etti ve ilgili sinyalleri tek bir olayda topladı.", "Ekip uyarıyı ve önce nereye bakacağını görüyor."],
    ["Servis gelen işleri işliyor.", "İşlemci kullanımı yüzde 92'ye çıktı.", "Sentinel yükteki değişimi fark etti ve ilgili sinyalleri tek bir olayda topladı.", "Ekip uyarıyı ve önce nereye bakacağını görüyor."],
  ],
  en: [
    ["A POST request travels to the database.", "Response time climbed to 1000 ms, far above the service's usual speed.", "Sentinel noticed the slowdown and gathered the related signals into one incident.", "The team sees the alert and what to check first."],
    ["The service puts new work on the queue.", "The backlog grew to 120 jobs. The queue usually empties within seconds.", "Sentinel noticed the buildup and gathered the related signals into one incident.", "The team sees the alert and what to check first."],
    ["GET requests reach the API.", "18 percent of requests now fail with a server error.", "Sentinel noticed the error rise and gathered the related signals into one incident.", "The team sees the alert and what to check first."],
    ["The service is working through incoming jobs.", "CPU usage climbed to 92 percent.", "Sentinel noticed the extra load and gathered the related signals into one incident.", "The team sees the alert and what to check first."],
  ],
} as const;
const sentence = computed(() => narration[props.locale][scenario.value]?.[stage.value] ?? "");
const cycleMs = 13200;
let frame = 0;
let elapsed = 0;
let lastFrame = 0;
let visible = false;
let reduced = false;
let observer: IntersectionObserver | undefined;
let motionQuery: MediaQueryList | undefined;

function tick(now: number) {
  frame = 0;
  if (!visible || document.hidden || reduced) { lastFrame = 0; return; }
  if (lastFrame) {
    elapsed += Math.min(now - lastFrame, 100);
    if (elapsed >= cycleMs) { elapsed %= cycleMs; scenario.value = (scenario.value + 1) % scenarios.tr.length; }
  }
  lastFrame = now;
  progress.value = Math.min(.9999, elapsed / cycleMs);
  frame = requestAnimationFrame(tick);
}
function schedule() {
  if (frame) cancelAnimationFrame(frame);
  frame = 0;
  lastFrame = 0;
  if (reduced) progress.value = .875;
  else if (visible && !document.hidden) frame = requestAnimationFrame(tick);
}
function motionChanged(event: MediaQueryListEvent) {
  reduced = event.matches;
  if (!reduced) { elapsed = 0; scenario.value = 0; progress.value = 0; }
  schedule();
}
onMounted(() => {
  motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  reduced = motionQuery.matches;
  observer = new IntersectionObserver(([entry]) => { visible = entry?.isIntersecting ?? false; schedule(); }, { threshold: .05 });
  if (host.value) observer.observe(host.value);
  motionQuery.addEventListener("change", motionChanged);
  document.addEventListener("visibilitychange", schedule);
  schedule();
});
onUnmounted(() => {
  if (frame) cancelAnimationFrame(frame);
  observer?.disconnect();
  motionQuery?.removeEventListener("change", motionChanged);
  document.removeEventListener("visibilitychange", schedule);
});
</script>

<template>
  <div ref="host" class="story-root">
  <div class="story" role="img" :aria-label="current.description">
    <svg class="story-art" viewBox="0 0 720 400" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" :class="[`stage-${stage}`, `scenario-${scenario}`]">
      <defs>
        <linearGradient id="server-fill" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#ffffff"/><stop offset="1" stop-color="#e3ecf6"/></linearGradient>
        <linearGradient id="database-fill" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#4f7fb5"/><stop offset="1" stop-color="#24456e"/></linearGradient>
        <filter id="story-shadow" x="-50%" y="-50%" width="200%" height="200%"><feDropShadow dx="0" dy="9" stdDeviation="10" flood-color="#1c3555" flood-opacity=".14"/></filter>
        <marker id="story-arrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M1 1 7 4 1 7" fill="none" stroke="#8ea3bd" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></marker>
      </defs>

      <path d="M147 246 H211" fill="none" stroke="#b9c8da" stroke-width="3" stroke-linecap="round" marker-end="url(#story-arrow)"/>
      <path d="M316 246 H361" fill="none" stroke="#cbd7e5" stroke-width="3" stroke-linecap="round"/>
      <path d="M479 246 H542" fill="none" stroke="#cbd7e5" stroke-width="3" stroke-linecap="round"/>
      <path class="active-flow request-flow" d="M147 246 H211" fill="none" stroke="#2e4b6f" stroke-width="4" stroke-linecap="round"/>
      <path class="active-flow detection-flow" d="M316 246 H361" fill="none" stroke="#d4843d" stroke-width="4" stroke-linecap="round"/>
      <path class="active-flow team-flow" d="M479 246 H542" fill="none" stroke="#d4843d" stroke-width="4" stroke-linecap="round"/>

      <!-- Requesting service -->
      <g filter="url(#story-shadow)">
        <rect x="34" y="191" width="112" height="115" rx="18" fill="url(#server-fill)" stroke="#2b4a70" stroke-width="2.5"/>
        <rect x="49" y="208" width="82" height="25" rx="6" fill="#ffffff" stroke="#a9bcd3" stroke-width="1.6"/>
        <rect x="49" y="240" width="82" height="25" rx="6" fill="#ffffff" stroke="#a9bcd3" stroke-width="1.6"/>
        <rect x="49" y="272" width="82" height="18" rx="6" fill="#e6e9ed" stroke="#a9bcd3" stroke-width="1.6"/>
        <circle cx="62" cy="220" r="4" fill="#2b496d"/><circle cx="62" cy="252" r="4" fill="#2b496d"/>
        <path d="M75 220h40M75 252h31M57 281h43" stroke="#98a0a9" stroke-width="3" stroke-linecap="round"/>
      </g>

      <!-- A request or job visibly crosses from the service to the destination. -->
      <g class="request-packet" :style="{ transform: `translateX(${Math.round(stepProgress * 96)}px)` }">
        <rect x="139" y="165" width="73" height="38" rx="12" fill="#ffffff" stroke="#27466b" stroke-width="2.5" filter="url(#story-shadow)"/>
        <text x="175.5" y="190" text-anchor="middle" fill="#1f3a5c" font-size="18" font-family="Arial, sans-serif" font-weight="800">{{ current.request }}</text>
        <path d="m216 184 11 0m-4-5 5 5-5 5" stroke="#27466b" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
      </g>
      <g class="request-trail" :style="{ transform: `translateX(${Math.round(stepProgress * 72)}px)` }">
        <circle cx="148" cy="246" r="4" fill="#2e4b6f"/>
        <circle cx="134" cy="246" r="3" fill="#7c90a8"/>
        <circle cx="122" cy="246" r="2" fill="#aab6c5"/>
      </g>

      <!-- The destination changes with each new story: database, queue, API, CPU. -->
      <g v-if="scenario === 0" filter="url(#story-shadow)">
        <path d="M222 224v71c0 13 22 22 48 22s48-9 48-22v-71" fill="url(#database-fill)" stroke="#1f3a5c" stroke-width="2.5"/>
        <ellipse cx="270" cy="224" rx="48" ry="17" fill="#d8e6f4" stroke="#1f3a5c" stroke-width="2.5"/>
        <path d="M222 246c0 13 22 22 48 22s48-9 48-22M222 272c0 13 22 22 48 22s48-9 48-22" fill="none" stroke="#8fb3d9" stroke-width="2.5"/>
        <circle class="target-status" cx="270" cy="227" r="5" fill="#2b496d"/>
      </g>
      <g v-else-if="scenario === 1" filter="url(#story-shadow)">
        <rect x="222" y="216" width="96" height="101" rx="14" fill="#ffffff" stroke="#2b4a70" stroke-width="2.5"/>
        <path d="M238 236h64" stroke="#4a6a91" stroke-width="3" stroke-linecap="round"/>
        <rect x="238" y="250" width="64" height="15" rx="5" fill="#e6e9ed" stroke="#79838f" stroke-width="1.5"/>
        <rect x="238" y="272" width="64" height="15" rx="5" fill="#e6e9ed" stroke="#79838f" stroke-width="1.5"/>
        <rect class="fault-hint" x="238" y="294" width="64" height="15" rx="5" fill="#f7e4ca" stroke="#b87d45" stroke-width="1.5"/>
        <path d="M249 258h41M249 280h41M249 302h41" stroke="#7e8894" stroke-width="2" stroke-linecap="round"/>
        <circle class="target-status" cx="270" cy="225" r="5" fill="#2b496d"/>
      </g>
      <g v-else-if="scenario === 2" filter="url(#story-shadow)">
        <rect x="222" y="214" width="96" height="103" rx="14" fill="#ffffff" stroke="#2b4a70" stroke-width="2.5"/>
        <path d="M223 239h94" stroke="#c5d3e3" stroke-width="2"/>
        <circle class="fault-hint-dot" cx="238" cy="226" r="3" fill="#d88945"/><circle cx="250" cy="226" r="3" fill="#c5d3e3"/>
        <rect class="fault-hint" x="237" y="252" width="66" height="47" rx="8" fill="#f7e4ca" stroke="#b87d45" stroke-width="1.5"/>
        <text x="270" y="281" text-anchor="middle" class="fault-hint-text" fill="#9a4f29" font-size="24" font-family="Arial, sans-serif" font-weight="800">{{ errorMark }}</text>
        <circle class="target-status" cx="302" cy="226" r="5" fill="#2b496d"/>
      </g>
      <g v-else filter="url(#story-shadow)">
        <rect x="225" y="217" width="90" height="96" rx="14" fill="#ffffff" stroke="#2b4a70" stroke-width="2.5"/>
        <path d="M240 212v-10m20 10v-10m20 10v-10m20 10v-10M240 318v10m20-10v10m20-10v10m20-10v10M220 232h-10m10 22h-10m10 22h-10m10 22h-10M320 232h10m-10 22h10m-10 22h10m-10 22h10" stroke="#4a6a91" stroke-width="3" stroke-linecap="round"/>
        <path d="M240 275a30 30 0 0 1 60 0" fill="none" stroke="#d6e0ec" stroke-width="7" stroke-linecap="round"/>
        <path class="fault-hint-stroke" d="M240 275a30 30 0 0 1 52-20" fill="none" stroke="#d4843d" stroke-width="7" stroke-linecap="round"/>
        <path d="M270 275l19-23" stroke="#24456e" stroke-width="3" stroke-linecap="round"/>
        <circle cx="270" cy="275" r="5" fill="#24456e"/>
        <circle class="target-status" cx="270" cy="229" r="5" fill="#2b496d"/>
      </g>
      <g class="delay-indicator">
        <rect x="209" y="133" width="122" height="49" rx="14" fill="#fff2df" stroke="#c87732" stroke-width="2.5" filter="url(#story-shadow)"/>
        <circle cx="229" cy="158" r="6" fill="#d27931"/>
        <text x="275" y="165" text-anchor="middle" fill="#8d491d" font-size="19" font-family="Arial, sans-serif" font-weight="800">{{ current.signal }}</text>
        <path d="M269 182v17" stroke="#c87732" stroke-width="2.5"/>
      </g>
      <circle class="fault-ring" cx="270" cy="257" r="67" fill="none" stroke="#d5863c" stroke-width="3"/>
      <g class="detection-packet" :style="{ transform: `translateX(${Math.round(stepProgress * 43)}px)` }">
        <circle cx="321" cy="246" r="8" fill="#fff2df" stroke="#c87732" stroke-width="2.5"/>
        <path d="m319 242 4 4-4 4" fill="none" stroke="#a65c26" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      </g>

      <!-- Mascot visualizes the anomaly model. -->
      <g class="owl" filter="url(#story-shadow)">
        <path class="owl-wings" d="M385 222q-17-14-22 6 6 19 22 28M469 222q17-14 22 6-6 19-22 28" fill="#203c5e" stroke="#1f3a5c" stroke-width="2.5"/>
        <ellipse cx="427" cy="263" rx="48" ry="57" fill="#f6f9fc" stroke="#1f3a5c" stroke-width="3"/>
        <path d="M391 216 389 169l27 18M463 216l2-47-27 18" fill="#f6f9fc" stroke="#1f3a5c" stroke-width="3" stroke-linejoin="round"/>
        <circle cx="427" cy="211" r="45" fill="#f6f9fc" stroke="#1f3a5c" stroke-width="3"/>
        <ellipse cx="408" cy="213" rx="22" ry="25" fill="#2b4667"/><ellipse cx="447" cy="213" rx="22" ry="25" fill="#2b4667"/>
        <circle cx="410" cy="212" r="13" fill="#ffffff"/><circle cx="445" cy="212" r="13" fill="#ffffff"/>
        <circle class="owl-pupil" cx="413" cy="212" r="6" fill="#282d32"/><circle class="owl-pupil" cx="448" cy="212" r="6" fill="#282d32"/>
        <path d="m425 229 10 0-5 12Z" fill="#7f9cbf" stroke="#4a6a91" stroke-width="1.5"/>
        <path d="M408 315v13m39-13v13" stroke="#5d7a9e" stroke-width="8" stroke-linecap="round"/>
        <path class="owl-scan" d="M383 150q44-37 90 0" fill="none" stroke="#d98c43" stroke-width="3" stroke-linecap="round"/>
      </g>
      <g class="owl-alert">
        <circle cx="489" cy="166" r="16" fill="#fff2df" stroke="#c87732" stroke-width="2.5"/>
        <path d="M489 158v10m0 6v1" stroke="#b65d22" stroke-width="3" stroke-linecap="round"/>
      </g>

      <!-- Several related signals converge into one incident. -->
      <g class="incident-signals" fill="none" stroke="#5f86b3" stroke-width="2.5" stroke-linecap="round">
        <path d="M295 177 Q350 93 410 115"/><path d="M319 264 Q364 247 410 115"/><path d="M466 196 Q482 145 444 115"/>
      </g>
      <g class="incident-packets">
        <circle :cx="295 + stepProgress * 115" :cy="177 - stepProgress * 62" r="5" fill="#d88945"/>
        <circle :cx="319 + stepProgress * 91" :cy="264 - stepProgress * 149" r="5" fill="#2b496d"/>
        <circle :cx="466 - stepProgress * 22" :cy="196 - stepProgress * 81" r="5" fill="#d88945"/>
      </g>
      <g class="incident-badge" filter="url(#story-shadow)">
        <circle cx="427" cy="104" r="32" fill="#ffffff" stroke="#2b4a70" stroke-width="2.5"/>
        <path d="m413 100 13 12 16-17" fill="none" stroke="#2b4667" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="408" cy="91" r="4" fill="#d68e47"/><circle cx="445" cy="109" r="4" fill="#d68e47"/>
      </g>

      <!-- Team and the check to perform after the incident alert. -->
      <g class="team" filter="url(#story-shadow)">
        <circle cx="582" cy="216" r="20" fill="#9fb6d1" stroke="#2b4a70" stroke-width="2"/>
        <path d="M552 293q2-47 30-47t30 47v25h-60Z" fill="#e4ecf5" stroke="#2b4a70" stroke-width="2.5"/>
        <circle cx="643" cy="221" r="18" fill="#7f9cbf" stroke="#2b4a70" stroke-width="2"/>
        <path d="M618 298q2-46 25-46t25 46v20h-50Z" fill="#adb7c3" stroke="#2b4a70" stroke-width="2.5"/>
        <path d="M540 317h141" stroke="#4a6a91" stroke-width="3" stroke-linecap="round"/>
      </g>
      <g class="recommendation" filter="url(#story-shadow)">
        <rect x="553" y="100" width="118" height="79" rx="14" fill="#ffffff" stroke="#2b4a70" stroke-width="2.5"/>
        <circle cx="575" cy="124" r="8" fill="#2463a6"/>
        <path d="m572 124 2 2 4-5" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M591 124h58M573 150h75" stroke="#8c959f" stroke-width="4" stroke-linecap="round"/>
        <path d="m654 152 9 9 12-15" fill="none" stroke="#2b4c75" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      </g>
      <g class="alert-packet" :style="{ transform: `translateX(${Math.round(stepProgress * 64)}px)` }">
        <circle cx="486" cy="246" r="15" fill="#fff2df" stroke="#c87732" stroke-width="2.5"/>
        <path d="M486 237v11m0 5v1" stroke="#b65d22" stroke-width="3" stroke-linecap="round"/>
      </g>
    </svg>
  </div>
  <div class="story-caption" :class="{ 'is-alert': stage === 1 || stage === 2 }" aria-hidden="true">
    <Transition name="caption" mode="out-in"><p :key="`${scenario}-${stage}-${locale}`" class="story-sentence">{{ sentence }}</p></Transition>
    <span class="story-progress"><span v-for="index in 4" :key="index" :class="{ 'is-active': index - 1 === stage, 'is-done': index - 1 < stage }"></span></span>
  </div>
  </div>
</template>

<style scoped>
.story { width: 100%; min-width: 0; overflow: hidden; }
.story-root { min-width: 0; }
.story-caption { display: grid; justify-items: center; gap: 10px; width: min(100%, 470px); min-height: 104px; margin: 2px auto 0; padding: 18px 22px 14px; align-content: center; border: 1px solid color-mix(in srgb, var(--color-line) 70%, transparent); border-radius: 18px; background: color-mix(in srgb, var(--color-card) 72%, transparent); box-shadow: 0 18px 40px -22px rgba(23, 50, 77, .35), inset 0 1px 0 rgba(255, 255, 255, .6); -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px); text-align: center; transition: border-color .35s ease, box-shadow .35s ease; }
.story-sentence { margin: 0; color: var(--color-heading); font-family: var(--font-serif); font-size: 18px; line-height: 1.45; letter-spacing: -.01em; text-wrap: balance; }
.story-progress { display: inline-flex; gap: 6px; }
.story-progress span { width: 6px; height: 6px; border-radius: 999px; background: var(--color-line); transition: width .35s ease, background-color .35s ease; }
.story-progress span.is-done { background: color-mix(in srgb, var(--color-primary) 45%, transparent); }
.story-progress span.is-active { width: 22px; background: var(--color-primary); }
.story-caption.is-alert { border-color: color-mix(in srgb, var(--color-warn) 45%, transparent); box-shadow: 0 18px 40px -22px rgba(160, 90, 30, .45), inset 0 1px 0 rgba(255, 255, 255, .6); }
.story-caption.is-alert .story-progress span.is-active { background: var(--color-warn); }
.caption-enter-active, .caption-leave-active { transition: opacity .25s ease, transform .25s ease; }
.caption-enter-from { opacity: 0; transform: translateY(4px); }
.caption-leave-to { opacity: 0; transform: translateY(-4px); }
@media (prefers-reduced-motion: reduce) { .caption-enter-active, .caption-leave-active, .story-caption, .story-progress span { transition: none; } }
@media (max-width: 639px) { .story-caption { min-height: 118px; padding: 16px 16px 12px; } .story-sentence { font-size: 16px; } }
.story-art { display: block; width: 100%; height: auto; overflow: visible; }
.request-packet,.request-trail,.delay-indicator,.fault-ring,.detection-packet,.owl-alert,.incident-signals,.incident-packets,.incident-badge,.recommendation,.alert-packet { opacity: 0; transition: opacity .32s ease; }
.active-flow { opacity: 0; stroke-dasharray: 80; stroke-dashoffset: 80; }
.stage-0 .request-flow,.stage-1 .detection-flow,.stage-3 .team-flow { opacity: 1; animation: flow-draw .9s ease-out both; }
.stage-0 .request-packet,.stage-0 .request-trail { opacity: 1; }
.stage-1 .delay-indicator,.stage-1 .fault-ring,.stage-2 .delay-indicator,.stage-2 .fault-ring { opacity: 1; }
.stage-1 .detection-packet { opacity: 1; }
.stage-1 .delay-indicator { transform-origin: 270px 160px; animation: badge-pop .45s ease-out both; }
.target-status { transition: fill .3s ease; }
/* Orange marks the anomaly moment only: destinations stay blue until stage 1. */
.fault-hint { fill: #e6eef7; stroke: #9fb3cc; transition: fill .3s ease, stroke .3s ease; }
.fault-hint-dot { fill: #9fb3cc; transition: fill .3s ease; }
.fault-hint-text { fill: #4a6a91; transition: fill .3s ease; }
.fault-hint-stroke { stroke: #8fb3d9; transition: stroke .3s ease; }
.stage-1 .fault-hint,.stage-2 .fault-hint,.stage-3 .fault-hint { fill: #f7e4ca; stroke: #b87d45; }
.stage-1 .fault-hint-dot,.stage-2 .fault-hint-dot,.stage-3 .fault-hint-dot { fill: #d88945; }
.stage-1 .fault-hint-text,.stage-2 .fault-hint-text,.stage-3 .fault-hint-text { fill: #9a4f29; }
.stage-1 .fault-hint-stroke,.stage-2 .fault-hint-stroke,.stage-3 .fault-hint-stroke { stroke: #d4843d; }

.stage-1 .target-status,.stage-2 .target-status,.stage-3 .target-status { fill: #df8b3d; }
.stage-1 .owl-alert,.stage-2 .owl-alert { opacity: 1; animation: alert-pop 1s ease-in-out infinite; }
.owl-pupil,.owl-wings { transition: transform .4s ease; }
.stage-1 .owl-pupil,.stage-2 .owl-pupil { transform: translateX(-4px); }
.stage-1 .owl-wings,.stage-2 .owl-wings { transform-origin: 427px 235px; transform: scale(1.08); }
.stage-2 .incident-signals,.stage-2 .incident-packets,.stage-2 .incident-badge,.stage-3 .incident-badge { opacity: 1; }
.stage-2 .incident-signals path { stroke-dasharray: 260; animation: signal-draw 1.1s ease-out both; }
.stage-2 .incident-badge { transform-origin: 427px 104px; animation: badge-pop .55s 1.1s both; }
.stage-3 .recommendation,.stage-3 .alert-packet { opacity: 1; }
.recommendation { transform: translateY(-9px); transition: opacity .32s ease,transform .45s ease; }
.stage-3 .recommendation { transform: translateY(0); animation: recommendation-in .5s 1.2s both; }
.stage-3 .recommendation path:last-child { stroke-dasharray: 35; animation: check-draw .8s .3s ease-out both; }
.team { opacity: .38; transition: opacity .4s ease,transform .4s ease; }
.stage-3 .team { opacity: 1; transform: translateY(-6px); transition-delay: .5s; }
.owl { transform-origin: 427px 250px; animation: owl-breathe 2.8s ease-in-out infinite; }
.stage-1 .owl,.stage-2 .owl { transform: rotate(-5deg); }
.owl-scan { opacity: 0; transition: opacity .35s ease; }
.stage-1 .owl-scan,.stage-2 .owl-scan { opacity: 1; animation: scan-pulse 1.1s ease-in-out infinite; }
.fault-ring { transform-origin: 270px 257px; }
.stage-1 .fault-ring,.stage-2 .fault-ring { animation: fault-pulse 1.3s ease-out infinite; }
@keyframes owl-breathe { 50% { translate: 0 -4px; } }
@keyframes fault-pulse { 0% { scale: .8; opacity: .8; } 100% { scale: 1.25; opacity: 0; } }
@keyframes scan-pulse { 50% { opacity: .25; } }
@keyframes flow-draw { to { stroke-dashoffset: 0; } }
@keyframes badge-pop { 0% { scale: .7; opacity: 0; } 65% { scale: 1.08; opacity: 1; } 100% { scale: 1; opacity: 1; } }
@keyframes alert-pop { 50% { translate: 0 -5px; } }
@keyframes signal-draw { from { stroke-dashoffset: 260; } to { stroke-dashoffset: 0; } }
@keyframes check-draw { from { stroke-dashoffset: 35; } to { stroke-dashoffset: 0; } }
@keyframes recommendation-in { from { opacity: 0; transform: translateY(-9px) scale(.9); } to { opacity: 1; transform: translateY(0) scale(1); } }
@media (max-width: 639px) {
  /* Smaller scene on phones: server, database and owl fit together, and the camera
     moves only once, to bring the team into view. The top of the viewBox is empty
     until stage 1, so it is pulled up to close the gap under the hero buttons. */
  .story-root { margin-top: -44px; }
  .story-art { width: 132vw; max-width: none; transition: transform .7s ease; }
  .stage-3 { transform: translateX(-27%); }
}
@media (prefers-reduced-motion: reduce) { .owl,.owl-scan,.fault-ring,.owl-alert,.delay-indicator,.incident-badge,.incident-signals path,.recommendation,.recommendation path,.active-flow { animation: none !important; } * { transition: none !important; } }
</style>
