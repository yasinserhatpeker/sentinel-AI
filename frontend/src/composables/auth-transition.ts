import { defineCopy } from "../i18n";
import type { AuthTransition } from "../stores/session";

/**
 * Sign-in and sign-out are the user's own action: their screen shows at once and stays
 * for a deliberate two seconds, so the change of page never feels abrupt. A restore on
 * reload waits briefly, so a fast restore never flashes, and stays only long enough to read.
 */
export const RESTORE_DELAY_MS = 150;
export const AUTH_MIN_VISIBLE_MS = 2000;
export const RESTORE_MIN_VISIBLE_MS = 600;

export function minVisible(step: Exclude<AuthTransition, null>): number {
  return step === "restoring" ? RESTORE_MIN_VISIBLE_MS : AUTH_MIN_VISIBLE_MS;
}

export function showDelay(step: Exclude<AuthTransition, null>): number {
  return step === "restoring" ? RESTORE_DELAY_MS : 0;
}

const labels = defineCopy<Record<Exclude<AuthTransition, null>, string>>({
  tr: { "signing-in": "Giriş yapılıyor…", "signing-out": "Çıkış yapılıyor…", restoring: "Oturum açılıyor…" },
  en: { "signing-in": "Signing in…", "signing-out": "Signing out…", restoring: "Restoring your session…" },
});

export const transitionLabel = (step: Exclude<AuthTransition, null>): string => labels()[step];

/** How long a visible screen waits before hiding; a failed sign-in hides at once. */
export function hideDelay(step: Exclude<AuthTransition, null>, shownAt: number, now: number, failedSignIn: boolean): number {
  return failedSignIn ? 0 : Math.max(0, minVisible(step) - (now - shownAt));
}
