---
name: tls-certificates
description: Issues, renews and debugs TLS certificates - Let's Encrypt via certbot or other ACME clients (HTTP-01, DNS-01, wildcards), cert-manager Issuers and Certificates in Kubernetes, private CAs - and diagnoses handshake failures with openssl s_client, curl and a bundled expiry checker. Use when a certificate expired or is about to, browsers or clients report untrusted or mismatched certificates, renewal silently stopped, cert-manager is stuck pending, a wildcard is needed, or certificate lifetimes are shrinking and automation must keep up.
license: MIT
---

# TLS certificates

Done well means: issuance and renewal are fully automated, the server sends the leaf
plus intermediates (never the root), every name clients use is in the SANs, the process
serving TLS reloads after renewal, and an independent check alerts before expiry.

Public certificate lifetimes are shrinking. Under the CA/Browser Forum schedule the
maximum is 200 days from March 2026 and falls further in 2027 and 2029. Let's Encrypt
has announced moving its default from 90 days to 64 days (February 2027) and 45 days
(February 2028), with shorter opt-in profiles already available. Treat any manual or
calendar-driven renewal as a defect.

## Diagnose first

```bash
python3 scripts/check_cert.py example.com api.example.com:8443 --days 21
openssl s_client -connect example.com:443 -servername example.com -showcerts </dev/null
openssl s_client -connect example.com:443 -servername example.com </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
curl -sv https://example.com -o /dev/null 2>&1 | grep -E 'SSL|subject|issuer|expire'
```

`scripts/check_cert.py` (standard library, needs network) verifies trust and hostname,
prints expiry, issuer and SANs, and exits non-zero on failure or when fewer than `--days`
remain. Use `--sni` when connecting to an IP or load balancer and `--cafile` for private
CAs. If the system Python has an empty CA store (python.org builds on macOS), the script
falls back to the OS bundle. Always pass `-servername` to `s_client`; without SNI you often get the default cert.

| Symptom | Likely cause | Fix |
|---|---|---|
| Browser fine, curl/Java/Android/Go fail "unable to get local issuer" | Intermediate missing; browsers fetch it via AIA, others do not | Serve `fullchain.pem`, not `cert.pem` |
| "certificate has expired" right after renewal | Server process still holds the old cert | Reload hook (`systemctl reload nginx`), restart pods, re-upload to LB |
| Hostname mismatch | Name missing from SANs (CN is ignored), or wrong SNI vhost | Reissue with every name; check vhost `server_name` |
| Old cert on some requests only | Multiple LB nodes or CDN edge with its own cert | Check each backend IP with `--sni`; update the CDN/LB copy |
| Issuance fails "CAA record prevents issuance" | `CAA` allows a different CA | Add `0 issue "letsencrypt.org"` (and `issuewild` for wildcards) |
| HTTP-01 fails | Port 80 blocked, redirect loop, or `/.well-known/acme-challenge/` not routed | Allow 80, exempt the challenge path from auth and redirects |
| Clients fail "certificate not yet valid" | Clock skew on client or server | Fix NTP (`timedatectl`) |
| Key mismatch error on server start | Cert and key from different issuances | Compare public key hashes (below) |

```bash
# Do cert and key belong together? The two hashes must match.
openssl x509 -in cert.pem -noout -pubkey | openssl sha256
openssl pkey -in key.pem -pubout | openssl sha256
# Does the chain verify on its own?
openssl verify -untrusted chain.pem cert.pem
```

## Pick the issuance path

| Situation | Method |
|---|---|
| Single VM, nginx/Apache, port 80 reachable | certbot with `--webroot` (or the nginx plugin) and a deploy hook |
| Caddy or Traefik in front | Let the proxy handle ACME itself; do not add certbot |
| Kubernetes ingress or Gateway | cert-manager with a ClusterIssuer |
| Wildcard, or host not reachable from the internet | DNS-01 with a scoped DNS API token |
| Internal services, mTLS between services | Private CA (step-ca, Vault PKI, cert-manager CA issuer) or a service mesh |
| Managed LB/CDN (ALB, CloudFront, Cloudflare) | Provider-managed certificates; do not import ACME certs by hand |

## certbot on a VM

Installing certbot and every issuance needs network access; in a Codex sandbox ask for
approval. Test against staging first; staging certs are untrusted but do not count
against production rate limits.

```bash
sudo certbot certonly --webroot -w /var/www/html -d example.com -d www.example.com --dry-run
sudo certbot certonly --webroot -w /var/www/html -d example.com -d www.example.com \
  --deploy-hook "systemctl reload nginx"
sudo certbot certificates                       # what is installed, expiry, paths
sudo certbot renew --dry-run                    # proves the renewal path works
systemctl list-timers | grep -i certbot         # or snap.certbot.renew.timer
```

- Point the server at `/etc/letsencrypt/live/<name>/fullchain.pem` and `privkey.pem`
  (symlinks that move on renewal). Copying the files elsewhere breaks renewal.
- Deploy hooks run only when a certificate actually renews; put reloads there, not in cron.
- Let's Encrypt stopped sending expiry reminder emails in 2025 and ended OCSP; monitor
  expiry yourself and remove `ssl_stapling` expectations for Let's Encrypt certs.
- Rate limits (production): duplicate certificates for the same exact name set and new
  certificates per registered domain are capped weekly. Repeated failed debugging against
  production locks you out for hours; always iterate on staging.
- Renewal timing: ACME clients that support ACME Renewal Information (ARI) let the CA
  pick the window. Otherwise renew at about two thirds of the lifetime, never on a fixed
  "every 60 days" schedule, which breaks once lifetimes drop below that.

## DNS-01 and wildcards

```bash
sudo certbot certonly --dns-cloudflare \
  --dns-cloudflare-credentials /root/.secrets/cloudflare.ini \
  -d example.com -d '*.example.com'
```

- The API token gets only DNS edit on the one zone. Store the credentials file `0600`.
- Delegate `_acme-challenge.example.com` via CNAME to a dedicated validation zone when
  you cannot give automation write access to the main zone.
- A wildcard covers one label: `*.example.com` covers `api.example.com`, not
  `example.com` or `v2.api.example.com`.

## cert-manager

```yaml
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: letsencrypt-staging
spec:
  acme:
    server: https://acme-staging-v02.api.letsencrypt.org/directory
    email: platform@example.com
    privateKeySecretRef:
      name: letsencrypt-staging-account
    solvers:
      - http01:
          ingress:
            ingressClassName: nginx
---
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: web
  namespace: shop
spec:
  secretName: web-tls
  dnsNames: [shop.example.com, www.shop.example.com]
  issuerRef:
    kind: ClusterIssuer
    name: letsencrypt-staging
```

Switch to the production directory (`https://acme-v02.api.letsencrypt.org/directory`)
in a second ClusterIssuer once staging issues cleanly. On an Ingress, the annotation
`cert-manager.io/cluster-issuer: letsencrypt-prod` plus a `tls:` block creates the
Certificate for you.

Debug top-down; each resource's events name the failing step:

```bash
kubectl -n shop describe certificate web
kubectl -n shop get certificaterequest,order,challenge
kubectl -n shop describe challenge <name>        # the real error is usually here
kubectl -n cert-manager logs deploy/cert-manager --since=15m | grep -i shop
```

Common causes: the solver's ingress class does not match the controller, the HTTP-01
self-check cannot reach the public address from inside the cluster (hairpin NAT), DNS-01
token lacks permission, or a stale `Order` keeps retrying with backoff. Delete only the
failed `CertificateRequest` to force a retry, after confirming with the user.

## Private CAs and internal TLS

- Distribute the root, never the intermediate key. Clients trust the root via the OS store,
  `SSL_CERT_FILE`, a JVM truststore, or `NODE_EXTRA_CA_CERTS`.
- Keep internal leaf lifetimes short (days to weeks) and automated; long-lived internal
  certs are where outages hide.
- For service-to-service mTLS across many workloads, a mesh is often simpler: see
  `$service-mesh-istio`.

## Hard rules

- Never commit private keys or ACME account keys. Never paste them into chat or logs.
- Never disable verification (`curl -k`, `verify=False`, `InsecureSkipVerify`) as a fix;
  only as a temporary diagnostic, removed before finishing.
- Revoking a certificate, deleting a cert-manager Secret, or switching production traffic to
  a new certificate are outward-facing changes: confirm with the user first.
- Do not pin intermediates or leaf certs in clients. CAs rotate intermediates regularly.

## Verification

- `python3 scripts/check_cert.py <every public name> --days 30` returns 0.
- `certbot renew --dry-run` succeeds, or cert-manager shows `Ready=True` with a
  `renewalTime` in the future (`kubectl get certificate -o wide`).
- The reload path is proven: in a staging environment force a renewal (`cmctl renew
  <certificate>` for cert-manager; `certbot renew --force-renewal` on a staging host only,
  with user approval) and confirm the served serial changes. Never force-renew production
  certs repeatedly; it burns rate limits.
- External expiry monitoring exists (uptime checker or the script in CI on a schedule).

## Report template

```markdown
**Names:** example.com, www.example.com, api.example.com (SNI checked on both LB nodes)
**Issuer:** Let's Encrypt via cert-manager ClusterIssuer letsencrypt-prod (HTTP-01)
**Root cause:** nginx served cert.pem without intermediate; Android clients failed
**Fix:** ssl_certificate -> fullchain.pem; deploy hook reloads nginx
**Checks:** check_cert.py OK (63 days left); openssl verify OK; renew --dry-run OK
**Follow-up:** add expiry check to uptime monitoring (alert at 21 days)
```
