# Implementation status (checkpoint)

Last updated: 2026-10-09. All seven planned phases have a working implementation, plus follow-ups 2–4 (progress/cancellation, semantic search, OAuth). See
[docs/CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) for per-feature status and
[docs/VERIFICATION.md](docs/VERIFICATION.md) for evidence.

## Done

| Phase | Result |
|---|---|
| 1. Setup & matrix | uv project; CLI catalog generated from official docs (115 commands, `scripts/gen_cli_catalog.py`); capability matrix; CLI coverage table (`scripts/gen_cli_coverage.py`) |
| 2. Vault core | Safe filesystem layer (confinement, atomic writes, ETags, backups, trash, op log, rollback); Markdown parser; incremental index; search; edits; 94-tool MCP server; stdio + HTTP |
| 3. CLI & bridge | Catalog-validated CLI adapter with risk policy; TypeScript bridge plugin (public API only) + contract tests |
| 4. Core plugins etc. | Every current core plugin mapped (data and/or native control); Canvas (JSON Canvas 1.0); Bases (structure + native query); tasks; templates; daily/unique/periodic notes; workspace |
| 5. OpenAI extensions | Global/thread/file entrypoints, quick action, deep links, structured settings, onboarding skill, display modes, mentions, model context, messages, file opening, resource read/representation/subscriptions/writes, extended forms over MRTR; TS app with browser e2e |
| 6. Headless & community | `ob` adapter (Sync/Publish, no credentials, conflict guard); registry for Dataview, Tasks, Templater, Periodic Notes |
| 7. Verification & docs | 134 Python tests + browser e2e; README, user guide, architecture, troubleshooting, verification; install scripts; examples; CI (3 OSes) |

## Official Obsidian Connector (bundled)

- Obsidian's official Connector skills `obsidianmd/obsidian-skills` **1.2.3** (`a53f591`, MIT) live in `plugin/skills/`, pinned by sha256 in `plugin/vendor/obsidian-skills.lock.json`.
- To update: `git clone https://github.com/obsidianmd/obsidian-skills /tmp/os && git -C /tmp/os checkout <tag> && uv run python scripts/sync_obsidian_skills.py /tmp/os --tag <tag>`, then bump the plugin version in the three manifests.
- The CLI catalog tracks obsidian-help @ `1a4e17c` (adds `heading=` to append/prepend).

## Known gaps / unresolved

- 🟡 Not yet run against a real Obsidian app, Sync/Publish account, Headless login, or ChatGPT host (see VERIFICATION.md, items 1–5).
- Legacy (pre-2026) `openai/elicitation/create` path in `choose_notes` is untested: the SDK has no client for it.
- The unique-note config file name/default and the attachment-folder key are undocumented assumptions with fallbacks.

## Next steps (in order)

1. Run VERIFICATION.md items 1–5 locally and record results in this file; fix anything that differs.
2. ~~Add MCP progress notifications for batch edits and Headless runs.~~ Done: progress plus cancellation (batch rollback, `ob` kill).
3. ~~Optional: an embedding provider behind `semantic_search`.~~ Done: OpenAI-compatible endpoint, local by default, explicit remote opt-in, exclusions, incremental cache.
4. ~~Optional: OAuth for remote multi-user deployments.~~ Done: resource-server OAuth (introspection), per-user vaults, admins, read-only scope.

## How to resume

```sh
uv sync && uv run pytest -q
npm --prefix app ci && npm --prefix bridge-plugin ci
```

Regenerate the source-derived files after Obsidian docs change:

```sh
git clone --depth 1 https://github.com/obsidianmd/obsidian-help /tmp/obsidian-help
uv run python scripts/gen_cli_catalog.py /tmp/obsidian-help
uv run python scripts/gen_cli_coverage.py
```
