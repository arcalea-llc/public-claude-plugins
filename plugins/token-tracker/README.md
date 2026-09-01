# token-tracker

Track Claude Code token usage in a local SQLite database and visualize it with an interactive D3.js dashboard that auto-starts with the plugin.

![Token Tracker Dashboard](assets/dashboard-screenshot.png)

## How It Works

The plugin uses a **two-process architecture** similar to claude-mem:

- **STDIO MCP server** (`mcp-server.py`) — ephemeral, per-session. Claude Code starts it via `.mcp.json`. It spawns the worker daemon if not already running, registers MCP tools, and proxies tool calls to the worker via HTTP.
- **Worker daemon** (`worker.py`) — persistent, survives across Claude Code session restarts. Owns the SQLite database, serves the D3.js dashboard, and exposes the ingest API on a fixed port (`47700` by default, configurable via `TOKEN_TRACKER_PORT` env var). Managed via a PID file to prevent duplicates.

A **Stop hook** fires after every assistant turn, parses the session transcript to extract token usage (input, output, cache read, cache creation), and POSTs the events to the worker's ingest endpoint.

## Quick Start

1. **Install the plugin** — add the marketplace with `/plugin marketplace add arcalea-llc/public-claude-plugins`, then `/plugin install token-tracker@arcalea-public`. Everything starts automatically.
2. **Ask Claude** "show me my token usage" or "open the token dashboard" — it will use the MCP tools to give you the URL.
3. **Open the dashboard** in your browser to see interactive charts, session tables, and drill-down views.

## Dashboard Features

- **Summary cards** — Total tokens, estimated cost, input/output/cache breakdowns, session counts
- **Time-series chart** — Stacked area chart filterable by day (default), week, month, quarter, all-time
- **Token type donut** — Visual breakdown of input vs output vs cache
- **Top tools chart** — Which tools consume the most tokens
- **Model charts** — Tokens and estimated cost per model version (Opus 4.8, Fable 5.1, ...), as a donut and a stacked area over time
- **Sessions table** — Click to expand and see individual turn/tool events
- **Auto-refresh** — Updates every 30 seconds
- **Loading overlay** — Shown while a period change is fetching (longer ranges can take a while); silent auto-refreshes don't show it

## Model Versions & Pricing

Every event stores the raw model ID reported by Claude Code. For display and pricing the ID is
normalized to a canonical key: provider prefixes (`us.anthropic.`), Bedrock suffixes (`-v1:0`),
Vertex `@date` markers, `[1m]` context tags and trailing `-YYYYMMDD` dates are stripped, so
`claude-haiku-4-5-20251001` and `claude-haiku-4-5` are one series labelled **Haiku 4.5**.

Prices live in [`pricing.json`](pricing.json) (USD per million tokens):

- `models` — one row per canonical model ID. The longest key that matches the event's model
  (exactly, or as a `-`-delimited prefix) wins, so `claude-opus-4` does not swallow `claude-opus-4-8`.
- `families` — fallback for a `fable` / `mythos` / `opus` / `sonnet` / `haiku` version with no
  explicit row. Anything else (e.g. a local model) is priced at the `sonnet` family rate.

`cache_creation` assumes the 5-minute cache TTL (1.25× input). If your sessions run on the
1-hour TTL, cache writes cost 2× input; adjust with an override.

To override or extend prices without editing the plugin, create `~/.claude/token-tracker/pricing.json`
with the same shape. It is merged per key on top of the shipped table when the worker starts
(restart it with the `restart_worker` MCP tool). The legacy flat shape
`{"opus": {...}, "sonnet": {...}}` is still accepted and treated as `families`.

```json
{
  "models": {
    "claude-opus-5": {"input": 5.0, "output": 25.0, "cache_read": 0.50, "cache_creation": 10.0}
  }
}
```

Chart colors follow the model family (one hue each) with a lighter shade for newer versions;
versions older than the three most recent share the darkest shade with a stripe texture.

## Running a Test Instance

To try a modified checkout against your real data without disturbing the worker Claude Code
is using, start a second worker in dev mode on another port. It reads the same database but
leaves the PID file and `dashboard_port` untouched, so hooks keep posting to the live worker.

```bash
TOKEN_TRACKER_PORT=47799 ~/.claude/token-tracker/venv/bin/python plugins/token-tracker/scripts/worker.py --dev
# then open http://localhost:47799
```

Unit tests for model classification and pricing need only the standard library:

```bash
python3 -m unittest discover -s plugins/token-tracker/tests
```

## Plugin Structure

```
token-tracker/
├── .claude-plugin/plugin.json   # Plugin metadata
├── .mcp.json                    # STDIO MCP server definition (auto-starts)
├── hooks/hooks.json             # Stop hook for transcript parsing
├── pricing.json                 # Per-model-version prices (USD / 1M tokens)
├── tests/
│   └── test_model_pricing.py    # Model normalization + pricing lookup tests
├── scripts/
│   ├── mcp-server.py            # Ephemeral STDIO MCP proxy (spawns worker)
│   ├── worker.py                # Persistent daemon (DB + HTTP dashboard)
│   └── token_tracker.py         # Stop hook (thin HTTP client)
├── assets/
│   └── dashboard.html           # D3.js dashboard
├── skills/token-tracker/
│   └── SKILL.md                 # Skill instructions for Claude
└── README.md
```

## Prerequisites

- **Python 3.9+** (compatible with macOS system Python)
- **fastapi + uvicorn** — auto-installed into a venv at `~/.claude/token-tracker/venv/`
