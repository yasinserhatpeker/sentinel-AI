<script setup lang="ts">
import { defineCopy } from "../../i18n";
/**
 * Page skeletons (home, overview, analysis, service) and small part skeletons that sit
 * inside an existing panel (chart, lines, records, flow). `tone="dark"` is for the dark
 * Sentinel scenes.
 */
withDefaults(defineProps<{
  variant?: "home" | "overview" | "analysis" | "service" | "chart" | "lines" | "records" | "flow";
  lines?: number;
  tone?: "light" | "dark";
  label?: string;
}>(), { variant: "analysis", lines: 3, tone: "light", label: undefined });
const copy = defineCopy({ tr: { loading: "İçerik yükleniyor" }, en: { loading: "Loading content" } });
</script>

<template>
  <div class="loading-skeleton" :class="[`loading-skeleton--${variant}`, { 'loading-skeleton--dark': tone === 'dark' }]" role="status" aria-live="polite" aria-busy="true">
    <span class="sr-only">{{ label ?? copy().loading }}</span>

    <template v-if="variant === 'chart'">
      <i class="skeleton-chart" /><div class="skeleton-chart-values"><i /><i /><i /></div>
    </template>

    <template v-else-if="variant === 'lines'">
      <i v-for="index in lines" :key="index" class="skeleton-line" :class="{ 'skeleton-line--medium': index === lines && lines > 1 }" />
    </template>

    <template v-else-if="variant === 'records'">
      <div v-for="index in lines" :key="index" class="skeleton-record"><i class="skeleton-line skeleton-line--medium" /><i class="skeleton-line skeleton-line--short" /></div>
    </template>

    <template v-else-if="variant === 'flow'">
      <div class="skeleton-flow-head"><i class="skeleton-avatar" /><div><i class="skeleton-line skeleton-line--medium" /><i class="skeleton-line" /></div></div>
      <div v-for="index in lines" :key="index" class="skeleton-flow-step"><i class="skeleton-dot" /><div><i class="skeleton-line skeleton-line--short" /><i class="skeleton-line skeleton-line--medium" /></div></div>
    </template>

    <template v-else-if="variant === 'home'">
      <div v-for="index in 4" :key="index" class="skeleton-block skeleton-block--status"><i class="skeleton-line skeleton-line--short" /><i class="skeleton-value" /><i class="skeleton-line" /></div>
    </template>

    <template v-else-if="variant === 'overview'">
      <div class="skeleton-summary"><div v-for="index in 3" :key="index"><i class="skeleton-line skeleton-line--short" /><i class="skeleton-value" /><i class="skeleton-line skeleton-line--medium" /></div></div>
      <div class="skeleton-panel skeleton-panel--wide">
        <div class="skeleton-panel-heading"><i class="skeleton-line skeleton-line--medium" /><i class="skeleton-line skeleton-line--short" /></div>
        <div v-for="row in 3" :key="row" class="skeleton-service-row"><div class="skeleton-service-name"><i class="skeleton-line skeleton-line--medium" /><i class="skeleton-line skeleton-line--short" /></div><div v-for="group in 5" :key="group" class="skeleton-service-group"><i class="skeleton-line skeleton-line--short" /><i class="skeleton-line" /><i class="skeleton-line skeleton-line--medium" /></div></div>
      </div>
    </template>

    <template v-else-if="variant === 'service'">
      <div v-for="index in 4" :key="`metric-${index}`" class="skeleton-block skeleton-block--metric"><i class="skeleton-line skeleton-line--short" /><i class="skeleton-value" /><i class="skeleton-line skeleton-line--medium" /></div>
      <div v-for="index in 4" :key="`chart-${index}`" class="skeleton-panel"><div class="skeleton-panel-heading"><i class="skeleton-line skeleton-line--medium" /><i class="skeleton-line skeleton-line--short" /></div><i class="skeleton-chart" /><div class="skeleton-chart-values"><i /><i /><i /></div></div>
    </template>

    <template v-else>
      <div v-for="index in 2" :key="index" class="skeleton-panel"><div class="skeleton-panel-heading"><i class="skeleton-line skeleton-line--medium" /><i class="skeleton-line skeleton-line--short" /></div><div v-for="row in 4" :key="row" class="skeleton-record"><i class="skeleton-line skeleton-line--medium" /><i class="skeleton-line skeleton-line--short" /></div></div>
    </template>
  </div>
</template>
