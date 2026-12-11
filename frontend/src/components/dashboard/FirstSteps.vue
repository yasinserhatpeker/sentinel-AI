<script setup lang="ts">
import { defineCopy } from "../../i18n";
import { useWorkspaceStore } from "../../stores/workspace";

const workspace = useWorkspaceStore();
const copy = defineCopy({
  tr: {
    steps: [
      { title: "Anahtar oluşturun", text: "Kurulum sayfasından projenize ait bir anahtar alın." },
      { title: "Servislerinizi bağlayın", text: "Size uyan yolu seçin ve hazır ayarı kopyalayın. Kodunuzu değiştirmeniz gerekmez." },
      { title: "Bağlantıyı kontrol edin", text: "Kurulum sayfası ilk ölçümü bekler ve servisiniz bağlandığında haber verir." },
    ],
    welcome: "Hoş geldiniz. Servislerinizi bağladığınızda izleme başlar.",
    ready: (name: string) => `${name} projesi hazır. İstediğiniz kadar servis bağlayabilirsiniz.`,
    start: "Kuruluma başla",
  },
  en: {
    steps: [
      { title: "Create a key", text: "Get a key for your project on the setup page." },
      { title: "Connect your services", text: "Choose the option that fits and copy the ready-made settings. No code changes needed." },
      { title: "Check the connection", text: "The setup page waits for the first measurement and tells you when your service is connected." },
    ],
    welcome: "Welcome. Watching starts as soon as you connect your services.",
    ready: (name: string) => `${name} is ready. Connect as many services as you like.`,
    start: "Start setup",
  },
});
</script>

<template>
  <section class="first-steps" aria-labelledby="first-steps-title">
    <div class="first-steps-head">
      <div>
        <h2 id="first-steps-title" class="first-steps-say">{{ copy().welcome }}</h2>
        <p class="first-steps-note">{{ copy().ready(workspace.current?.name ?? "") }}</p>
      </div>
    </div>
    <ol>
      <li v-for="(step, index) in copy().steps" :key="step.title">
        <span class="first-steps-n" aria-hidden="true">{{ index + 1 }}</span>
        <strong>{{ step.title }}</strong>
        <span>{{ step.text }}</span>
      </li>
    </ol>
    <RouterLink class="dash-btn first-steps-cta" to="/kurulum">{{ copy().start }}</RouterLink>
  </section>
</template>

<style scoped>
.first-steps { display: grid; gap: 18px; padding: 20px; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); }
.first-steps-head { display: flex; flex-wrap: wrap; align-items: center; gap: 24px; }
.first-steps-head > div { display: grid; flex: 1 1 360px; gap: 6px; min-width: 0; }
.first-steps-say { margin: 0; color: var(--color-heading); font-size: var(--text-lg); font-weight: 600; line-height: 1.3; }
.first-steps-note { margin: 0; color: var(--color-muted); font-size: var(--text-base); line-height: 1.55; }
.first-steps ol { display: grid; margin: 0; padding: 0; border-top: 1px solid var(--color-line); list-style: none; }
.first-steps li { display: grid; grid-template-columns: 24px minmax(0, 1fr); column-gap: 12px; row-gap: 2px; padding: 12px 0; border-bottom: 1px solid var(--color-line); }
.first-steps-n { display: grid; grid-row: span 2; width: 24px; height: 24px; place-items: center; border-radius: 50%; background: var(--tint-blue-bg); color: var(--tint-blue-ink); font-size: var(--text-xs); font-weight: 700; }
.first-steps strong { color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.first-steps li > span:last-child { color: var(--color-muted); font-size: var(--text-sm); line-height: 1.5; }
.first-steps-cta { justify-self: start; }
</style>
