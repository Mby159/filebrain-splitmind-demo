# Changelog

All notable changes to this demo are documented in this file.

## v0.1.0 - 2026-03-31

### Added

- MCP-first backend flow for File Brain with automatic fallback to direct mode.
- Backend mode switch: `auto` / `mcp` / `direct` in CLI and web startup path.
- One-click PowerShell startup script: `start.ps1`.
- Backend regression tests for MCP path and fallback path.
- GitHub Actions CI workflow for tests + direct-mode CLI smoke run.
- Bilingual documentation:
  - `README.md` (English)
  - `README_CN.md` (Chinese)

### Changed

- Default workspace integration paths now point to:
  - `D:\codex1\projects\file-brain`
  - `D:\codex1\projects\splitmind`
- Demo runtime indexing behavior isolated for MCP subprocess execution.

### Notes

- The demo works with and without online model API keys.
- Without API keys, the pipeline runs in local/offline-friendly mode.
