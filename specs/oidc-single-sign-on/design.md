---
slug: oidc-single-sign-on
title: Single sign-on with OpenID Connect
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-11 18:20
updated: 2026-12-11 19:30
branches: core-development
---

## Approach

1. **Provider setup.**
   - `PUT /api/workspaces/v1/sso/` (owner, enterprise plan) validates the issuer:
     - HTTPS;
     - the host resolves only to public addresses;
     - `/.well-known/openid-configuration` answers within 5 s;
     - its `issuer` equals the entered value;
     - it lists `authorization_endpoint`, `token_endpoint`, `jwks_uri` and `S256`.
   - The client secret is Fernet-encrypted with `SENTINEL_SSO_KEY`.
   - The discovery document is cached for 1 hour.
2. **Start.**
   - `GET /api/auth/v1/sso/<slug>/start/` creates `state`, `nonce` and a PKCE verifier.
   - They are kept server-side in the cache for 10 minutes, keyed by a random ID that
     also sits in a short `HttpOnly`, `SameSite=Lax` cookie scoped to the callback path.
   - Then it redirects to the provider with `scope=openid email profile` (plus `groups`
     when a mapping exists).
   - An unknown slug, or a project without SSO, redirects to the login page with
     `sso_unavailable`. The answer is the same for both, so project names cannot be probed.
3. **Callback.** `GET /api/auth/v1/sso/callback/`:
   - Checks the cookie and the cache entry (one use; deleted on read).
   - Checks that `state` matches.
   - Exchanges the code with the PKCE verifier and client secret over HTTPS, 5 s timeout.
   - Checks the ID token with PyJWT and the provider's JWKS:
     - algorithms RS256, ES256 and PS256 only;
     - `iss`, `aud` (and `azp` when present), `exp`, `iat` within 5 minutes, `nonce`.
   - Reads `sub`, `email` and `email_verified`, and `groups` when mapped.
   - The provider's tokens are then dropped.
4. **Account.**
   - Look up `ExternalIdentity(provider, sub)`.
   - If it is missing and no account uses the email, create the user (username and email
     set to the email, unusable password) and the identity.
   - If an account already uses the email, refuse with `sso_link_required`.
   - Membership: create it with the mapped or default role. A mapped role is updated on
     each sign-in; the last owner is never demoted by a mapping.
   - "Only mapped groups" with no match refuses with `sso_group_not_allowed`.
5. **Session.**
   - Issue the usual refresh cookie and access token, with the extra claims
     `auth_method: "sso"`, `sso_workspace: <id>` and `sso_expires: <sign-in + 8 h>`.
   - `RefreshView` carries the claims forward and refuses rotation after `sso_expires`
     (`session_expired`), so the person signs in again.
6. **Require SSO.**
   - `resolve_workspace` reads the access token's `auth_method`.
   - For a project with `require_sso`, a non-SSO session gets the same 404 as a
     non-member. The exceptions are the owner recorded as `break_glass_user` and the
     superuser.
7. **Linking.**
   - `POST /api/auth/v1/sso/link/` starts the same flow with a "link" flag and the signed-in
     user ID in the cache entry.
   - On callback, if `ExternalIdentity(provider, sub)` is free, it is attached to that user,
     and that user's membership gets the mapped role if they have no membership yet.
8. **Frontend.**
   - The login page gets a "Kurumsal giriş (SSO)" link that opens a field for the project's
     short name.
   - After the callback, the SPA lands on `/ana-sayfa` and refreshes the session as usual.
     Errors come back as `?sso_error=<code>`, shown in plain words.
   - Ayarlar gets a "Kurumsal giriş" section (owner only, enterprise plan). It shows the
     redirect URI to copy, the provider fields, the default role, the group mapping rows,
     "only mapped groups", "require SSO", and a "link my account" button.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour:
  - `IdentityProvider` belongs to one workspace (one per workspace) and is deleted with
    it.
  - `ExternalIdentity` belongs to one user and one provider; it is deleted with either.
  - It holds `subject`, `email_at_sign_in` and `last_sign_in_at` only.
- Migration required: yes. `IdentityProvider` and `ExternalIdentity` are new. Agents do
  not generate migration files.

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope:
  - SentinelAI JWT as today, with two added claims.
  - Provider settings: read and write by the owner (`sso.manage`), enterprise plan only.
    Other members see only whether SSO is on and whether it is required.
  - Start and callback are public, rate-limited per client address (30 per minute).
- Denial behaviour:
  - Every sign-in failure is a redirect to `/login?sso_error=<code>` with a fixed code.
    No provider error text reaches the page.
  - "Require SSO" uses 404 like a non-member.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: provider save, update and remove; sign-in (account, membership
  and role changes); link.
- Audit and safe logging decision:
  - Audit actions are `sso.configured`, `sso.updated`, `sso.removed`, `sso.signed_in`,
    `sso.sign_in_refused` and `sso.linked`.
  - Summaries hold the issuer host, the role, the refusal code and a username hash for
    refusals. They never hold tokens, codes, secrets, `sub` or groups.
  - Logs carry only the workspace, outcome code and correlation ID.

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry schema change; the only new egress is to the
  owner-configured identity provider, limited to public HTTPS hosts`

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback:
  - No retries; a failed sign-in is retried by the person.
  - The cache entry is one-use.
  - Rollback: remove the provider, which turns off "require SSO" with it.
  - Without `SENTINEL_SSO_KEY`, SSO cannot be configured (`sso_unavailable`) and
    existing providers refuse sign-in; local sign-in is unaffected.

## Probe findings

- `backend/sentinel/views/auth.py`: the refresh token is an `HttpOnly` cookie on
  `/api/auth/` and the access token is returned in the body. The callback can therefore
  set the cookie and redirect; the SPA's existing refresh call finishes the session.
- `backend/config/settings.py`: access tokens last 10 minutes and refresh tokens 1 day,
  rotated and blacklisted.
- PyJWT 2.15 and `cryptography` are already in the image: `PyJWKClient` covers JWKS, so no
  OIDC library is needed.
- Sign-up uses the email as the username, so an SSO account with the same email would
  collide. This is why linking is explicit.
- `workspaces/resolution.py` is the one place that decides project access, so the
  "require SSO" check goes there.

## Rejected alternatives

| Option | Why not |
|---|---|
| Authlib or mozilla-django-oidc | Extra dependency; PyJWT and urllib cover discovery, PKCE and ID token checks |
| Link accounts by matching email | A provider controlled by one project's owner could take over another person's account |
| Email-domain discovery now | Without DNS verification a project could claim a domain it does not own |
| Store the provider's refresh token to re-check the person | Keeps a long-lived credential; an 8-hour SSO session gives the same bound |
| Implicit flow or tokens in the URL | Tokens in browser history; Authorization Code with PKCE is the current practice |

## API and data contract

- `GET /api/workspaces/v1/sso/`:
  - the owner gets `{enabled, issuer, client_id, has_secret, default_role, group_claim,
    group_roles: [{group, role}], only_mapped_groups, require_sso, redirect_uri}`;
  - other members get `{enabled, require_sso}`.
- `PUT /api/workspaces/v1/sso/`: the same fields, plus `client_secret` (write-only;
  omitted means unchanged).
- `DELETE /api/workspaces/v1/sso/`.
- `GET /api/auth/v1/sso/<slug>/start/` → 302. `GET /api/auth/v1/sso/callback/` → 302.
- `POST /api/auth/v1/sso/link/` (signed in) → `{redirect}`.
- Limits: up to 50 group mappings; group names up to 256 characters.
- Error codes:
  - `sso_unavailable`, `sso_state_invalid`, `sso_token_invalid`, `sso_email_missing`
  - `sso_link_required`, `sso_group_not_allowed`, `sso_issuer_invalid`,
    `sso_plan_required`, `sso_provider_error`
- Compatibility: additive. Tokens without the new claims behave as local sessions.

## Impact analysis

- Changed: refresh rotation (claims carried forward and the 8-hour bound) and workspace
  resolution (the require-SSO check). There are new views, models and an Ayarlar section,
  and the login page gains a link.
- Possibly affected: auth and roles tests, and the data inventory test.
- Risk: sign-in is security-critical. It is mitigated by the server-side checks above,
  tests for each failure path, and a manual run against Keycloak.
- Recommendation: proceed after the open questions are answered.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-11 | OIDC Authorization Code with PKCE, verified with PyJWT; no new OIDC library | Smallest dependency surface; already installed |
| 2026-12-11 | Never link by email; explicit linking while signed in | Prevents takeover through a project-controlled provider |

## Rules consulted

- `CLAUDE.md`, `specs/README.md`
- `backend/.ai/` rules
- `specs/enterprise-readiness/` (OIDC first, enterprise plan, JWT stays the credential)
