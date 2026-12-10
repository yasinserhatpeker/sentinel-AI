import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { initialiseCsrf, login, logout, refresh, signup, type AuthSession, type SignupPayload } from "../api/auth";
import { TelemetryApiError } from "../telemetry/types";

export type AuthTransition = "signing-in" | "signing-out" | "restoring" | null;

/**
 * The access token lives only in this in-memory store. The rotating refresh token is
 * an HttpOnly cookie, so a reload restores the session through `restore()`.
 */
export const useSessionStore = defineStore("session", () => {
  const token = ref("");
  const username = ref("");
  const role = ref<AuthSession["user"]["role"] | "">("");
  /** Which auth step the full-screen transition shows; null when none is running. */
  const transition = ref<AuthTransition>(null);
  let restoring: Promise<boolean> | null = null;

  const isAuthenticated = computed(() => Boolean(token.value));

  function apply(session: AuthSession) {
    token.value = session.access;
    username.value = session.user.username;
    role.value = session.user.role;
  }

  function clear() {
    token.value = "";
    username.value = "";
    role.value = "";
  }

  /** Shows the restore screen while a dashboard page waits for `restore()`. */
  function beginRestore() {
    if (!token.value && !transition.value) transition.value = "restoring";
  }

  function restore(): Promise<boolean> {
    if (token.value) return Promise.resolve(true);
    restoring ??= (async () => {
      try {
        await initialiseCsrf();
        apply(await refresh());
        return true;
      } catch {
        clear();
        return false;
      } finally {
        restoring = null;
      }
    })();
    return restoring;
  }

  async function signIn(identifier: string, password: string) {
    transition.value = "signing-in";
    try {
      apply(await login(identifier, password));
    } catch (error) {
      transition.value = null;
      throw error;
    }
  }

  /** Creates the account and its free workspace, then continues signed in. */
  async function signUp(payload: SignupPayload) {
    transition.value = "signing-in";
    try {
      apply(await signup(payload));
    } catch (error) {
      transition.value = null;
      throw error;
    }
  }

  async function signOut() {
    transition.value = "signing-out";
    try {
      await logout();
    } finally {
      clear();
    }
  }

  async function withFreshAccess<T>(operation: (accessToken: string) => Promise<T>): Promise<T> {
    try {
      return await operation(token.value);
    } catch (error) {
      if (!(error instanceof TelemetryApiError) || error.status !== 401) throw error;
      try {
        apply(await refresh());
      } catch {
        clear();
        throw error;
      }
      return operation(token.value);
    }
  }

  /** Ends the transition once navigation has reached the page it was waiting for. */
  function settleTransition(onDashboard: boolean) {
    const step = transition.value;
    if (!step) return;
    if (step === "signing-out" ? !onDashboard : onDashboard || step === "restoring") transition.value = null;
  }

  return { token, username, role, transition, isAuthenticated, beginRestore, restore, signIn, signUp, signOut, settleTransition, withFreshAccess };
});
