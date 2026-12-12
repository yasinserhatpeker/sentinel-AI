import { ref } from "vue";

/**
 * The sentence a page opens with (spec dashboard-landing-language AC1). A page sets it once it knows the
 * state; the layout shows it in place of the page name and clears it on every route change.
 * A part marked `off` is a name outside its normal and is drawn in the brand orange.
 */
export interface HeadPart { text: string; off?: boolean }
export interface HeadSentence { parts: HeadPart[]; line?: string }

export const pageHead = ref<HeadSentence | null>(null);

export function setPageHead(sentence: HeadSentence | null) {
  pageHead.value = sentence;
}
