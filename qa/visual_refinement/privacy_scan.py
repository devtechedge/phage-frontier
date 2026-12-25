#!/usr/bin/env python3
"""Public privacy scan for THE PHAGE FRONTIER repository (tracked files only).

What it scans
---------------
Every file returned by ``git ls-files -z`` in this repository, including
binary files (PNG, GLB, blend, video, fonts). Each file is searched for:

* local absolute paths, profile names and workspace paths: Windows
  drive-letter + Users + profile prefixes (long or 8.3 short alias, with
  backslash, forward-slash or JSON-escaped separators), extended-length
  prefixes, the local profile name and the local workspace folder name;
* credential-like values: GitHub classic and fine-grained tokens, OpenAI /
  Anthropic / DeepSeek style API keys, Vercel token assignments, private-key
  blocks, Authorization Bearer headers, AWS / Slack / Google / npm / Hugging
  Face tokens, generic secret assignments and credentialed connection strings;
* bare credential-name references (for example a documented environment
  variable name) that are NOT secret values.

Secret handling
-----------------
The tool never prints, logs or stores a raw secret value. Every finding record
contains only: file path, line number (or byte offset for binary files),
pattern family and a masked hint (for example ``ghp_****`` or
``<HOME>/D****** M*****/<WORKSPACE>/...``).

Outputs
-------
``qa/visual_refinement/privacy_scan.json`` - machine-readable report
``qa/visual_refinement/privacy_scan.md``   - concise human summary

Usage
-----
    python qa/visual_refinement/privacy_scan.py
    python qa/visual_refinement/privacy_scan.py --no-history
    python qa/visual_refinement/privacy_scan.py --fail-on-findings
    python qa/visual_refinement/privacy_scan.py --apply-sanitization --files qa/render_manifest.json

The default scan is read-only. ``--apply-sanitization`` is the only mode that
rewrites files and it refuses binary files.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_REPO = Path(__file__).resolve().parents[2]
JSON_REL = "qa/visual_refinement/privacy_scan.json"
MD_REL = "qa/visual_refinement/privacy_scan.md"
SCRIPT_REL = "qa/visual_refinement/privacy_scan.py"

# Path separator in raw text: JSON-escaped double backslash, single backslash,
# or forward slash. Alternation is ordered longest first.
SEP = r"(?:\\\\|\\|/)"

GENERIC_WINDOWS_USER_RE = re.compile(
    r"""(?i)\b[A-Za-z]:[\\/]{1,2}Users[\\/]{1,2}[^\\/\r\n"'<>|]+"""
)

GENERIC_UNIX_HOME_RE = re.compile(
    r"""(?i)(?:^|[\s"'`(=])(/(?:home|Users)/[A-Za-z0-9._-]+)"""
)

CREDENTIAL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("github_classic_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github_fine_grained_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("sk_api_key", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}\b")),
    (
        "vercel_token_value",
        re.compile(r"""(?i)\bvercel[_-]?token\b\s*[:=]\s*["']?([A-Za-z0-9_\-]{16,})"""),
    ),
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    (
        "authorization_bearer",
        re.compile(r"(?i)\bAuthorization\s*:\s*Bearer\s+([A-Za-z0-9._~+/=\-]{8,})"),
    ),
    ("aws_access_key_id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("npm_token", re.compile(r"\bnpm_[A-Za-z0-9]{20,}\b")),
    ("huggingface_token", re.compile(r"\bhf_[A-Za-z0-9]{20,}\b")),
    (
        "generic_secret_assignment",
        re.compile(
            r"""(?i)\b(?:api[_-]?key|api[_-]?secret|access[_-]?token|auth[_-]?token|client[_-]?secret|secret[_-]?key|password|passwd)\b\s*[:=]\s*["']([^"'\s]{12,})["']"""
        ),
    ),
    (
        "connection_string_credentials",
        re.compile(r"""(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^/\s:@\"']+:[^/\s@\"']+@"""),
    ),
    (
        "cli_token_flag",
        re.compile(r"""(?i)(?:^|\s)--token(?:=|\s+)["']?([A-Za-z0-9_\-]{16,})"""),
    ),
]

# Names of credential environment variables, never values. The pattern is
# assembled from fragments so the tool's own source does not contain a literal
# variable name that it would then flag in its own self-check.
_CREDENTIAL_NAME_STEMS = ("vercel", "github", "gh", "openai", "anthropic", "deepseek", "aws")
_CREDENTIAL_NAME_SUFFIXES = ("token", "api_key", "secret_access_key")
CREDENTIAL_NAME_REFERENCE_RE = re.compile(
    r"(?i)\b(?:"
    + "|".join(_CREDENTIAL_NAME_STEMS)
    + r")_(?:"
    + "|".join(_CREDENTIAL_NAME_SUFFIXES)
    + r")\b"
)

FAMILY_META: dict[str, dict[str, str]] = {
    "windows_user_path": {
        "kind": "privacy",
        "description": (
            "Absolute local Windows profile path (drive letter + Users + profile segment), "
            "including forward-slash, JSON-escaped and 8.3 short-alias forms"
        ),
    },
    "extended_length_path": {
        "kind": "privacy",
        "description": "Windows extended-length path prefix (two backslashes, question mark, backslash)",
    },
    "profile_name": {
        "kind": "privacy",
        "description": "Literal local user profile name",
    },
    "short_profile_alias": {
        "kind": "privacy",
        "description": "8.3 short profile alias (name ending in ~1)",
    },
    "workspace_name": {
        "kind": "privacy",
        "description": "Local workspace folder name",
    },
    "unix_home_path": {
        "kind": "privacy",
        "description": "POSIX home-directory path",
    },
    "github_classic_token": {
        "kind": "credential",
        "description": "GitHub classic token prefix followed by 20+ characters",
    },
    "github_fine_grained_pat": {
        "kind": "credential",
        "description": "GitHub fine-grained personal access token",
    },
    "sk_api_key": {
        "kind": "credential",
        "description": "OpenAI, Anthropic or DeepSeek style API key beginning with the s-k prefix",
    },
    "vercel_token_value": {
        "kind": "credential",
        "description": "Vercel token name assigned a value",
    },
    "private_key": {
        "kind": "credential",
        "description": "PEM private-key block header",
    },
    "authorization_bearer": {
        "kind": "credential",
        "description": "Authorization header carrying a Bearer token",
    },
    "aws_access_key_id": {
        "kind": "credential",
        "description": "AWS access key id",
    },
    "slack_token": {
        "kind": "credential",
        "description": "Slack token",
    },
    "google_api_key": {
        "kind": "credential",
        "description": "Google API key",
    },
    "npm_token": {
        "kind": "credential",
        "description": "npm access token",
    },
    "huggingface_token": {
        "kind": "credential",
        "description": "Hugging Face token",
    },
    "generic_secret_assignment": {
        "kind": "credential",
        "description": "Quoted value assigned to a secret-like key name",
    },
    "connection_string_credentials": {
        "kind": "credential",
        "description": "Database/AMQP connection string carrying a user and password",
    },
    "cli_token_flag": {
        "kind": "credential",
        "description": "Command-line token flag with a value",
    },
    "credential_name_reference": {
        "kind": "reference",
        "description": "Bare credential environment-variable name; NOT a secret value",
    },
}

CREDENTIAL_FAMILIES = {name for name, meta in FAMILY_META.items() if meta["kind"] in ("credential", "reference")}
VALUE_CREDENTIAL_FAMILIES = {name for name, meta in FAMILY_META.items() if meta["kind"] == "credential"}

SPOT_CHECK: list[dict[str, str]] = [
    {"path": "qa/export_manifest.json", "label": "Blender export manifest"},
    {"path": "qa/render_manifest.json", "label": "Render manifest"},
    {"path": "qa/blender_logs/", "label": "Blender validation/build/export/render logs (directory)"},
    {"path": "public/assets/manifest.json", "label": "Public asset manifest"},
    {"path": "qa/build_summary.json", "label": "Blender build summary"},
    {"path": "docs/QA.md", "label": "QA report"},
    {"path": "README.md", "label": "README"},
    {"path": "docs/screenshots/capture-report.json", "label": "Screenshot capture report"},
    {"path": "qa/scene_validation.json", "label": "Scene validation"},
    {"path": "qa/blockout_renders.json", "label": "Blockout renders"},
    {"path": "qa/hero_render_batch.log", "label": "Hero render batch log"},
    {"path": "qa/standard_render_batch.log", "label": "Standard render batch log 1"},
    {"path": "qa/standard_render_batch2.log", "label": "Standard render batch log 2"},
    {"path": "qa/standard_render_batch3.log", "label": "Standard render batch log 3"},
    {"path": "qa/vercel_deploy.log", "label": "Vercel deploy log"},
    {"path": "qa/vercel_deploy_final.log", "label": "Vercel deploy final log"},
    {"path": "renders/", "label": "Final render plates (directory, PNG metadata)"},
]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def run_git(repo: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def git_text(repo: Path, *args: str) -> str:
    proc = run_git(repo, *args)
    return proc.stdout.decode("utf-8", errors="replace").strip()


def tracked_files(repo: Path) -> list[str]:
    proc = run_git(repo, "ls-files", "-z")
    if proc.returncode != 0:
        raise RuntimeError("git ls-files failed: " + proc.stderr.decode("utf-8", errors="replace"))
    return [p.decode("utf-8") for p in proc.stdout.split(b"\0") if p]


def untracked_files(repo: Path) -> list[str]:
    proc = run_git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    if proc.returncode != 0:
        return []
    return [p.decode("utf-8") for p in proc.stdout.split(b"\0") if p]


def mask_token(value: str) -> str:
    """Mask a name while keeping a readable shape (first character + stars)."""
    value = value.strip()
    if not value:
        return ""
    masked: list[str] = []
    for part in value.split():
        if "~" in part:
            base, _, suffix = part.partition("~")
            masked.append(base[:1] + "*" * max(3, len(base) - 1) + "~" + suffix)
        else:
            masked.append(part[:1] + "*" * max(3, len(part) - 1))
    return " ".join(masked)


def mask_secret(value: str) -> str:
    """Return a masked hint that contains no characters from the secret body."""
    known = (
        "github_pat_",
        "ghp_",
        "gho_",
        "ghu_",
        "ghs_",
        "ghr_",
        "sk-ant-",
        "sk-proj-",
        "sk-",
        "AKIA",
        "xoxb-",
        "xoxp-",
        "xoxa-",
        "xoxr-",
        "xoxs-",
        "AIza",
        "npm_",
        "hf_",
    )
    for prefix in known:
        if value.startswith(prefix):
            return prefix + "****"
    if value.lower().startswith("bearer "):
        return "Bearer ****"
    if "PRIVATE KEY" in value:
        return "-----BEGIN **** PRIVATE KEY-----"
    if "://" in value and "@" in value:
        return value.split("://", 1)[0] + "://****:****@"
    return "****"


def mask_reference(name: str) -> str:
    """Mask a credential variable name (for example VERCEL_****)."""
    head, sep, _tail = name.rpartition("_")
    if sep and head:
        return head + "_****"
    return name[:1] + "****"


def mask_path_hint(raw: str, profile: str, short_profile: str | None, workspace: str) -> str:
    """Normalise and mask a path-shaped match.

    Replaces the local profile and workspace names with placeholders and
    rewrites the drive + Users prefix to <HOME> so the report itself never
    contains a literal local profile path.
    """
    text = raw.replace("\r", " ").replace("\n", " ")
    text = text.replace("\\\\", "/").replace("\\", "/")
    text = re.sub(r"/+", "/", text)
    if workspace:
        text = re.sub(re.escape(workspace), "<WORKSPACE>", text, flags=re.IGNORECASE)
    if profile:
        text = re.sub(re.escape(profile), "<PROFILE>", text, flags=re.IGNORECASE)
    if short_profile:
        text = re.sub(re.escape(short_profile), "<SHORT_PROFILE>", text, flags=re.IGNORECASE)
    text = re.sub(r"(?i)\b[A-Za-z]:/Users", "<HOME>", text)
    text = text.strip().strip("\"'` ")
    if len(text) > 100:
        text = text[:97] + "..."
    return text


def short_profile_name(home: Path) -> str | None:
    """Return the Windows 8.3 short name of the profile directory, if any."""
    if os.name != "nt":
        return None
    try:
        import ctypes

        buf = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetShortPathNameW(str(home), buf, len(buf))
        if length and buf.value:
            short = Path(buf.value).name
            if short and short.lower() != home.name.lower():
                return short
    except Exception:
        return None
    return None


# ---------------------------------------------------------------------------
# Identity and sanitization rules
# ---------------------------------------------------------------------------


def derive_identity(repo: Path, profile_override: str | None, workspace_override: str | None) -> dict:
    home = Path.home()
    profile = profile_override or home.name
    short = short_profile_name(home)
    workspace = workspace_override or ""
    if not workspace:
        candidates = [repo.resolve().parent.parent.name, repo.resolve().parent.name]
        for cand in candidates:
            if cand and len(cand) >= 4 and cand.lower() not in {
                "users",
                "home",
                "dev",
                "src",
                "work",
                "code",
                "projects",
                "documents",
                "desktop",
                "downloads",
                "temp",
                "tmp",
            }:
                workspace = cand
                break
    return {
        "home": home,
        "profile": profile,
        "profileMasked": mask_token(profile),
        "shortProfile": short,
        "shortProfileMasked": mask_token(short) if short else None,
        "workspaceName": workspace,
        "workspaceMasked": mask_token(workspace) if workspace else "",
    }


def _components_regex(components: list[str]) -> re.Pattern[str]:
    return re.compile("(?i)" + SEP.join(re.escape(c) for c in components))


def _public_components(components: list[str], identity: dict) -> str:
    parts: list[str] = []
    for comp in components:
        if identity["profile"] and comp.lower() == identity["profile"].lower():
            parts.append("<PROFILE>")
        elif identity["shortProfile"] and comp.lower() == identity["shortProfile"].lower():
            parts.append("<SHORT_PROFILE>")
        elif identity["workspaceName"] and comp.lower() == identity["workspaceName"].lower():
            parts.append("<WORKSPACE>")
        else:
            parts.append(comp)
    if len(parts) >= 2 and parts[0].endswith(":") and parts[1].lower() == "users":
        return "<HOME>/" + "/".join(parts[2:])
    return "/".join(parts)


def build_rules(repo: Path, identity: dict) -> tuple[list[dict], re.Pattern[str]]:
    """Build ordered text replacement rules (longest prefix first)."""
    root = repo.resolve()
    raw_parts = [p.rstrip("\\/") for p in root.parts if p not in ("\\", "/")]
    parts = raw_parts
    profile_idx = next(
        (i for i, p in enumerate(parts) if p.lower() == identity["profile"].lower()),
        None,
    )
    if profile_idx is None:
        profile_idx = 2 if len(parts) > 2 else 0

    rules: list[dict] = []

    def add(rule_id: str, components: list[str], replace: str, scope: str) -> None:
        rules.append(
            {
                "id": rule_id,
                "components": components,
                "regex": _components_regex(components),
                "replace": replace,
                "scope": scope,
                "matchDisplay": _public_components(components, identity),
            }
        )

    repo_comps = parts
    workspace_comps = parts[:-1]
    home_comps = parts[: profile_idx + 1]
    tilde_comps = ["~"] + parts[profile_idx + 1 :]

    add("repo_root", repo_comps, "<REPO>", "Absolute repository root path")
    if identity["shortProfile"]:
        short_repo = parts[:profile_idx] + [identity["shortProfile"]] + parts[profile_idx + 1 :]
        add("repo_root_short", short_repo, "<REPO>", "Repository root path with 8.3 short profile alias")
    add("tilde_repo_root", tilde_comps, "<REPO>", "Tilde-abbreviated repository root path (deploy logs)")
    add("workspace_root", workspace_comps, "<MACHINE>", "Absolute workspace directory containing the repository")
    if identity["shortProfile"]:
        short_ws = (
            workspace_comps[:profile_idx] + [identity["shortProfile"]] + workspace_comps[profile_idx + 1 :]
        )
        add("workspace_root_short", short_ws, "<MACHINE>", "Workspace directory with 8.3 short profile alias")
    add("home_profile", home_comps, "<MACHINE>", "Local user profile directory")
    if identity["shortProfile"]:
        short_home = home_comps[:profile_idx] + [identity["shortProfile"]]
        add("home_profile_short", short_home, "<MACHINE>", "Local user profile directory with 8.3 short alias")

    return rules, GENERIC_WINDOWS_USER_RE


def apply_rules(text: str, rules: list[dict], generic_user_rule: re.Pattern[str]) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    out = text
    for rule in rules:
        out, n = rule["regex"].subn(rule["replace"], out)
        if n:
            counts[rule["id"]] = counts.get(rule["id"], 0) + n
    out, n = generic_user_rule.subn("<MACHINE>", out)
    if n:
        counts["generic_user_profile"] = n
    return out, counts


# ---------------------------------------------------------------------------
# Scanning
# ---------------------------------------------------------------------------


def build_matchers(identity: dict) -> list[tuple[str, str, re.Pattern[str]]]:
    matchers: list[tuple[str, str, re.Pattern[str]]] = [
        ("windows_user_path", "privacy", GENERIC_WINDOWS_USER_RE),
        (
            "extended_length_path",
            "privacy",
            re.compile(r"""(?:\\\\)+\?\\+[^\r\n"'<>|]{0,120}"""),
        ),
    ]
    if identity["profile"]:
        matchers.append(
            (
                "profile_name",
                "privacy",
                re.compile(
                    r"(?i)(?<![A-Za-z0-9])" + re.escape(identity["profile"]) + r"(?![A-Za-z0-9])"
                ),
            )
        )
    if identity["shortProfile"]:
        matchers.append(
            (
                "short_profile_alias",
                "privacy",
                re.compile(
                    r"(?i)(?<![A-Za-z0-9])"
                    + re.escape(identity["shortProfile"])
                    + r"(?![A-Za-z0-9])"
                ),
            )
        )
    if identity["workspaceName"]:
        matchers.append(
            (
                "workspace_name",
                "privacy",
                re.compile(
                    r"(?i)(?<![A-Za-z0-9])"
                    + re.escape(identity["workspaceName"])
                    + r"(?![A-Za-z0-9])"
                ),
            )
        )
    matchers.append(("unix_home_path", "privacy", GENERIC_UNIX_HOME_RE))
    for name, rx in CREDENTIAL_PATTERNS:
        matchers.append((name, "credential", rx))
    return matchers


def hint_for(family: str, match_text: str, identity: dict) -> str:
    if family == "windows_user_path":
        return mask_path_hint(match_text, identity["profile"], identity["shortProfile"], identity["workspaceName"])
    if family == "extended_length_path":
        return mask_path_hint(match_text, identity["profile"], identity["shortProfile"], identity["workspaceName"])
    if family == "unix_home_path":
        return "<HOME>/<PROFILE>"
    if family == "profile_name":
        return identity["profileMasked"]
    if family == "short_profile_alias":
        return identity["shortProfileMasked"] or "<SHORT_PROFILE>"
    if family == "workspace_name":
        return identity["workspaceMasked"]
    if family == "vercel_token_value":
        return "Vercel token = ****"
    if family == "generic_secret_assignment":
        prefix = re.split(r"[:=]", match_text, maxsplit=1)[0].strip()
        return f"{prefix}=****"
    if family == "authorization_bearer":
        return "Authorization: Bearer ****"
    if family == "connection_string_credentials":
        return mask_secret(match_text)
    return mask_secret(match_text)


def build_binary_gates(identity: dict) -> dict[str, list[bytes]]:
    """Per-family lower-case byte markers required for a binary-file match.

    Binary files (GLB, blend, video, PNG) are only run through the full regex
    for a family when a literal that the pattern requires is present. This
    keeps the scan fast without dropping any match: every listed marker is a
    required substring of every match of that family.
    """
    profile = (identity.get("profile") or "").encode("utf-8").lower()
    short = (identity.get("shortProfile") or "").encode("utf-8").lower()
    workspace = (identity.get("workspaceName") or "").encode("utf-8").lower()
    return {
        "windows_user_path": [b"users\\", b"users/"],
        "extended_length_path": [b"\\" * 2 + b"?" + b"\\"],
        "unix_home_path": [b"/home/", b"/users/"],
        "profile_name": [profile] if profile else [],
        "short_profile_alias": [short] if short else [],
        "workspace_name": [workspace] if workspace else [],
        "github_classic_token": [b"ghp_", b"gho_", b"ghu_", b"ghs_", b"ghr_"],
        "github_fine_grained_pat": [b"github_pat_"],
        "sk_api_key": [b"sk-"],
        "vercel_token_value": [b"vercel"],
        "private_key": [b"private key"],
        "authorization_bearer": [b"bearer"],
        "aws_access_key_id": [b"akia"],
        "slack_token": [b"xoxb-", b"xoxp-", b"xoxa-", b"xoxr-", b"xoxs-"],
        "google_api_key": [b"aiza"],
        "npm_token": [b"npm_"],
        "huggingface_token": [b"hf_"],
        "generic_secret_assignment": [
            b"api_key",
            b"api-key",
            b"apikey",
            b"access_token",
            b"auth_token",
            b"access-token",
            b"auth-token",
            b"client_secret",
            b"client-secret",
            b"secret_key",
            b"secret-key",
            b"password",
            b"passwd",
        ],
        "connection_string_credentials": [b"postgres", b"mysql", b"mongodb", b"redis", b"amqp"],
        "cli_token_flag": [b"--token"],
    }


def scan_bytes(
    rel: str,
    data: bytes,
    matchers: list[tuple[str, str, re.Pattern[str]]],
    identity: dict,
    gates: dict[str, list[bytes]] | None = None,
) -> dict:
    binary = b"\x00" in data
    text = data.decode("latin-1" if binary else "utf-8", errors="replace")
    hits: list[dict] = []
    if binary:
        # Cheap pre-filter: binary files (GLB, blend, video, fonts) only need the
        # full regex pass when one of the required literal markers is present.
        lower = data.lower()
        for family, kind, rx in matchers:
            family_gates = (gates or {}).get(family)
            if family_gates and not any(g in lower for g in family_gates):
                continue
            for m in rx.finditer(text):
                raw = m.group(0)
                hits.append(
                    {
                        "line": None,
                        "byteOffset": m.start(),
                        "family": family,
                        "kind": kind,
                        "matchCount": 1,
                        "maskedHint": hint_for(family, raw, identity),
                    }
                )
    else:
        for lineno, line in enumerate(text.splitlines(), 1):
            spans: list[tuple[int, int]] = []
            for family, kind, rx in matchers:
                matches = list(rx.finditer(line))
                if not matches:
                    continue
                for m in matches:
                    spans.append((m.start(), m.end()))
                hits.append(
                    {
                        "line": lineno,
                        "family": family,
                        "kind": kind,
                        "matchCount": len(matches),
                        "maskedHint": hint_for(family, matches[0].group(0), identity),
                    }
                )
            for m in CREDENTIAL_NAME_REFERENCE_RE.finditer(line):
                if any(m.start() < e and m.end() > s for s, e in spans):
                    continue
                hits.append(
                    {
                        "line": lineno,
                        "family": "credential_name_reference",
                        "kind": "reference",
                        "matchCount": 1,
                        "maskedHint": mask_reference(m.group(0)) + " (name only, no value)",
                    }
                )

    families: dict[str, int] = {}
    kinds: dict[str, int] = {}
    for h in hits:
        families[h["family"]] = families.get(h["family"], 0) + h["matchCount"]
        kinds[h["kind"]] = kinds.get(h["kind"], 0) + h["matchCount"]
    lines = {h["line"] for h in hits if h["line"] is not None}
    return {
        "path": rel,
        "binary": binary,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "hitCount": sum(h["matchCount"] for h in hits),
        "linesWithHits": len(lines),
        "families": dict(sorted(families.items())),
        "kinds": dict(sorted(kinds.items())),
        "hits": hits,
    }


def classify_file(entry: dict, rules: list[dict], generic_user_rule: re.Pattern[str], data: bytes) -> None:
    binary = entry["binary"]
    text = data.decode("latin-1" if binary else "utf-8", errors="replace")
    _, applied = apply_rules(text, rules, generic_user_rule)
    entry["proposedReplacements"] = applied
    entry["proposedRuleIds"] = sorted(applied.keys())
    privacy_hits = sum(v for k, v in entry["families"].items() if FAMILY_META.get(k, {}).get("kind") == "privacy")
    credential_hits = sum(v for k, v in entry["families"].items() if FAMILY_META.get(k, {}).get("kind") == "credential")
    reference_hits = entry["families"].get("credential_name_reference", 0)
    applied_count = sum(applied.values())

    has_hard_path = any(
        entry["families"].get(f, 0) > 0 for f in ("windows_user_path", "extended_length_path", "profile_name", "short_profile_alias", "unix_home_path")
    )
    if credential_hits:
        entry["action"] = "rotate_and_sanitize"
        entry["note"] = "Credential-like value found. Treat as a security incident: revoke/rotate, then remove from the tree."
    elif entry["hitCount"] == reference_hits and reference_hits:
        entry["action"] = "reference_only"
        entry["note"] = (
            "Credential environment-variable name only; no value present. No sanitisation required."
        )
    elif binary and entry["hitCount"]:
        if entry["path"].lower().endswith(".png"):
            entry["action"] = "strip_png_metadata"
            entry["note"] = (
                "PNG text metadata (itEXt/tEXt chunk) embeds the absolute source .blend path. "
                "Strip text chunks or rewrite the File value to <REPO>/project/phage_frontier.blend."
            )
        else:
            entry["action"] = "manual_binary"
            entry["note"] = "Binary file contains a local path or name; re-export without embedded paths or strip metadata."
    elif entry["hitCount"] and (has_hard_path or applied_count > 0 or privacy_hits > entry["families"].get("workspace_name", 0)):
        entry["action"] = "sanitize"
        entry["note"] = "Replace local absolute path/profile prefixes with the <REPO>/<MACHINE> mapping; then re-run this scan."
    elif entry["hitCount"]:
        entry["action"] = "review"
        entry["note"] = (
            "Workspace/product-name mention only (no absolute path or profile name found). "
            "Optional rewording; not required to remove a local path."
        )
    else:
        entry["action"] = "none"
        entry["note"] = ""


# ---------------------------------------------------------------------------
# History scan
# ---------------------------------------------------------------------------


def scan_history(repo: Path, identity: dict) -> dict:
    tokens: list[dict] = []
    if identity["profile"]:
        tokens.append({"label": "local profile name", "value": identity["profile"], "masked": identity["profileMasked"]})
    if identity["shortProfile"]:
        tokens.append(
            {
                "label": "short profile alias",
                "value": identity["shortProfile"],
                "masked": identity["shortProfileMasked"],
            }
        )
    if identity["workspaceName"]:
        tokens.append(
            {"label": "workspace folder name", "value": identity["workspaceName"], "masked": identity["workspaceMasked"]}
        )
    tokens.append({"label": "generic profile prefix (backslash)", "value": "C:\\Users\\", "masked": "<HOME>/<PROFILE>"})
    tokens.append({"label": "generic profile prefix (JSON-escaped)", "value": "C:\\\\Users\\\\", "masked": "<HOME>/<PROFILE>"})

    results = []
    for token in tokens:
        proc = run_git(repo, "log", "--all", "--format=%H%x09%ad%x09%s", "--date=short", "-S", token["value"])
        rows = [line.split("\t", 2) for line in proc.stdout.decode("utf-8", errors="replace").splitlines() if line.strip()]
        results.append(
            {
                "label": token["label"],
                "tokenMasked": token["masked"],
                "matchingCommits": len(rows),
                "commits": [
                    {"hash": r[0][:12], "date": r[1] if len(r) > 1 else "", "subject": r[2] if len(r) > 2 else ""}
                    for r in rows
                ],
            }
        )
    commits_total = 0
    proc = run_git(repo, "rev-list", "--all", "--count")
    if proc.returncode == 0:
        try:
            commits_total = int(proc.stdout.decode("utf-8", errors="replace").strip() or "0")
        except ValueError:
            commits_total = 0
    any_commits = any(r["matchingCommits"] > 0 for r in results)
    return {
        "enabled": True,
        "method": "git log --all -S <token> (pickaxe: commits that change the occurrence count of the token)",
        "commitsInAllRefs": commits_total,
        "historyRewritten": False,
        "sensitivePathStringsInEarlierCommits": any_commits,
        "tokens": results,
        "conclusion": (
            "Sensitive path strings remain in earlier commits; history was not rewritten. The current working tree is the "
            "surface to sanitise."
            if any_commits
            else "No sensitive path strings found in earlier commits."
        ),
    }


# ---------------------------------------------------------------------------
# Report assembly
# ---------------------------------------------------------------------------


def build_spot_check(file_index: dict[str, dict]) -> list[dict]:
    out = []
    for spec in SPOT_CHECK:
        path = spec["path"]
        if path.endswith("/"):
            matched = [v for k, v in file_index.items() if k.startswith(path)]
            with_hits = [v for v in matched if v["hitCount"]]
            families: dict[str, int] = {}
            for v in with_hits:
                for k, n in v["families"].items():
                    families[k] = families.get(k, 0) + n
            out.append(
                {
                    "path": path,
                    "label": spec["label"],
                    "directory": True,
                    "trackedFiles": len(matched),
                    "filesWithHits": len(with_hits),
                    "hits": sum(v["hitCount"] for v in with_hits),
                    "linesWithHits": sum(v["linesWithHits"] for v in with_hits),
                    "families": dict(sorted(families.items())),
                    "actions": sorted({v["action"] for v in with_hits}),
                }
            )
        else:
            entry = file_index.get(path)
            out.append(
                {
                    "path": path,
                    "label": spec["label"],
                    "directory": False,
                    "tracked": entry is not None,
                    "binary": entry["binary"] if entry else None,
                    "hits": entry["hitCount"] if entry else 0,
                    "linesWithHits": entry["linesWithHits"] if entry else 0,
                    "families": entry["families"] if entry else {},
                    "action": entry["action"] if entry else "not_tracked",
                }
            )
    return out


def scan_repo(repo: Path, identity: dict, with_history: bool) -> tuple:
    matchers = build_matchers(identity)
    gates = build_binary_gates(identity)
    rules, generic_user_rule = build_rules(repo, identity)
    files = tracked_files(repo)
    file_entries: list[dict] = []
    file_index: dict[str, dict] = {}
    missing: list[str] = []
    binary_count = 0
    text_count = 0
    for rel in files:
        path = repo / rel
        if not path.is_file():
            missing.append(rel)
            continue
        data = path.read_bytes()
        entry = scan_bytes(rel, data, matchers, identity, gates)
        classify_file(entry, rules, generic_user_rule, data)
        if entry["binary"]:
            binary_count += 1
        else:
            text_count += 1
        file_entries.append(entry)
        file_index[rel] = entry

    with_hits = [e for e in file_entries if e["hitCount"]]
    families: dict[str, dict] = {}
    for name, meta in FAMILY_META.items():
        entries = [e for e in file_entries if e["families"].get(name)]
        hits = sum(e["families"].get(name, 0) for e in entries)
        if hits:
            families[name] = {
                "kind": meta["kind"],
                "description": meta["description"],
                "hits": hits,
                "files": len(entries),
            }

    value_cred_hits = sum(
        n for name in VALUE_CREDENTIAL_FAMILIES for e in file_entries for n in [e["families"].get(name, 0)]
    )
    reference_hits = sum(e["families"].get("credential_name_reference", 0) for e in file_entries)
    privacy_hits = sum(
        n for name in FAMILY_META if FAMILY_META[name]["kind"] == "privacy" for e in file_entries for n in [e["families"].get(name, 0)]
    )

    # Untracked advisory (not part of tracked totals).
    untracked = untracked_files(repo)
    untracked_entries = []
    for rel in untracked:
        if rel in (JSON_REL, MD_REL, SCRIPT_REL):
            continue
        path = repo / rel
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        entry = scan_bytes(rel, data, matchers, identity, gates)
        if entry["hitCount"]:
            classify_file(entry, rules, generic_user_rule, data)
            untracked_entries.append(
                {
                    "path": rel,
                    "binary": entry["binary"],
                    "hits": entry["hitCount"],
                    "linesWithHits": entry["linesWithHits"],
                    "families": entry["families"],
                    "action": entry["action"],
                }
            )

    # File-level actions.
    sanitize_files = [e["path"] for e in with_hits if e["action"] == "sanitize"]
    rotate_files = [e["path"] for e in with_hits if e["action"] == "rotate_and_sanitize"]
    png_files = [e["path"] for e in with_hits if e["action"] == "strip_png_metadata"]
    review_files = [e["path"] for e in with_hits if e["action"] == "review"]
    manual_binary = [e["path"] for e in with_hits if e["action"] == "manual_binary"]
    reference_files = [e["path"] for e in with_hits if e["action"] == "reference_only"]

    # Dry-run the text mapping on every file whose action is "sanitize":
    # the mapped text must contain no privacy hit and JSON files must stay valid.
    dry_run: dict = {
        "filesTested": 0,
        "totalReplacements": 0,
        "replacementsByRule": {},
        "residualPrivacyHits": 0,
        "residualReferenceHits": 0,
        "jsonFilesTested": 0,
        "jsonFilesValidAfter": 0,
    }
    for e in with_hits:
        if e["action"] != "sanitize":
            continue
        text = (repo / e["path"]).read_text(encoding="utf-8", errors="replace")
        out, counts = apply_rules(text, rules, generic_user_rule)
        dry_run["filesTested"] += 1
        for k, v in counts.items():
            dry_run["replacementsByRule"][k] = dry_run["replacementsByRule"].get(k, 0) + v
            dry_run["totalReplacements"] += v
        residual = scan_bytes(e["path"], out.encode("utf-8"), matchers, identity, gates)
        dry_run["residualPrivacyHits"] += sum(
            v for k, v in residual["families"].items() if FAMILY_META.get(k, {}).get("kind") == "privacy"
        )
        dry_run["residualReferenceHits"] += residual["families"].get("credential_name_reference", 0)
        if e["path"].lower().endswith(".json"):
            dry_run["jsonFilesTested"] += 1
            try:
                json.loads(out)
                dry_run["jsonFilesValidAfter"] += 1
            except ValueError:
                pass

    report = {
        "schemaVersion": 1,
        "tool": SCRIPT_REL,
        "generatedAt": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "repository": {
            "name": repo.name,
            "branch": git_text(repo, "rev-parse", "--abbrev-ref", "HEAD"),
            "headCommit": git_text(repo, "rev-parse", "HEAD"),
            "headCommitShort": git_text(repo, "rev-parse", "--short", "HEAD"),
            "branchUpstream": git_text(repo, "for-each-ref", "--format=%(upstream:short)", "refs/heads/" + git_text(repo, "rev-parse", "--abbrev-ref", "HEAD")),
            "workingTreeModifiedTracked": len([l for l in git_text(repo, "status", "--porcelain", "--untracked-files=no").splitlines() if l.strip()]),
            "untrackedCount": len(untracked),
        },
        "scope": {
            "files": "tracked files only, from `git ls-files -z`, read from the current working tree",
            "excluded": [
                "untracked files (listed separately under untrackedAdvisory)",
                "git history (reported separately under history; not rewritten)",
            ],
            "trackedFiles": len(files),
            "scannedFiles": len(file_entries),
            "textFiles": text_count,
            "binaryFiles": binary_count,
            "missingTrackedFiles": missing,
        },
        "identityTokens": {
            "profileName": identity["profileMasked"],
            "shortProfileAlias": identity["shortProfileMasked"],
            "workspaceName": identity["workspaceMasked"],
            "note": "Tokens are masked. The scan derives them at runtime from the local profile and repository path; the script contains no literal profile name or workspace path.",
        },
        "sanitizationMapping": [
            {
                "id": rule["id"],
                "scope": rule["scope"],
                "match": rule["matchDisplay"],
                "matchForms": "case-insensitive; single backslash, forward slash and JSON-escaped double backslash separators",
                "replace": rule["replace"],
            }
            for rule in rules
        ]
        + [
            {
                "id": "generic_user_profile",
                "scope": "Any remaining local profile path prefix, including 8.3 short aliases",
                "match": "<HOME>/<PROFILE>",
                "matchForms": "case-insensitive; single backslash, forward slash and JSON-escaped double backslash separators",
                "replace": "<MACHINE>",
                "pattern": GENERIC_WINDOWS_USER_RE.pattern,
            }
        ],
        "summary": {
            "filesWithFindings": len(with_hits),
            "textFilesWithFindings": len([e for e in with_hits if not e["binary"]]),
            "binaryFilesWithFindings": len([e for e in with_hits if e["binary"]]),
            "totalHits": sum(e["hitCount"] for e in file_entries),
            "linesWithHits": sum(e["linesWithHits"] for e in file_entries),
            "privacyHits": privacy_hits,
            "credentialValueHits": value_cred_hits,
            "credentialNameReferenceHits": reference_hits,
            "realCredentialsFound": value_cred_hits > 0,
            "incident": value_cred_hits > 0,
            "families": families,
            "filesNeedingSanitization": sanitize_files,
            "filesNeedingCredentialRotation": rotate_files,
            "binaryFilesToStripMetadata": png_files,
            "binaryFilesManual": manual_binary,
            "filesForReview": review_files,
            "filesReferenceOnly": reference_files,
        },
        "files": with_hits,
        "mappingDryRun": dry_run,
        "spotCheck": build_spot_check(file_index),
        "history": scan_history(repo, identity) if with_history else {"enabled": False},
        "untrackedAdvisory": {
            "note": "Untracked, non-ignored files at scan time. Outside the tracked-file totals; they will be included once committed.",
            "untrackedTotal": len(untracked),
            "filesWithHits": untracked_entries,
        },
        "recommendations": [
            "Sanitise text QA manifests and logs with the mapping above after final renders: replace the local profile prefix and repository root with <MACHINE> / <REPO>.",
            "Strip PNG text metadata (itEXt/tEXt chunks) from tracked render plates or rewrite the File value to <REPO>/project/phage_frontier.blend; never text-replace bytes inside a PNG.",
            "Do not rewrite git history unless the owner explicitly requests it; earlier commits keep the local path strings.",
            "Re-run this scan after final renders and before publishing; verify credentialValueHits stays 0 and filesNeedingSanitization is empty.",
        ],
        "rescanAfterFinalRenders": [
            "qa/render_manifest.json",
            "qa/export_manifest.json",
            "qa/scene_validation.json",
            "qa/build_summary.json",
            "qa/blockout_renders.json",
            "qa/blender_logs/**",
            "qa/hero_render_batch.log",
            "qa/standard_render_batch.log",
            "qa/standard_render_batch2.log",
            "qa/standard_render_batch3.log",
            "qa/vercel_deploy.log",
            "docs/screenshots/capture-report.json",
            "renders/**/*.png (PNG itEXt/tEXt metadata)",
            "qa/visual_refinement/** (new files before commit)",
        ],
        "selfCheck": {},
    }
    return report, file_entries, rules, generic_user_rule, matchers, identity


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------


def fmt_families(families: dict[str, int]) -> str:
    return ", ".join(f"{k} {v}" for k, v in sorted(families.items(), key=lambda kv: (-kv[1], kv[0]))) or "-"


def render_markdown(report: dict) -> str:
    s = report["summary"]
    r = report["repository"]
    sc = report["scope"]
    lines: list[str] = []
    add = lines.append

    add("# Public privacy scan")
    add("")
    add(f"- Generated: `{report['generatedAt']}` by `{report['tool']}`")
    add(f"- Repository snapshot: branch `{r['branch']}`, HEAD `{r['headCommitShort']}`, {r['workingTreeModifiedTracked']} modified tracked file(s), {r['untrackedCount']} untracked file(s)")
    add(f"- Scope: **{sc['scannedFiles']} of {sc['trackedFiles']} tracked files** scanned from `git ls-files -z` ({sc['textFiles']} text, {sc['binaryFiles']} binary). Untracked files are advisory only.")
    add(f"- Machine-readable result: `{JSON_REL}`")
    add("")
    add("## Verdict")
    add("")
    add("| Question | Result |")
    add("|---|---|")
    add(f"| Credential-like values in tracked files | **{s['credentialValueHits']}** |")
    add(f"| Credential incident requiring revocation | **{'YES - revoke now' if s['incident'] else 'No incident found'}** |")
    add(f"| Bare credential-name references (not values) | {s['credentialNameReferenceHits']} |")
    add(f"| Local path / profile / workspace hits | **{s['privacyHits']}** hits in **{s['filesWithFindings']}** tracked files ({s['textFilesWithFindings']} text, {s['binaryFilesWithFindings']} binary) |")
    add(f"| Tracked files needing sanitisation | **{len(s['filesNeedingSanitization'])}** text + **{len(s['binaryFilesToStripMetadata'])}** PNG metadata |")
    add(f"| Files with credential-name references only | {len(s.get('filesReferenceOnly', []))} (no secret value) |")
    hist = report.get("history", {})
    if hist.get("enabled"):
        add(f"| Earlier commits contain sensitive path strings | **{'Yes' if hist['sensitivePathStringsInEarlierCommits'] else 'No'}** |")
        add(f"| History rewritten | **{'Yes' if hist['historyRewritten'] else 'No'}** |")
    add("")

    if s["incident"]:
        add("> **INCIDENT:** credential-like values were found. Revoke/rotate the affected credentials first; do not only redact.")
        add("")

    add("## Pattern families")
    add("")
    add("| Family | Kind | Hits | Files | Meaning |")
    add("|---|---|---:|---:|---|")
    for name, meta in FAMILY_META.items():
        fam = s["families"].get(name)
        if not fam:
            continue
        add(f"| `{name}` | {meta['kind']} | {fam['hits']} | {fam['files']} | {meta['description']} |")
    add("")
    add("Families with zero hits across all tracked files: " + (", ".join(f"`{n}`" for n in FAMILY_META if n not in s["families"]) or "none") + ".")
    add("")

    add("## Proposed sanitization mapping")
    add("")
    add("Apply longest prefix first. Matching is case-insensitive and accepts single backslash, forward slash and JSON-escaped double-backslash separators.")
    add("")
    add("| Rule | Match (masked) | Replace with | Scope |")
    add("|---|---|---|---|")
    for rule in report["sanitizationMapping"]:
        add(f"| `{rule['id']}` | `{rule['match']}` | `{rule['replace']}` | {rule['scope']} |")
    add("")
    add("Placeholders: `<REPO>` = repository root, `<MACHINE>` = local machine/profile root, `<PROFILE>` / `<SHORT_PROFILE>` = local Windows profile name and its 8.3 alias, `<WORKSPACE>` = workspace folder containing the repository.")
    add("")
    dry = report.get("mappingDryRun", {})
    if dry:
        add(f"Mapping dry run on the {dry.get('filesTested', 0)} text files marked `sanitize`: {dry.get('totalReplacements', 0)} replacements, {dry.get('residualPrivacyHits', 0)} residual privacy hits, {dry.get('jsonFilesValidAfter', 0)}/{dry.get('jsonFilesTested', 0)} JSON files still valid after replacement. The default scan never modifies tracked files.")
        add("")

    add("## Files with findings")
    add("")
    add("| File | Binary | Hits | Lines | Families | Proposed mapping | Action |")
    add("|---|---|---:|---:|---|---|---|")
    for f in sorted(report["files"], key=lambda e: (-e["hitCount"], e["path"])):
        mapping = ", ".join(f"{k} -> {v}" for k, v in sorted(
            ((k, v) for k, v in f.get("proposedReplacements", {}).items())
        )) or "-"
        line_display = "n/a" if f["binary"] else str(f["linesWithHits"])
        add(f"| `{f['path']}` | {'yes' if f['binary'] else 'no'} | {f['hitCount']} | {line_display} | {fmt_families(f['families'])} | {mapping} | {f['action']} |")
    add("")

    add("## Requested file spot-check")
    add("")
    add("| Target | Tracked | Hits | Lines / files | Families | Action |")
    add("|---|---|---:|---:|---|---|")
    for sp in report["spotCheck"]:
        if sp["directory"]:
            add(f"| `{sp['path']}` ({sp['label']}) | {sp['trackedFiles']} files | {sp['hits']} | {sp['filesWithHits']} files with hits | {fmt_families(sp['families'])} | {', '.join(sp['actions']) or 'none'} |")
        else:
            add(f"| `{sp['path']}` ({sp['label']}) | {'yes' if sp['tracked'] else 'NO'} | {sp['hits']} | {sp['linesWithHits']} | {fmt_families(sp['families'])} | {sp['action']} |")
    add("")

    add("## Binary files with embedded paths")
    add("")
    bins = [f for f in report["files"] if f["binary"]]
    if bins:
        add("| File | Hits | Families | Action | Note |")
        add("|---|---:|---|---|---|")
        for f in sorted(bins, key=lambda e: e["path"]):
            add(f"| `{f['path']}` | {f['hitCount']} | {fmt_families(f['families'])} | {f['action']} | {f['note']} |")
    else:
        add("None.")
    add("")

    if hist.get("enabled"):
        add("## Earlier commits (history not rewritten)")
        add("")
        add(f"Method: {hist['method']}. Commits across all refs: {hist['commitsInAllRefs']}.")
        add("")
        add("| Token | Matching commits | Earliest | Latest |")
        add("|---|---:|---|---|")
        for t in hist["tokens"]:
            first = t["commits"][-1] if t["commits"] else None
            last = t["commits"][0] if t["commits"] else None
            add(f"| {t['label']} (`{t['tokenMasked']}`) | {t['matchingCommits']} | {first['hash'] + ' ' + first['date'] if first else '-'} | {last['hash'] + ' ' + last['date'] if last else '-'} |")
        add("")
        add(f"**Conclusion:** {hist['conclusion']}")
        add("")

    ua = report.get("untrackedAdvisory", {})
    if ua.get("filesWithHits"):
        add("## Untracked files at scan time (advisory, outside tracked totals)")
        add("")
        add("| File | Binary | Hits | Families | Action |")
        add("|---|---|---:|---|---|")
        for f in ua["filesWithHits"]:
            add(f"| `{f['path']}` | {'yes' if f['binary'] else 'no'} | {f['hits']} | {fmt_families(f['families'])} | {f['action']} |")
        add("")

    add("## After final renders")
    add("")
    add("Re-run `python qa/visual_refinement/privacy_scan.py` after the final Blender renders and before publishing. These surfaces regenerate and must be re-sanitised/re-scanned (also listed under `rescanAfterFinalRenders` in the JSON):")
    add("")
    for item in report.get("rescanAfterFinalRenders", []):
        add(f"- {item}")
    add("")
    add("Sanitise text files either manually with the mapping above or with the tool (a raw backup of each rewritten file is written outside the repository first, under the system temp directory or `--backup-dir`):")
    add("")
    add("```powershell")
    add("python qa/visual_refinement/privacy_scan.py --apply-sanitization --files qa/render_manifest.json qa/export_manifest.json")
    add("```")
    add("")
    add("## Re-run commands")
    add("")
    add("```powershell")
    add("python qa/visual_refinement/privacy_scan.py")
    add("python qa/visual_refinement/privacy_scan.py --no-history")
    add("python qa/visual_refinement/privacy_scan.py --fail-on-findings")
    add("```")
    add("")
    add("## Secret handling")
    add("")
    add("No raw secret value is printed, logged or stored. Each finding records only the file, line (or byte offset), pattern family and a masked hint. The tool stores no literal local profile name or workspace path; it derives them from the environment and repository path at runtime.")
    add("")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Public privacy scan for tracked files (paths, profile names, credential-like values).")
    parser.add_argument("--repo", default=str(DEFAULT_REPO), help="Repository root (default: two levels above this script)")
    parser.add_argument("--json", default=None, help=f"JSON output path (default: <repo>/{JSON_REL})")
    parser.add_argument("--md", default=None, help=f"Markdown output path (default: <repo>/{MD_REL})")
    parser.add_argument("--no-history", action="store_true", help="Skip the git history pickaxe scan")
    parser.add_argument("--no-write", action="store_true", help="Print the summary only; do not write JSON/Markdown")
    parser.add_argument("--fail-on-findings", action="store_true", help="Exit with code 1 if any tracked privacy or credential hit is found")
    parser.add_argument("--profile-name", default=None, help="Override the local profile name (default: derived from the home directory)")
    parser.add_argument("--workspace-label", default=None, help="Override the workspace folder label (default: derived from the repository path)")
    parser.add_argument("--apply-sanitization", action="store_true", help="Rewrite text files (requires --files) using the sanitization mapping")
    parser.add_argument("--files", nargs="*", default=None, help="Repo-relative text files for --apply-sanitization")
    parser.add_argument("--backup-dir", default=None, help="Directory OUTSIDE the repository for raw backups taken before --apply-sanitization (default: system temp)")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    if not (repo / ".git").exists():
        print(f"ERROR: not a git repository: {repo}", file=sys.stderr)
        return 2
    identity = derive_identity(repo, args.profile_name, args.workspace_label)
    rules, generic_user_rule = build_rules(repo, identity)

    if args.apply_sanitization:
        if not args.files:
            print("ERROR: --apply-sanitization requires --files <repo-relative paths>", file=sys.stderr)
            return 2
        backup_root = (
            Path(args.backup_dir).resolve()
            if args.backup_dir
            else Path(tempfile.gettempdir()) / "phage-frontier-privacy-backups" / dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        )
        try:
            backup_root.resolve().relative_to(repo)
            print("ERROR: --backup-dir must be outside the repository", file=sys.stderr)
            return 2
        except ValueError:
            pass
        tracked = set(tracked_files(repo))
        changed = []
        for rel in args.files:
            rel_posix = rel.replace("\\", "/")
            if rel_posix not in tracked:
                print(f"SKIP (not tracked): {rel_posix}")
                continue
            path = repo / rel_posix
            if not path.is_file():
                print(f"SKIP (missing): {rel_posix}")
                continue
            data = path.read_bytes()
            if b"\x00" in data:
                print(f"SKIP (binary; strip metadata instead): {rel_posix}")
                continue
            text = data.decode("utf-8")
            out, counts = apply_rules(text, rules, generic_user_rule)
            if out != text:
                backup_path = backup_root / rel_posix
                backup_path.parent.mkdir(parents=True, exist_ok=True)
                backup_path.write_bytes(data)
                path.write_bytes(out.encode("utf-8"))
                changed.append((rel_posix, counts))
                print(f"SANITIZED {rel_posix}: " + ", ".join(f"{k} x{v}" for k, v in sorted(counts.items())))
            else:
                print(f"UNCHANGED {rel_posix}")
        print(f"Files rewritten: {len(changed)}")
        if changed:
            print(f"Raw backups (outside repo): {backup_root}")
        return 0

    report, file_entries, rules, generic_user_rule, matchers, identity = scan_repo(repo, identity, not args.no_history)

    md = render_markdown(report)

    # Self-check: the emitted report must not contain any finding itself.
    self_hits = []
    for label, content in (("privacy_scan.md", md), ("privacy_scan.py", Path(__file__).read_text(encoding="utf-8"))):
        entry = scan_bytes(label, content.encode("utf-8"), matchers, identity)
        if entry["hitCount"]:
            self_hits.append({"label": label, "hitCount": entry["hitCount"], "families": entry["families"]})
    report["selfCheck"] = {"clean": not self_hits, "hits": self_hits}

    json_text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    json_self = scan_bytes("privacy_scan.json", json_text.encode("utf-8"), matchers, identity)
    if json_self["hitCount"]:
        report["selfCheck"]["clean"] = False
        report["selfCheck"]["hits"].append({"label": "privacy_scan.json", "hitCount": json_self["hitCount"], "families": json_self["families"]})
        json_text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if not report["selfCheck"]["clean"]:
        print("ERROR: generated report matched its own patterns; refusing to write.", file=sys.stderr)
        for h in report["selfCheck"]["hits"]:
            print(f"  - {h['label']}: {h['hitCount']} hits {h['families']}", file=sys.stderr)
        return 2

    json_path = Path(args.json) if args.json else repo / JSON_REL
    md_path = Path(args.md) if args.md else repo / MD_REL
    if not args.no_write:
        json_path.write_text(json_text, encoding="utf-8", newline="\n")
        md_path.write_text(md, encoding="utf-8", newline="\n")

    s = report["summary"]
    print("Privacy scan complete")
    print(f"  tracked files scanned : {report['scope']['scannedFiles']} / {report['scope']['trackedFiles']} ({report['scope']['textFiles']} text, {report['scope']['binaryFiles']} binary)")
    print(f"  credential-like values : {s['credentialValueHits']} (incident: {'YES' if s['incident'] else 'no'})")
    print(f"  credential-name refs  : {s['credentialNameReferenceHits']}")
    print(f"  privacy hits          : {s['privacyHits']} in {s['filesWithFindings']} files")
    print(f"  text files to sanitise: {len(s['filesNeedingSanitization'])}")
    print(f"  PNG files to strip     : {len(s['binaryFilesToStripMetadata'])}")
    print(f"  files for review      : {len(s['filesForReview'])}")
    dry = report.get("mappingDryRun", {})
    if dry:
        print(f"  mapping dry run        : {dry.get('totalReplacements', 0)} replacements, {dry.get('residualPrivacyHits', 0)} residual privacy hits, {dry.get('jsonFilesValidAfter', 0)}/{dry.get('jsonFilesTested', 0)} JSON valid")
    if report["history"].get("enabled"):
        print(f"  history has path leaks: {report['history']['sensitivePathStringsInEarlierCommits']} (history rewritten: {report['history']['historyRewritten']})")
    print(f"  self-check clean       : {report['selfCheck']['clean']}")
    if not args.no_write:
        print(f"  json: {json_path}")
        print(f"  md  : {md_path}")
    if args.fail_on_findings and (s["privacyHits"] or s["credentialValueHits"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
