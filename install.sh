#!/usr/bin/env bash
#
# install.sh — drop the global Claude Code layer into ~/.claude/
#
# Idempotent. Backs up anything it would overwrite to <file>.bak-<timestamp>.
#
# Usage: ./install.sh [--merge-settings | --overwrite-settings]
#
# An existing settings.json gets the team plugin keys merged in and its permissions left
# alone — unless a flag says otherwise (see usage() below).
#
# After running this, configure per-project rules with:  /project-init
#
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_DIR="${HOME}/.claude"
STAMP="$(date +%Y%m%d-%H%M%S)"

say()  { printf '  %s\n' "$*"; }
head() { printf '\n== %s ==\n' "$*"; }

backup() {
  # backup() <path> — if path exists and is not a symlink, copy it aside
  local target="$1"
  if [ -e "$target" ] && [ ! -L "$target" ]; then
    cp -R "$target" "${target}.bak-${STAMP}"
    say "backed up existing $(basename "$target") -> $(basename "$target").bak-${STAMP}"
  elif [ -L "$target" ]; then
    say "note: $target is a symlink — leaving it in place, not overwriting"
    return 1
  fi
  return 0
}

usage() {
  cat <<'EOF'
Usage: ./install.sh [--merge-settings | --overwrite-settings]

How an existing ~/.claude/settings.json is handled:
  (no flag)             merge the team plugins; leave your permissions untouched
  --merge-settings      merge the team plugins AND force the plan-first guardrails
                        (defaultMode=plan, bypass disabled). Keeps your other settings
                        and your allow/ask/deny rules. Needs jq.
  --overwrite-settings  replace settings.json with the template (old one is backed up)
EOF
}

SETTINGS_FLAG=""
for arg in "$@"; do
  case "$arg" in
    --merge-settings|--overwrite-settings)
      if [ -n "$SETTINGS_FLAG" ] && [ "$SETTINGS_FLAG" != "$arg" ]; then
        printf 'error: pass only one of --merge-settings / --overwrite-settings\n\n' >&2
        usage >&2
        exit 1
      fi
      SETTINGS_FLAG="$arg"
      ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'error: unknown option: %s\n\n' "$arg" >&2; usage >&2; exit 1 ;;
  esac
done

if [ "$SETTINGS_FLAG" = "--merge-settings" ] && ! command -v jq >/dev/null 2>&1; then
  printf 'error: --merge-settings needs jq — install it, or use --overwrite-settings\n' >&2
  exit 1
fi

head "Claude Code team setup"
say "repo:   ${REPO_DIR}"
say "target: ${CLAUDE_DIR}"
mkdir -p "${CLAUDE_DIR}/skills"

# --- global CLAUDE.md ---------------------------------------------------------
head "global/CLAUDE.md -> ~/.claude/CLAUDE.md"
if backup "${CLAUDE_DIR}/CLAUDE.md"; then
  cp "${REPO_DIR}/global/CLAUDE.md" "${CLAUDE_DIR}/CLAUDE.md"
  say "installed global CLAUDE.md"
fi

# --- standards skills ---------------------------------------------------------
head "global/skills/* -> ~/.claude/skills/"
for item in "${REPO_DIR}"/global/skills/*; do
  name="$(basename "$item")"
  dest="${CLAUDE_DIR}/skills/${name}"
  backup "$dest" || true
  rm -rf "$dest"
  cp -R "$item" "$dest"
  say "installed ${name}"
done

# --- /project-init skill ------------------------------------------------------
head "skills/project-init -> ~/.claude/skills/project-init"
dest="${CLAUDE_DIR}/skills/project-init"
backup "$dest" || true
rm -rf "$dest"
cp -R "${REPO_DIR}/skills/project-init" "$dest"
say "installed /project-init skill (run it inside any repo)"

# --- /explain-setup skill -----------------------------------------------------
head "skills/explain-setup -> ~/.claude/skills/explain-setup"
dest="${CLAUDE_DIR}/skills/explain-setup"
backup "$dest" || true
rm -rf "$dest"
cp -R "${REPO_DIR}/skills/explain-setup" "$dest"
say "installed /explain-setup skill (interactive tour of this package)"

# --- settings.json (merge by default; flags force guardrails or overwrite) ----
head "settings.json"
TEMPLATE="${REPO_DIR}/settings/settings.json.template"
PLUGIN_MERGE='
  .[0] as $cur | .[1] as $tpl | $cur
  | .extraKnownMarketplaces = (($cur.extraKnownMarketplaces // {}) + $tpl.extraKnownMarketplaces)
  | .enabledPlugins         = (($cur.enabledPlugins         // {}) + $tpl.enabledPlugins)'
# template permission keys win; allow/ask/deny keep your rules and gain any the template adds
GUARDRAIL_MERGE='
  | .permissions = (($cur.permissions // {}) + ($tpl.permissions | del(.allow, .ask, .deny)))
  | reduce ("allow", "ask", "deny") as $k (.;
      .permissions[$k] = (($cur.permissions[$k] // [])
        + (($tpl.permissions[$k] // []) - ($cur.permissions[$k] // []))))'
if [ ! -e "${CLAUDE_DIR}/settings.json" ]; then
  cp "${TEMPLATE}" "${CLAUDE_DIR}/settings.json"
  say "installed settings.json (plan-mode default, bypass disabled, team plugins enabled)"
elif [ "${SETTINGS_FLAG}" = "--overwrite-settings" ]; then
  backup "${CLAUDE_DIR}/settings.json" || true
  cp "${TEMPLATE}" "${CLAUDE_DIR}/settings.json"
  say "replaced settings.json with the template (plan-mode default, bypass disabled, team plugins enabled)"
elif command -v jq >/dev/null 2>&1; then
  filter="${PLUGIN_MERGE}"
  if [ "${SETTINGS_FLAG}" = "--merge-settings" ]; then
    filter="${PLUGIN_MERGE}${GUARDRAIL_MERGE}"
  fi
  if merged="$(jq -s "${filter}" "${CLAUDE_DIR}/settings.json" "${TEMPLATE}")" && [ -n "${merged}" ]; then
    backup "${CLAUDE_DIR}/settings.json" || true
    printf '%s\n' "${merged}" > "${CLAUDE_DIR}/settings.json"
    if [ "${SETTINGS_FLAG}" = "--merge-settings" ]; then
      say "merged team plugins + plan-first guardrails into your settings.json"
      say "kept: your other settings and your allow/ask/deny rules"
    else
      say "merged team marketplaces + enabled plugins into your settings.json"
      say "left untouched: your permissions block — re-run with --merge-settings to force the"
      say "  plan-first guardrails, or --overwrite-settings to replace the file with the template"
    fi
  else
    say "jq merge failed — merge these keys into ~/.claude/settings.json by hand:"
    printf '\n'; sed 's/^/      /' "${TEMPLATE}"; printf '\n'
  fi
else
  say "you already have ~/.claude/settings.json and jq is not installed — NOT modifying it."
  say "merge these keys into it by hand, or re-run with --overwrite-settings:"
  printf '\n'; sed 's/^/      /' "${TEMPLATE}"; printf '\n'
fi

head "Done"
say "1. Restart Claude Code so it picks up ~/.claude/CLAUDE.md and the skills."
say "2. On first launch, accept the prompt to install the team plugins"
say "   (superpowers, feature-dev, frontend-design, caveman, claude-mem)."
say "3. To explore this package interactively, run:  /explain-setup"
say "4. In any repo, run:  /project-init  — to generate that project's .claude/CLAUDE.md"
say "5. See docs/plugins.md and docs/mcp-servers.md for optional extras."
printf '\n'
