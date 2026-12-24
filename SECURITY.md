# Security Policy

## Scope

THE PHAGE FRONTIER is a static, client-only 3D educational visualisation. There is no backend API, no database, no account system, no analytics and no telemetry. All 3D assets, fonts, renders and evidence data are bundled statically and served from the same origin.

## Security controls

- Strict Content-Security-Policy deployed via `vercel.json`: `script-src 'self'` (no remote scripts, no `unsafe-eval`), `object-src 'none'`, `base-uri 'self'`, `frame-ancestors 'none'`.
- `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, restrictive `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin` and `Strict-Transport-Security`.
- No cookies and no local storage except an optional non-sensitive theme preference (`phage-frontier-theme`, `light` or `dark`).
- No API keys, access tokens or credentials are required to build or run the web viewer. Blender runs locally from command line scripts with an explicit executable path.
- External reference links open in a new tab with `rel="noopener noreferrer"`. Pages themselves make no external runtime network requests.

## Reporting a vulnerability

Open a security advisory on the GitHub repository `devtechedge/phage-frontier` or contact the maintainer via GitHub. Do not post exploit details publicly before triage.

## Dependency maintenance

Dependabot is configured for weekly grouped patch/minor updates on Bun dependencies and GitHub Actions, ignoring semver-major bumps and ignoring Three.js upgrades (0.x API changes are reviewed deliberately). CI runs typecheck, unit tests, production build, manifest validation and Playwright browser tests on every push to `main`.
