<script setup lang="ts">
import DriftShapes from "./DriftShapes.vue";
import OwlMark from "../shared/OwlMark.vue";
import { useWorkspaceStore } from "../../stores/workspace";
import { usageLabel } from "../../workspace/plan";

const workspace = useWorkspaceStore();
const steps = [
  { title: "Anahtar oluşturun", text: "Kurulum sayfasından çalışma alanınıza ait bir anahtar alın." },
  { title: "Collector'a ekleyin", text: "Hazır exporter ayarını OpenTelemetry Collector'ınıza yapıştırın." },
  { title: "İlk ölçümü bekleyin", text: "Servisleriniz birkaç dakika içinde burada görünür. Sentinel onları izlemeye başlar." },
];
</script>

<template>
  <section class="first-steps dash-scene dash-rise" style="--rise-delay: 60ms" aria-labelledby="first-steps-title">
    <DriftShapes tone="dark" />
    <div class="first-steps-head">
      <OwlMark :size="84" />
      <div>
        <h2 id="first-steps-title" class="first-steps-say">Hoş geldiniz. Servislerinizi bağladığınızda izlemeye başlıyorum.</h2>
        <p class="first-steps-note">{{ workspace.current?.name }} çalışma alanı hazır. Planınız {{ workspace.current ? usageLabel(workspace.current) : "" }} kullanımına izin veriyor.</p>
      </div>
    </div>
    <ol>
      <li v-for="(step, index) in steps" :key="step.title" :style="{ '--rise-delay': `${160 + index * 90}ms` }">
        <span class="first-steps-n" aria-hidden="true">{{ index + 1 }}</span>
        <strong>{{ step.title }}</strong>
        <span>{{ step.text }}</span>
      </li>
    </ol>
    <RouterLink class="dash-btn first-steps-cta" to="/kurulum">Kuruluma başla <span class="dash-arrow" aria-hidden="true">→</span></RouterLink>
  </section>
</template>

<style scoped>
.first-steps { display: grid; gap: 26px; padding: 30px 32px; border-radius: 18px; background: var(--color-scene); color: var(--color-band-ink); }
.first-steps-head { display: flex; flex-wrap: wrap; align-items: center; gap: 24px; }
.first-steps-head > div { display: grid; flex: 1 1 360px; gap: 8px; min-width: 0; }
.first-steps-say { margin: 0; color: var(--color-band-ink); font-family: var(--font-serif); font-size: clamp(22px, 2.3vw, 28px); font-weight: 500; line-height: 1.3; }
.first-steps-note { margin: 0; color: var(--color-band-muted); font-size: 15px; line-height: 1.55; }
.first-steps ol { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px; margin: 0; padding: 0; list-style: none; }
.first-steps li { display: grid; gap: 6px; align-content: start; animation: dash-rise 460ms cubic-bezier(.2, .7, .2, 1) backwards; animation-delay: var(--rise-delay); }
.first-steps-n { display: grid; width: 32px; height: 32px; place-items: center; margin-bottom: 8px; border: 2px solid var(--color-pulse); border-radius: 50%; font-size: 14px; font-weight: 700; }
.first-steps strong { font-size: 15px; font-weight: 650; }
.first-steps li > span:last-child { color: var(--color-band-muted); font-size: 14px; line-height: 1.5; }
.first-steps-cta { justify-self: start; }
@media (max-width: 900px) { .first-steps ol { grid-template-columns: 1fr; } }
</style>
