# Validating Entra ID access tokens in an API

Read this when writing or reviewing the code that accepts bearer tokens.

## What a valid v2 access token for your API looks like

| Claim | Expected value |
|---|---|
| `iss` | `https://login.microsoftonline.com/<tid>/v2.0` |
| `aud` | Your API's client ID (GUID). v1 tokens carry `api://<id>` instead |
| `tid` | Your tenant, or a tenant on your allow-list (multi-tenant APIs) |
| `exp`, `nbf` | Current time inside the window (allow about 5 minutes of clock skew) |
| `scp` | Space-separated delegated scopes, e.g. `Orders.Read` (user tokens) |
| `roles` | Array of app roles, e.g. `["Orders.Process"]` (app tokens, or user role assignments) |
| `oid` | Object ID of the user or service principal: the stable subject key |
| `azp` | Client ID of the calling app (useful to allow-list callers) |
| `ver` | `2.0` |

If `ver` is `1.0` and `iss` is `https://sts.windows.net/<tid>/`, the API's manifest still has
`requestedAccessTokenVersion` null or 1. Fix the manifest rather than accepting both
issuers unless old clients force it.

## Keys

- Metadata: `https://login.microsoftonline.com/<tid>/v2.0/.well-known/openid-configuration`
- JWKS: the `jwks_uri` from that document (`https://login.microsoftonline.com/<tid>/discovery/v2.0/keys`).
- Cache keys, refresh on unknown `kid`, and never disable signature checks in any
  environment. Keys rotate without notice.

## Delegated vs application tokens

A token with `scp` comes from a user flow; a token with `roles` and no `scp` comes from client
credentials. Decide per endpoint which kinds are allowed. A common bug is an endpoint that
checks only `scp`, so app-only tokens without `scp` skip the check and fall through to
"allowed" in permissive code. Write the check as: allowed if (`scp` contains X) or (`roles`
contains Y); reject otherwise.

## Multi-tenant APIs

- Authority for clients: `organizations` or `common`.
- The issuer differs per tenant, so do not compare `iss` to a fixed string. Validate that
  `iss` equals `https://login.microsoftonline.com/{tid}/v2.0` with the token's own `tid`,
  and that `tid` is in your allow-list of onboarded customers.
- Without the allow-list, any Entra tenant in the world can obtain a token for your API once
  its admin consents.

## Libraries

| Stack | Default |
|---|---|
| ASP.NET Core | `Microsoft.Identity.Web`: `AddMicrosoftIdentityWebApi(builder.Configuration, "AzureAd")`, then `[RequiredScope]` / `[Authorize(Roles = "...")]` or policies |
| Node.js | `jose`: `createRemoteJWKSet(new URL(jwksUri))` + `jwtVerify(token, jwks, { issuer, audience })`, then check `scp`/`roles` yourself |
| Python (FastAPI, Flask) | `PyJWT` with `PyJWKClient(jwks_uri)`, `jwt.decode(token, key, algorithms=["RS256"], audience=..., issuer=...)` |
| Java Spring | `spring-cloud-azure-starter-active-directory` resource server, or Spring Security `oauth2ResourceServer().jwt()` with the issuer URI |
| Go | `github.com/coreos/go-oidc` verifier with `ClientID` set to the API client ID |

Node example:

```ts
import { createRemoteJWKSet, jwtVerify } from "jose";

const TENANT = process.env.ENTRA_TENANT_ID!;
const AUDIENCE = process.env.ENTRA_API_CLIENT_ID!;
const jwks = createRemoteJWKSet(new URL(`https://login.microsoftonline.com/${TENANT}/discovery/v2.0/keys`));

export async function authorize(header: string | undefined, need: { scope?: string; role?: string }) {
  if (!header?.startsWith("Bearer ")) throw new HttpError(401, "missing token");
  const { payload } = await jwtVerify(header.slice(7), jwks, {
    issuer: `https://login.microsoftonline.com/${TENANT}/v2.0`,
    audience: AUDIENCE,
    clockTolerance: 300,
  });
  const scopes = String(payload.scp ?? "").split(" ");
  const roles = (payload.roles as string[] | undefined) ?? [];
  const ok = (need.scope && scopes.includes(need.scope)) || (need.role && roles.includes(need.role));
  if (!ok) throw new HttpError(403, "insufficient scope or role");
  return { userId: `${payload.tid}:${payload.oid}`, appId: payload.azp };
}
```

## Negative test matrix

| Case | Expected |
|---|---|
| No `Authorization` header | 401 |
| Expired token | 401 |
| Token for Graph or another API (`aud` mismatch) | 401 |
| Token from an unlisted tenant | 401 |
| Valid token without the scope/role | 403 |
| ID token instead of access token | 401 (`aud` is the client app, not the API) |
| Valid token with the scope/role | 200 |
