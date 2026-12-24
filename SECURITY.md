# Security Policy

THE PHAGE FRONTIER is a static, client-only educational 3D exhibit. There is
no backend API, database, account system, upload path, payment flow, analytics
or telemetry.

## Control matrix

| Surface | Posture |
|---|---|
| Authentication | Not present. The exhibit has no accounts, passwords, sessions or login UI. |
| Authorization | Not present. There are no roles, protected routes or per-user data. |
| XSS / HTML injection | No user-supplied HTML is rendered. Clinical copy and scene metadata come from bundled JSON. Inline SVG icons are constant project strings. Production CSP sets `script-src 'self'` and `object-src 'none'`, so inline event handlers cannot run. |
| SQL / command / template injection | Not applicable: no SQL database, server runtime, shell execution or server-side templating is shipped. |
| CORS | No API to expose. The static page is served same-origin; no `Access-Control-Allow-Origin` policy is configured for application data. |
| Secrets | None required at build or runtime. No API keys, tokens or credentials are in source, GLBs or the browser bundle. `.env*` is ignored; deployment uses the operator's local Vercel login. |
| Payments | None. |
| Privacy | No cookies, analytics, telemetry or remote fonts. The only storage is optional `localStorage["phage-frontier-theme"]` (`light` or `dark`). No personal data is collected or transmitted. |
| Supply chain | `bun.lock` is committed; `three` is pinned to `0.186.0`; unused packages are removed; Dependabot checks Bun and GitHub Actions weekly; fonts and all runtime assets are self-hosted; no third-party script or CDN is loaded at runtime. |
| Security headers | `vercel.json` sets CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin` and HSTS on every route. |
| Caching | `public, max-age=31536000, immutable` is limited to content-hashed `/static/*`. Unhashed `/assets/*` GLBs and `manifest.json` revalidate. Missing files under `/static`, `/assets` or `/fonts` return HTTP 404. |
| Scientific / Blender data | No secrets. Coordinate inputs are CC0 PDB archives documented in `ASSET_LICENSES.md`; no atomistic PDB files are redistributed. |

## Content-Security-Policy

The deployed policy is:

```
default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline';
img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self';
connect-src 'self' blob: data:; worker-src 'self' blob:; object-src 'none';
base-uri 'self'; form-action 'self'; frame-ancestors 'none';
upgrade-insecure-requests
```

`style-src 'unsafe-inline'` is retained because Three.js and the UI set style
attributes; script execution remains restricted to same-origin files.

## Reporting a vulnerability

Open a security advisory on the GitHub repository
`devtechedge/phage-frontier` or contact the maintainer via GitHub. Do not post
exploit details publicly before triage.

## Dependency and release checks

- `bun audit --production` and `bun audit` are recorded in `docs/QA.md`.
- CI runs typecheck, unit tests, production build, manifest validation and a
  software-WebGL Playwright smoke subset.
- Before a release, `bun run validate:manifest` must confirm every exported GLB
  against its SHA-256 and byte count.
