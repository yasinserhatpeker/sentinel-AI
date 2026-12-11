/**
 * The invitation token from a `/katil#<token>` link, kept in memory only.
 *
 * The router takes it out of the address before anything else runs, so it never lands in a
 * `?next=` query, browser history, local storage or a server log. Sign-in and sign-up are
 * in-app navigations, so the token survives them and the join page reads it once.
 */
let pending = "";

export function stashInvitation(token: string): void {
  pending = token.trim().slice(0, 128);
}

export function hasPendingInvitation(): boolean {
  return pending !== "";
}

export function takePendingInvitation(): string {
  const token = pending;
  pending = "";
  return token;
}
