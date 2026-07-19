# Arcalea Public Claude Plugins

A public plugin marketplace for [Claude Code](https://claude.ai/claude-code) from Arcalea.

## Install this marketplace

1. Add the marketplace:
   ```
   /plugin marketplace add arcalea-llc/public-claude-plugins
   ```

2. Install a plugin:
   ```
   /plugin install token-tracker@arcalea-public
   ```

## Plugins

### hermes-tweet

Native Hermes Agent X/Twitter plugin for read-first social research and approval-gated publishing workflows.

Install with `/plugin install hermes-tweet@arcalea-public`.

**Features:**
- Public thread and account research workflows
- X/Twitter search, read, and monitoring summaries through Xquik
- Draft-first publishing guidance with explicit action gating
- Runtime safety checks for API-backed reads and write actions

See [Xquik-dev/hermes-tweet](https://github.com/Xquik-dev/hermes-tweet) for details.
Xquik is an independent third-party service. Not affiliated with X Corp.
"Twitter" and "X" are trademarks of X Corp.

### token-tracker

Track Claude Code token usage in a local SQLite database and visualize it with an interactive D3.js dashboard.

**Features:**
- Per-session, per-turn, and per-tool token tracking
- Interactive D3.js dashboard with cost breakdowns by model and token type
- Auto-starts via bundled MCP server - no manual setup needed
- Persistent worker daemon that survives session restarts

![Token Tracker Dashboard](plugins/token-tracker/assets/dashboard-screenshot.png)

See [plugins/token-tracker/README.md](plugins/token-tracker/README.md) for details.
