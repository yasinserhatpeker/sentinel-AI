import { stashInvitation } from "../workspace/invitation";

/** Where a sign-in lands when no deep link was asked for. */
export const dashboardHome = "/genel-durum";

const dashboardPrefixes = ["/ana-sayfa", "/genel-durum", "/servisler", "/olaylar", "/deneyler", "/kurulum", "/ekip", "/gecmis", "/katil", "/anomaliler", "/rehber"];

/**
 * Accepts a post-login destination only when it is a same-origin dashboard path.
 * Anything else (absolute URLs, protocol-relative `//host`, public pages) is dropped.
 */
export function safeNextPath(value: unknown): string | null {
  if (typeof value !== "string" || !value.startsWith("/") || value.startsWith("//") || value.includes("\\")) return null;
  const path = value.split(/[?#]/, 1)[0] ?? "";
  return dashboardPrefixes.some((prefix) => path === prefix || path.startsWith(`${prefix}/`)) ? value : null;
}

export interface AccessTarget {
  fullPath: string;
  requiresAuth: boolean;
  redirectIfAuthenticated: boolean;
  next?: unknown;
}

/** Guard decision: `true` lets the navigation through, a string redirects. */
export function resolveAccess(target: AccessTarget, authenticated: boolean): true | string {
  if (target.requiresAuth && !authenticated) return `/login?${new URLSearchParams({ next: target.fullPath })}`;
  if (target.redirectIfAuthenticated && authenticated) return safeNextPath(target.next) ?? dashboardHome;
  return true;
}

/** Old /anomaliler links now open service detail; a decision id is resolved to its service there. */
export function anomaliesRedirect(query: Record<string, unknown>): { path: string; query: Record<string, string> } {
  const decision = typeof query.karar === "string" && /^[0-9a-f-]{36}$/i.test(query.karar) ? query.karar : null;
  const service = typeof query.servis === "string" && /^[a-z][a-z0-9_.-]{0,95}$/.test(query.servis) ? query.servis : null;
  if (service) return { path: `/servisler/${service}`, query: decision ? { karar: decision } : {} };
  return { path: "/servisler", query: decision ? { karar: decision } : {} };
}

/**
 * An invitation link `/katil#<token>`: keep the token in memory and continue to `/katil`
 * without it, so no later redirect can copy it into a `?next=` query or the history.
 */
export function invitationRedirect(to: { name?: unknown; hash: string }): { name: "join"; replace: true } | null {
  if (to.name !== "join" || to.hash.length <= 1) return null;
  stashInvitation(to.hash.slice(1));
  return { name: "join", replace: true };
}
