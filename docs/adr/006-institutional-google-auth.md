# ADR 006: institutional Google sign-in with HRMIS eligibility

Accepted 2026-12-09 following the owner's request. Existing password login remains available.

Implement a server-side Google OpenID Connect authorization-code flow with S256 PKCE, random state, nonce and a browser-bound HttpOnly SameSite=Lax transaction cookie. MySQL stores short-lived single-use login transactions; callbacks atomically consume them before contacting Google. Verify Google's RS256 signature, issuer, audience, expiry, nonce, verified email and Workspace hosted-domain claim. Use existing httpx, PyJWT and cryptography; add no runtime dependency or container.

Only an exact institutional email match in the configured HRMIS sources grants access. HRMIS errors fail closed. Verify eligibility at every Google login. Preserve existing roles and disabled-account restrictions; new eligible users become Authors with an unguessable password. Link the stable Google subject to a unique local user, rejecting conflicting identities. Do not store Google access/refresh tokens, HRMIS response bodies or API secrets. Audit successful login/link/provision actions without copying external records.

Read Google and HRMIS settings only on the server. Hide the provider unless complete configuration is present. Use the explicit Workspace domain when configured, otherwise the existing bootstrap administrator's non-public institutional domain. Callback errors use a fixed allowlist of safe UI messages. Prevent callback query strings from appearing in server access logs. Maintain exact-origin checks for mutations and existing session revocation. Production callback and upstream endpoints require HTTPS; local callback HTTP is allowed only for localhost development.

The HRMIS getOne contract was confirmed over HTTPS: POST JSON email with Bearer authorization, numeric status=200, exactly matching data.EmailAddress and explicit active data.isActive. A status=404 response denies membership. Do not fetch bulk employee or department lists for login. Responses are size bounded; errors fail closed and domain alone never establishes membership. Configuration and live-login limits are recorded in operations/validation documentation. OAuth is tested using signed test ID tokens and mocked upstreams against real MySQL; a real consent/login still requires the owner's institutional account.

References: https://developers.google.com/identity/openid-connect/openid-connect and https://developers.google.com/identity/protocols/oauth2/web-server .
