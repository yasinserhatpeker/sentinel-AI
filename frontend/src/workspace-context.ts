/**
 * Request-wide workspace context, read by every API helper.
 *
 * `selected` is the project slug sent with every request. The API accepts any
 * project for the superuser and only the caller's own projects for members.
 */
const STORAGE_KEY = "sentinel-workspace";

function readStored(): string {
  try {
    return sessionStorage.getItem(STORAGE_KEY) ?? "";
  } catch {
    return "";
  }
}

let selected = readStored();
let environment = "local";

export function workspaceHeaders(): Record<string, string> {
  return selected ? { "X-Sentinel-Workspace": selected } : {};
}

export function selectedWorkspace(): string {
  return selected;
}

export function setSelectedWorkspace(slug: string): void {
  selected = slug;
  try {
    if (slug) sessionStorage.setItem(STORAGE_KEY, slug);
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Private browsing: the choice lasts until reload.
  }
}

/** The environment every dashboard query uses; `local` for the demo stack. */
export function activeEnvironment(): string {
  return environment;
}

export function setActiveEnvironment(value: string | null | undefined): void {
  environment = value || "local";
}
