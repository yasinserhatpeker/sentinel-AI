import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { initialiseCsrf, login, logout, refresh, type AuthSession } from "../auth";
import { TelemetryApiError } from "../telemetry/types";

/**
 * The access token lives only in this in-memory store. The rotating refresh token is
 * an HttpOnly cookie, so a reload restores the session through `restore()`.
 */
export const useSessionStore = defineStore("session", () => {
  const token = ref("");
  const username = ref("");
  const role = ref<AuthSession["user"]["role"] | "">("");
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
    apply(await login(identifier, password));
  }

  async function signOut() {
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

  return { token, username, role, isAuthenticated, restore, signIn, signOut, withFreshAccess };
});
