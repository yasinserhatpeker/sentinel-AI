export const dashboardHome = "/genel-durum";

const dashboardPrefixes = ["/genel-durum", "/servisler", "/olaylar", "/deneyler", "/anomaliler", "/rehber"];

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
