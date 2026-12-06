<script setup lang="ts" generic="T extends string">
import { defineCopy, intlLocale } from "../../i18n";
import { computed, nextTick, onBeforeUnmount, ref, useId, watch } from "vue";

/**
 * Styled single-select dropdown (select-only combobox pattern) that replaces the native
 * select element so its open list matches the rest of the design in both themes.
 * Keyboard: Enter, Space or arrow keys open it. Arrows, Home, End and typed letters move.
 * Enter or Space picks, Escape or Tab closes. A visually hidden input keeps native
 * `required` form validation.
 */
const props = withDefaults(defineProps<{
  modelValue: T | "";
  options: Array<{ value: T; label: string; disabled?: boolean }>;
  labelledby: string;
  placeholder?: string;
  required?: boolean;
  size?: "md" | "lg";
}>(), { placeholder: undefined, required: false, size: "md" });
const copy = defineCopy({ tr: { choose: "Seçin" }, en: { choose: "Select" } });
const emit = defineEmits<{ "update:modelValue": [value: T] }>();

const id = useId();
const listId = `${id}-list`;
const open = ref(false);
const active = ref(-1);
const root = ref<HTMLElement | null>(null);
const trigger = ref<HTMLButtonElement | null>(null);
const list = ref<HTMLUListElement | null>(null);
const selectedIndex = computed(() => props.options.findIndex((option) => option.value === props.modelValue));
const selectedLabel = computed(() => props.options[selectedIndex.value]?.label ?? "");
let typed = "";
let typedTimer: number | undefined;

function enabledFrom(start: number, step: number): number {
  const count = props.options.length;
  for (let i = 0, index = start; i < count; i += 1, index = (index + step + count) % count) {
    if (!props.options[index]?.disabled) return index;
  }
  return -1;
}

async function show(at = selectedIndex.value >= 0 ? selectedIndex.value : enabledFrom(0, 1)) {
  open.value = true;
  active.value = at;
  await nextTick();
  list.value?.querySelector<HTMLElement>(`[data-index="${active.value}"]`)?.scrollIntoView({ block: "nearest" });
}
function hide(focus = true) {
  open.value = false;
  if (focus) trigger.value?.focus();
}
function pick(index: number) {
  const option = props.options[index];
  if (!option || option.disabled) return;
  emit("update:modelValue", option.value);
  hide();
}
function move(index: number) {
  if (index < 0) return;
  active.value = index;
  void nextTick(() => list.value?.querySelector<HTMLElement>(`[data-index="${index}"]`)?.scrollIntoView({ block: "nearest" }));
}
function typeahead(key: string) {
  window.clearTimeout(typedTimer);
  typed += key.toLocaleLowerCase(intlLocale());
  typedTimer = window.setTimeout(() => { typed = ""; }, 600);
  const start = open.value ? active.value + (typed.length === 1 ? 1 : 0) : selectedIndex.value + 1;
  const count = props.options.length;
  for (let i = 0; i < count; i += 1) {
    const index = (Math.max(0, start) + i) % count;
    const option = props.options[index]!;
    if (!option.disabled && option.label.toLocaleLowerCase(intlLocale()).startsWith(typed)) {
      if (open.value) move(index); else emit("update:modelValue", option.value);
      return;
    }
  }
}

function onKey(event: KeyboardEvent) {
  const { key } = event;
  if (!open.value) {
    if (["ArrowDown", "ArrowUp", "Enter", " "].includes(key)) { event.preventDefault(); void show(); }
    else if (key.length === 1 && /\S/.test(key)) typeahead(key);
    return;
  }
  if (key === "ArrowDown") { event.preventDefault(); move(enabledFrom((active.value + 1) % props.options.length, 1)); }
  else if (key === "ArrowUp") { event.preventDefault(); move(enabledFrom((active.value - 1 + props.options.length) % props.options.length, -1)); }
  else if (key === "Home") { event.preventDefault(); move(enabledFrom(0, 1)); }
  else if (key === "End") { event.preventDefault(); move(enabledFrom(props.options.length - 1, -1)); }
  else if (key === "Enter" || key === " ") { event.preventDefault(); pick(active.value); }
  else if (key === "Escape") { event.preventDefault(); hide(); }
  else if (key === "Tab") hide(false);
  else if (key.length === 1 && /\S/.test(key)) typeahead(key);
}

function outside(event: PointerEvent) {
  if (open.value && root.value && !root.value.contains(event.target as Node)) hide(false);
}
watch(open, (value) => {
  if (value) document.addEventListener("pointerdown", outside, true);
  else document.removeEventListener("pointerdown", outside, true);
});
onBeforeUnmount(() => { document.removeEventListener("pointerdown", outside, true); window.clearTimeout(typedTimer); });
</script>

<template>
  <div ref="root" class="select-menu" :class="[`is-${size}`, { 'is-open': open }]">
    <button
      :id="`${id}-trigger`" ref="trigger" type="button" class="select-trigger" role="combobox"
      aria-haspopup="listbox" :aria-expanded="open" :aria-controls="listId" :aria-labelledby="`${labelledby} ${id}-trigger`"
      :aria-activedescendant="open && active >= 0 ? `${id}-opt-${active}` : undefined" :aria-required="required || undefined"
      @click="open ? hide() : show()" @keydown="onKey"
    >
      <span :class="{ 'select-placeholder': !selectedLabel }">{{ selectedLabel || (placeholder ?? copy().choose) }}</span>
      <svg class="select-chevron" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" /></svg>
    </button>
    <input v-if="required" class="select-validator" tabindex="-1" aria-hidden="true" :value="modelValue" required @invalid="show()" />
    <Transition name="select-pop">
      <ul v-show="open" :id="listId" ref="list" class="select-list" role="listbox" :aria-labelledby="labelledby" tabindex="-1">
        <li
          v-for="(option, index) in options" :id="`${id}-opt-${index}`" :key="option.value" :data-index="index"
          role="option" :aria-selected="option.value === modelValue" :aria-disabled="option.disabled || undefined"
          :class="{ 'is-active': index === active, 'is-selected': option.value === modelValue, 'is-disabled': option.disabled }"
          @pointerenter="!option.disabled && (active = index)" @pointerdown.prevent @click="pick(index)"
        >
          <span>{{ option.label }}</span>
          <svg v-if="option.value === modelValue" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="m3.5 8.5 3 3 6-7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>
        </li>
      </ul>
    </Transition>
  </div>
</template>

<style scoped>
.select-menu { position: relative; width: 100%; min-width: 0; }
.select-trigger { display: flex; width: 100%; align-items: center; justify-content: space-between; gap: 10px; min-height: 42px; padding: 0 12px 0 14px; border: 1px solid var(--color-control-line); border-radius: 10px; background: var(--color-control); color: var(--color-ink); font: inherit; font-size: 14px; font-weight: 600; text-align: left; cursor: pointer; transition: border-color 160ms ease, box-shadow 160ms ease, background-color 160ms ease; }
.is-lg .select-trigger { min-height: 48px; font-size: 15px; font-weight: 500; }
.select-trigger:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.select-trigger:hover { background: var(--color-control-hover); }
.is-open .select-trigger { border-color: var(--color-heading); box-shadow: inset 0 0 0 1px var(--color-heading); }
.select-trigger > span { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.select-placeholder { color: var(--color-muted); font-weight: 500; }
.select-chevron { flex: none; color: var(--color-muted); transition: transform 200ms ease; }
.is-open .select-chevron { transform: rotate(180deg); }
.select-validator { position: absolute; bottom: 0; left: 50%; width: 1px; height: 1px; padding: 0; border: 0; opacity: 0; pointer-events: none; }
/* Same surface as the top bar's settings and account menus. */
.select-list { position: absolute; top: calc(100% + 8px); left: 0; right: 0; z-index: 60; display: grid; gap: 2px; max-height: 280px; margin: 0; padding: 6px; overflow-y: auto; list-style: none; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); box-shadow: 0 14px 30px rgba(22, 36, 53, .16); }
.select-list li { display: flex; align-items: center; justify-content: space-between; gap: 10px; min-height: 40px; padding: 0 10px; border-radius: 7px; color: var(--color-ink); font-size: 14px; font-weight: 600; cursor: pointer; }
.select-list li.is-active { background: var(--color-surface-alt); }
.select-list li.is-selected { color: var(--color-heading); font-weight: 700; }
.select-list li.is-disabled { color: var(--color-muted); cursor: default; }
.select-pop-enter-active { transition: opacity 180ms cubic-bezier(.2, .8, .2, 1), transform 180ms cubic-bezier(.2, .8, .2, 1); }
.select-pop-leave-active { transition: opacity 120ms ease, transform 120ms ease; }
.select-pop-enter-from, .select-pop-leave-to { opacity: 0; transform: translateY(-4px); }
@media (prefers-reduced-motion: reduce) { .select-pop-enter-active, .select-pop-leave-active, .select-chevron { transition: none; } }
</style>
