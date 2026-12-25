# Public privacy scan

- Generated: `2026-12-26T00:16:18+05:30` by `qa/visual_refinement/privacy_scan.py`
- Repository snapshot: branch `refine/phage-frontier-visual-quality`, HEAD `6a0f6aa`, 404 modified tracked file(s), 0 untracked file(s)
- Scope: **486 of 486 tracked files** scanned from `git ls-files -z` (331 text, 155 binary). Untracked files are advisory only.
- Machine-readable result: `qa/visual_refinement/privacy_scan.json`

## Verdict

| Question | Result |
|---|---|
| Credential-like values in tracked files | **0** |
| Credential incident requiring revocation | **No incident found** |
| Bare credential-name references (not values) | 4 |
| Local path / profile / workspace hits | **0** hits in **3** tracked files (3 text, 0 binary) |
| Tracked files needing sanitisation | **0** text + **0** PNG metadata |
| Files with credential-name references only | 3 (no secret value) |
| Earlier commits contain sensitive path strings | **Yes** |
| History rewritten | **No** |

## Pattern families

| Family | Kind | Hits | Files | Meaning |
|---|---|---:|---:|---|
| `credential_name_reference` | reference | 4 | 3 | Bare credential environment-variable name; NOT a secret value |

Families with zero hits across all tracked files: `windows_user_path`, `extended_length_path`, `profile_name`, `short_profile_alias`, `workspace_name`, `unix_home_path`, `github_classic_token`, `github_fine_grained_pat`, `sk_api_key`, `vercel_token_value`, `private_key`, `authorization_bearer`, `aws_access_key_id`, `slack_token`, `google_api_key`, `npm_token`, `huggingface_token`, `generic_secret_assignment`, `connection_string_credentials`, `cli_token_flag`.

## Proposed sanitization mapping

Apply longest prefix first. Matching is case-insensitive and accepts single backslash, forward slash and JSON-escaped double-backslash separators.

| Rule | Match (masked) | Replace with | Scope |
|---|---|---|---|
| `repo_root` | `<HOME>/<PROFILE>/<WORKSPACE>/2026-12-24-22-41-09/phage-frontier` | `<REPO>` | Absolute repository root path |
| `repo_root_short` | `<HOME>/<SHORT_PROFILE>/<WORKSPACE>/2026-12-24-22-41-09/phage-frontier` | `<REPO>` | Repository root path with 8.3 short profile alias |
| `tilde_repo_root` | `~/<WORKSPACE>/2026-12-24-22-41-09/phage-frontier` | `<REPO>` | Tilde-abbreviated repository root path (deploy logs) |
| `workspace_root` | `<HOME>/<PROFILE>/<WORKSPACE>/2026-12-24-22-41-09` | `<MACHINE>` | Absolute workspace directory containing the repository |
| `workspace_root_short` | `<HOME>/<SHORT_PROFILE>/<WORKSPACE>/2026-12-24-22-41-09` | `<MACHINE>` | Workspace directory with 8.3 short profile alias |
| `home_profile` | `<HOME>/<PROFILE>` | `<MACHINE>` | Local user profile directory |
| `home_profile_short` | `<HOME>/<SHORT_PROFILE>` | `<MACHINE>` | Local user profile directory with 8.3 short alias |
| `generic_user_profile` | `<HOME>/<PROFILE>` | `<MACHINE>` | Any remaining local profile path prefix, including 8.3 short aliases |

Placeholders: `<REPO>` = repository root, `<MACHINE>` = local machine/profile root, `<PROFILE>` / `<SHORT_PROFILE>` = local Windows profile name and its 8.3 alias, `<WORKSPACE>` = workspace folder containing the repository.

Mapping dry run on the 0 text files marked `sanitize`: 0 replacements, 0 residual privacy hits, 0/0 JSON files still valid after replacement. The default scan never modifies tracked files.

## Files with findings

| File | Binary | Hits | Lines | Families | Proposed mapping | Action |
|---|---|---:|---:|---|---|---|
| `docs/QA.md` | no | 2 | 2 | credential_name_reference 2 | - | reference_only |
| `.env.example` | no | 1 | 1 | credential_name_reference 1 | - | reference_only |
| `qa/visual_refinement/final_acceptance.md` | no | 1 | 1 | credential_name_reference 1 | - | reference_only |

## Requested file spot-check

| Target | Tracked | Hits | Lines / files | Families | Action |
|---|---|---:|---:|---|---|
| `qa/export_manifest.json` (Blender export manifest) | yes | 0 | 0 | - | none |
| `qa/render_manifest.json` (Render manifest) | yes | 0 | 0 | - | none |
| `qa/blender_logs/` (Blender validation/build/export/render logs (directory)) | 160 files | 0 | 0 files with hits | - | none |
| `public/assets/manifest.json` (Public asset manifest) | yes | 0 | 0 | - | none |
| `qa/build_summary.json` (Blender build summary) | yes | 0 | 0 | - | none |
| `docs/QA.md` (QA report) | yes | 2 | 2 | credential_name_reference 2 | reference_only |
| `README.md` (README) | yes | 0 | 0 | - | none |
| `docs/screenshots/capture-report.json` (Screenshot capture report) | yes | 0 | 0 | - | none |
| `qa/scene_validation.json` (Scene validation) | yes | 0 | 0 | - | none |
| `qa/blockout_renders.json` (Blockout renders) | yes | 0 | 0 | - | none |
| `qa/hero_render_batch.log` (Hero render batch log) | yes | 0 | 0 | - | none |
| `qa/standard_render_batch.log` (Standard render batch log 1) | yes | 0 | 0 | - | none |
| `qa/standard_render_batch2.log` (Standard render batch log 2) | yes | 0 | 0 | - | none |
| `qa/standard_render_batch3.log` (Standard render batch log 3) | yes | 0 | 0 | - | none |
| `qa/vercel_deploy.log` (Vercel deploy log) | yes | 0 | 0 | - | none |
| `qa/vercel_deploy_final.log` (Vercel deploy final log) | yes | 0 | 0 | - | none |
| `renders/` (Final render plates (directory, PNG metadata)) | 34 files | 0 | 0 files with hits | - | none |

## Binary files with embedded paths

None.

## Earlier commits (history not rewritten)

Method: git log --all -S <token> (pickaxe: commits that change the occurrence count of the token). Commits across all refs: 83.

| Token | Matching commits | Earliest | Latest |
|---|---:|---|---|
| local profile name (`D****** M*****`) | 6 | 0abf21abd894 2026-12-24 | ec0ac26d882d 2026-12-25 |
| short profile alias (`D*****~1`) | 0 | - | - |
| workspace folder name (`W******** A***`) | 8 | 0abf21abd894 2026-12-24 | ec0ac26d882d 2026-12-25 |
| generic profile prefix (backslash) (`<HOME>/<PROFILE>`) | 3 | 0abf21abd894 2026-12-24 | 07a7c4588b20 2026-12-25 |
| generic profile prefix (JSON-escaped) (`<HOME>/<PROFILE>`) | 4 | ca52469e7b55 2026-12-24 | ec0ac26d882d 2026-12-25 |

**Conclusion:** Sensitive path strings remain in earlier commits; history was not rewritten. The current working tree is the surface to sanitise.

## After final renders

Re-run `python qa/visual_refinement/privacy_scan.py` after the final Blender renders and before publishing. These surfaces regenerate and must be re-sanitised/re-scanned (also listed under `rescanAfterFinalRenders` in the JSON):

- qa/render_manifest.json
- qa/export_manifest.json
- qa/scene_validation.json
- qa/build_summary.json
- qa/blockout_renders.json
- qa/blender_logs/**
- qa/hero_render_batch.log
- qa/standard_render_batch.log
- qa/standard_render_batch2.log
- qa/standard_render_batch3.log
- qa/vercel_deploy.log
- docs/screenshots/capture-report.json
- renders/**/*.png (PNG itEXt/tEXt metadata)
- qa/visual_refinement/** (new files before commit)

Sanitise text files either manually with the mapping above or with the tool (a raw backup of each rewritten file is written outside the repository first, under the system temp directory or `--backup-dir`):

```powershell
python qa/visual_refinement/privacy_scan.py --apply-sanitization --files qa/render_manifest.json qa/export_manifest.json
```

## Re-run commands

```powershell
python qa/visual_refinement/privacy_scan.py
python qa/visual_refinement/privacy_scan.py --no-history
python qa/visual_refinement/privacy_scan.py --fail-on-findings
```

## Secret handling

No raw secret value is printed, logged or stored. Each finding records only the file, line (or byte offset), pattern family and a masked hint. The tool stores no literal local profile name or workspace path; it derives them from the environment and repository path at runtime.

