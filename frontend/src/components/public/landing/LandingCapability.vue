<script setup lang="ts">
/** One capability: a tinted half with a real product view and a text half. Static, no scroll effects. */
const props = defineProps<{ index: number; title: string; body: string; image: string; alt: string; width: number; height: number; reverse?: boolean }>();
</script>

<template>
  <article class="landing-capability grid overflow-hidden rounded-3xl border border-line bg-card lg:grid-cols-2" :aria-labelledby="`capability-${props.index}`">
    <div class="landing-capability-shot flex items-center justify-center p-6 sm:p-10" :class="[`landing-tint-${props.index}`, { 'lg:order-2': props.reverse }]">
      <img :src="props.image" :alt="props.alt" :width="props.width" :height="props.height" class="block h-auto w-full max-w-[560px] rounded-xl border border-line shadow-[0_24px_48px_-24px_rgba(10,20,35,.35)]" loading="lazy" decoding="async" />
    </div>
    <div class="flex flex-col justify-center p-8 sm:p-12 lg:p-16">
      <h3 :id="`capability-${props.index}`" class="text-[clamp(26px,2.6vw,36px)] leading-[1.1] font-normal tracking-[-.035em] text-heading">{{ props.title }}</h3>
      <p class="mt-5 max-w-[480px] text-base leading-[1.7] text-muted">{{ props.body }}</p>
    </div>
  </article>
</template>
