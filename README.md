# File Brain x SplitMind Demo

English | [中文](./README_CN.md)

MCP-first integration demo:

- Prefer `file-brain` via MCP.
- Automatically fallback to direct Python integration when MCP is unavailable.
- If File Brain or SplitMind are not importable, use a built-in local text-search/offline answer fallback.
- Works with and without online model API keys.

## Quick Demo

From this repository root:

```bash
python cli.py run --mode auto --question "Project Alpha 的缓存策略是什么？"
```

Expected:

- backend mode shown in output (`mcp` or `direct`)
- retrieved hits from `sample_docs`
- final answer + extracted facts + citations
- privacy analysis summary

## What This Demo Shows

1. Index local docs with File Brain.
2. Retrieve relevant context for a question.
3. Run SplitMind flow (or offline fallback) and return:
   - answer
   - extracted facts
   - citations
   - local privacy analysis summary

## Requirements

- Python 3.11+
- Windows PowerShell only if you use `start.ps1`; CLI/Web also run on Linux/macOS/Termux/Ubuntu.

Install dependencies:

```bash
pip install -r requirements.txt
```

## 3-Minute Start

From this repository root:

1. Run once in CLI:

```bash
python cli.py run --mode auto
```

2. Start web app:

```bash
python cli.py serve --mode auto --port 8765
```

On Windows PowerShell you can also use:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Mode auto -Port 8765
```

3. Open:

`http://127.0.0.1:8765`

## Backend Modes

- `auto` (recommended): try MCP first, fallback to direct mode.
- `mcp`: force MCP only (fails if MCP is unavailable).
- `direct`: force direct Python integration.

Examples:

```bash
python cli.py run --mode auto
python cli.py run --mode mcp --question "Project Alpha 的缓存策略是什么？"
python cli.py run --mode direct --question "Project Alpha 的缓存策略是什么？"
python cli.py serve --mode auto --port 8765
```

## Environment Variables

- `FILEBRAIN_BACKEND`: `auto` / `mcp` / `direct`
- `FILEBRAIN_MCP_SCRIPT`: path to `file_brain_mcp.py`. If unset, the demo auto-detects a sibling `../file-brain-mcp` checkout (`src/file_brain_mcp.py`); if that is missing too it raises an error telling you to set this variable. (The old default was a hardcoded `D:\opencode1\file_brain_mcp.py` that only existed on one machine.)
- `FILEBRAIN_ROOT`: File Brain project root. If unset, the demo auto-detects a sibling `../File-Brain` checkout; otherwise it raises an error instead of falling back to a path from another machine.
- `SPLITMIND_ROOT`: SplitMind project root. If unset, the demo auto-detects a sibling `../SplitMind` checkout; otherwise it raises an error.

## Notes About API Keys

- If `OPENAI_API_KEY`, `KIMI_API_KEY`, and `ANTHROPIC_API_KEY` are all missing:
  - demo still runs
  - output uses local/offline fallback behavior

## Troubleshooting

1. MCP mode returns no useful hits:
   - run `--mode direct` to confirm docs and pipeline are fine
   - verify `FILEBRAIN_MCP_SCRIPT` points to a working script

2. Import/path errors:
   - either place sibling checkouts next to this repo:
     - `../File-Brain`
     - `../SplitMind`
   - or set `FILEBRAIN_ROOT` / `SPLITMIND_ROOT` explicitly.
   - If those projects or their heavy dependencies are unavailable, the demo still runs with built-in offline fallback.

3. Web not reachable:
   - verify port is free
   - restart with another port, e.g. `-Port 8777`

## Quick Test

```bash
python -m pytest -q tests/test_filebrain_backend.py
```

Expected:

- `1 passed, 1 skipped` when MCP script is not available.
- `2 passed` when MCP script is available.
