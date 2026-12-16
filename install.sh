#!/usr/bin/env bash
#
# install.sh — drop the global Claude Code layer into ~/.claude/
#
# Idempotent. Backs up anything it would overwrite to <file>.bak-<timestamp>, and leaves
# symlinked files and folders alone.
#
# Usage: ./install.sh [--merge-settings | --overwrite-settings]
#
# An existing settings.json is left alone unless a flag says otherwise (see usage() below).
# The team plugins are installed with the `claude plugin` CLI.
#
# After running this, configure per-project rules with:  /project-init
#
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_DIR="${HOME}/.claude"
STAMP="$(date +%Y%m%d-%H%M%S)"

# Marketplaces are added before plugins: a fresh machine doesn't have the official one
# registered until Claude Code's first interactive launch. The last entry is this clone:
# the guardrails plugin loads from it, so the clone has to stay where it is.
MARKETPLACES=(
  anthropics/claude-plugins-official
  JuliusBrussee/caveman
  thedotmack/claude-mem
  "${REPO_DIR}"
)
PLUGINS=(
  superpowers@claude-plugins-official
  feature-dev@claude-plugins-official
  frontend-design@claude-plugins-official
  caveman@caveman
  claude-mem@thedotmack
  guardrails@claude-setup
)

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

install_copy() {
  # install_copy() <src> <dest> — back dest up, then replace it with a copy of src
  local src="$1" dest="$2"
  backup "$dest" || return 0
  rm -rf "$dest"
  cp -R "$src" "$dest"
  say "installed $(basename "$dest")"
}

usage() {
  cat <<'EOF'
Usage: ./install.sh [--merge-settings | --overwrite-settings]

Installs the global CLAUDE.md, the skills, and the team plugins (via the claude CLI).

An existing ~/.claude/settings.json is left untouched unless you pass:
  --merge-settings      force the plan-first guardrails (defaultMode=plan, bypass disabled)
                        into it and add the template's env defaults you haven't set
                        (claude-mem telemetry off), keeping everything else, including your
                        allow/ask/deny rules and your own env values. Needs jq.
  --overwrite-settings  replace it with the template (the old one is backed up)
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
install_copy "${REPO_DIR}/global/CLAUDE.md" "${CLAUDE_DIR}/CLAUDE.md"

# --- skills: standards, /project-init, /explain-setup -------------------------
head "global/skills/* + skills/* -> ~/.claude/skills/"
for item in "${REPO_DIR}"/global/skills/* "${REPO_DIR}"/skills/*; do
  install_copy "$item" "${CLAUDE_DIR}/skills/$(basename "$item")"
done

# --- settings.json (left alone by default; flags force guardrails or overwrite)
head "settings.json"
SETTINGS="${CLAUDE_DIR}/settings.json"
TEMPLATE="${REPO_DIR}/settings/settings.json.template"
# template permission scalars (defaultMode, disableBypassPermissionsMode) win; template lists are
# added to yours; template env vars are added only where you haven't set them, so your values win
GUARDRAIL_MERGE='
  .[0] as $cur | .[1] as $tpl | $cur
  | .permissions = (($cur.permissions // {})
      + ($tpl.permissions | with_entries(select(.value | type != "array"))))
  | reduce ($tpl.permissions | to_entries[] | select(.value | type == "array") | .key) as $k (.;
      .permissions[$k] = (($cur.permissions[$k] // [])
        + ($tpl.permissions[$k] - ($cur.permissions[$k] // []))))
  | if $tpl.env then .env = ($tpl.env + ($cur.env // {})) else . end'
if [ -L "${SETTINGS}" ]; then
  say "settings.json is a symlink — leaving it alone. To apply the plan-first guardrails,"
  say "merge this into the file it points to by hand:"
  printf '\n'; sed 's/^/      /' "${TEMPLATE}"; printf '\n'
elif [ ! -e "${SETTINGS}" ]; then
  cp "${TEMPLATE}" "${SETTINGS}"
  say "installed settings.json (plan-mode default, bypass disabled, claude-mem telemetry off)"
elif [ "${SETTINGS_FLAG}" = "--overwrite-settings" ]; then
  backup "${SETTINGS}"
  cp "${TEMPLATE}" "${SETTINGS}"
  say "replaced settings.json with the template (plan-mode default, bypass disabled, claude-mem telemetry off)"
elif [ "${SETTINGS_FLAG}" = "--merge-settings" ]; then
  if merged="$(jq -s "${GUARDRAIL_MERGE}" "${SETTINGS}" "${TEMPLATE}")" && [ -n "${merged}" ]; then
    backup "${SETTINGS}"
    printf '%s\n' "${merged}" > "${SETTINGS}"
    say "merged the plan-first guardrails and missing env defaults into your settings.json (everything else kept)"
  else
    say "jq merge failed — is ~/.claude/settings.json valid JSON? Merge this in by hand:"
    printf '\n'; sed 's/^/      /' "${TEMPLATE}"; printf '\n'
  fi
else
  say "left your existing settings.json untouched. To apply the plan-first guardrails, re-run"
  say "with --merge-settings (keeps your settings) or --overwrite-settings (replaces the file)"
fi

# --- plugins (a settings entry only enables a plugin; the CLI downloads it) --
head "plugins"
if command -v claude >/dev/null 2>&1; then
  for source in "${MARKETPLACES[@]}"; do
    if out="$(claude plugin marketplace add "${source}" 2>&1)"; then
      say "marketplace ready: ${source}"
    else
      say "FAILED to add marketplace ${source}:"
      printf '%s\n' "${out}" | sed 's/^/      /'
    fi
  done
  for plugin in "${PLUGINS[@]}"; do
    if out="$(claude plugin install "${plugin}" 2>&1)"; then
      say "plugin ready: ${plugin}"
    else
      say "FAILED to install ${plugin}:"
      printf '%s\n' "${out}" | sed 's/^/      /'
    fi
  done
else
  say "claude CLI not on PATH — install Claude Code, then run:"
  for source in "${MARKETPLACES[@]}"; do say "  claude plugin marketplace add ${source}"; done
  for plugin in "${PLUGINS[@]}"; do say "  claude plugin install ${plugin}"; done
fi
if ! command -v python3 >/dev/null 2>&1; then
  say "note: python3 is not on PATH. The guardrails branch check needs it; without it the"
  say "hook can't start and blocks nothing."
fi

head "Done"
say "1. Restart Claude Code so it picks up ~/.claude/CLAUDE.md, the skills, and the plugins."
say "2. Check the plugins loaded:  claude plugin list"
say "3. To explore this package interactively, run:  /explain-setup"
say "4. In any repo, run:  /project-init  — to generate that project's .claude/CLAUDE.md"
say "5. See docs/plugins.md and docs/mcp-servers.md for optional extras."
printf '\n'
