# Company sign-in (SSO)

Spec `oidc-single-sign-on`. A project on the Enterprise plan can let its people sign in with
their company account through OpenID Connect (Microsoft Entra ID, Okta, Google Workspace,
Keycloak and others).

## Operator setup

1. Set `SENTINEL_SSO_KEY` in `.env` (a Fernet key; see `.env.example`). Without it SSO cannot
   be set up and existing providers refuse sign-in; password sign-in is unaffected.
2. `SENTINEL_PUBLIC_URL` must be the address people open the dashboard at. The redirect
   address is `<SENTINEL_PUBLIC_URL>/api/auth/v1/sso/callback/`.

## Project owner setup

1. At the identity provider, register a web application:
   - redirect URI: the address shown in Ayarlar → Kurumsal giriş;
   - grant: Authorization Code (PKCE is used);
   - scopes: `openid email profile`; add a groups claim if you want group-to-role mapping.
2. In Ayarlar → Kurumsal giriş, enter the issuer, client ID and client secret, choose the role
   for new people, and optionally map groups to roles.
3. Tell your team the project's short name; they choose "Kurumsal giriş (SSO)" on the login page.

Provider notes:
- **Entra ID:** issuer `https://login.microsoftonline.com/<tenant-id>/v2.0`. Groups arrive as
  object IDs unless the app is set to send names.
- **Okta:** issuer `https://<org>.okta.com` or a custom authorization server; add a `groups` claim.
- **Google Workspace:** issuer `https://accounts.google.com`; no groups are sent, so the role for
  new people decides access.

## Behaviour

- The first sign-in creates the account and membership. With mappings, the role follows the
  groups at every sign-in; an owner is never changed by a mapping.
- A sign-in never attaches itself to an existing account by email. People who already have a
  password account link it from Ayarlar while signed in.
- An SSO session lasts at most 8 hours. Removing the provider ends SSO sessions at their next
  refresh (within 10 minutes).
- "Require SSO" closes the project to password sessions; the owner who turned it on keeps
  password access for emergencies.

## Stored data

Only the provider settings (secret encrypted) and, per person, the provider's subject, the
email at sign-in and the last sign-in time. ID and access tokens are checked and dropped.

## Testing with a local Keycloak

Set `SENTINEL_SSO_ALLOW_PRIVATE_ISSUER=true`, run Keycloak over HTTPS, create a realm and a
confidential client with the redirect URI above, and use
`https://<host>/realms/<realm>` as the issuer. Turn the setting off again afterwards.
