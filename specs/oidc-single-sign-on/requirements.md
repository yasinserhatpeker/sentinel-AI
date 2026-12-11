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

# Single sign-on with OpenID Connect

Item 3 of `enterprise-readiness`. The roadmap decisions apply:
- OIDC first (Microsoft Entra ID, Okta, Google Workspace); SAML only on a buyer's request.
- SSO is on the `enterprise` plan.
- JWT stays the API credential.
- Local sign-in stays.

## Problem

Today every person needs a SentinelAI password. A company wants its people to sign in
with the identity they already have. When someone leaves, the company switches them off
in one place, and SentinelAI should follow.

## Scope

**In (phase 1):**
- **Setup.** One OIDC identity provider per project, set up by the project owner on the
  Ayarlar page. The owner enters:
  - the issuer URL, the client ID and the client secret;
  - the role new people get;
  - optionally, a group-to-role mapping;
  - optionally, "require SSO for this project".
- **Sign-in.** The login page gets "Kurumsal giriş (SSO)". The person enters the
  project's short name, is sent to the provider, and comes back signed in to that project.
- **Flow.** Authorization Code with PKCE, with state and nonce. The ID token is checked
  (signature from the provider's JWKS, issuer, audience, expiry, nonce) on the server.
  SentinelAI then issues its usual session: refresh cookie plus short access token.
- **Provisioning.** The first sign-in creates the account and the membership
  (just-in-time).
  - With a group mapping, the role follows the provider's groups at each sign-in.
  - A person with no mapped group is refused when the owner chose "only mapped groups".
- **Linking.** Someone who already has a local account links it from Ayarlar while signed
  in. A sign-in never attaches itself to an existing account by email.
- **Shorter sessions.** An SSO session lasts at most 8 hours, then the person goes
  through the provider again. Someone switched off at the provider is out within a
  working day; removal from the project in SentinelAI applies at once, as today.
- **Require SSO.** Password sessions cannot open that project. The owner who turned it on
  keeps password access as a break-glass path.
- **Audit:** `sso.configured`, `sso.updated`, `sso.removed`, `sso.signed_in`,
  `sso.sign_in_refused` and `sso.linked`.

**Out:**
- SAML; SCIM provisioning and deprovisioning; email-domain discovery (later, with DNS
  verification); one provider shared by several projects; provider-side logout.
- Two-step verification for local sign-in (item 8, next).

**Existing behaviour preserved:** local sign-in, sign-up, refresh, sign-out, the
superuser, invitations and every role rule stay as they are. Projects without SSO see no
change.

## Acceptance criteria

- [ ] An owner of an enterprise project can save, update and remove an OIDC provider.
      Other roles and other plans are refused. The client secret is stored encrypted and
      never returned → `auto:test`
- [ ] Saving checks the issuer: HTTPS only, discovery document reachable, no private or
      loopback address (unless `SENTINEL_SSO_ALLOW_PRIVATE_ISSUER=true` for local
      testing) → `auto:test`
- [ ] The sign-in round trip sets the session only when state, PKCE, nonce, signature,
      issuer, audience and expiry all hold. Each failure redirects to the login page with
      a code and writes `sso.sign_in_refused` → `auto:test`
- [ ] First sign-in creates the account and membership with the default or mapped role;
      later sign-ins update the role from groups. "Only mapped groups" refuses others →
      `auto:test`
- [ ] A sign-in whose email matches an existing local account is refused with
      `sso_link_required`; linking from Ayarlar while signed in attaches it → `auto:test`
- [ ] SSO refresh tokens stop after 8 hours. With "require SSO", password sessions get
      404 on that project except the break-glass owner → `auto:test`
- [ ] Nothing from the provider is stored beyond the subject, the email and the time of
      the last sign-in. ID and access tokens are never stored or logged → `auto:test`
- [ ] Sign-in works with a real provider (a local Keycloak, and one hosted tenant if
      available) → `manual:ui`
- [ ] The login page and the Ayarlar section work in both themes and languages →
      `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/sentinel/models/identity.py` | New `IdentityProvider`, `ExternalIdentity` |
| `backend/sentinel/auth/oidc.py` | Discovery, PKCE, state, token exchange, ID token checks |
| `backend/sentinel/views/sso.py`, `views/auth.py`, `urls.py` | Start, callback, link, provider settings; SSO-aware refresh |
| `backend/sentinel/workspaces/resolution.py` | "Require SSO" check on the session's sign-in method |
| `backend/sentinel/auth/permissions.py`, `audit/` | `sso.manage` for owner; new audit actions |
| `backend/requirements.txt` | `PyJWT[crypto]` pinned explicitly (already installed through simplejwt) |
| `docs/security/data-inventory.md`, `docs/guides/sso.md` | New tables, secret and setup guide |
| `frontend/src/views/LoginView.vue`, `SettingsView.vue` | SSO button and form; Kurumsal giriş section |

## Open questions

1. **How a person finds their company at sign-in.** Recommendation: type the project's
   short name (for example `acme`). Email-domain discovery needs DNS verification, or a
   project could claim someone else's domain; it comes later.
2. **Role for new people.** Recommendation: `viewer` by default, changeable by the owner,
   with an optional group mapping. Google Workspace sends no groups in OIDC, so the
   default role matters there.
3. **"Require SSO".** Recommendation: offer it, with the owner who turns it on keeping
   password access as a break-glass path.
4. **Session length.** Recommendation: 8 hours for SSO sessions; local sessions stay
   at 1 day.
5. **Encryption key.** Recommendation: a separate `SENTINEL_SSO_KEY` for client secrets,
   so a leaked notification key does not open sign-in, and the other way round.
