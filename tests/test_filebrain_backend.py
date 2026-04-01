import asyncio
from pathlib import Path

import pytest

from integration import run_pipeline


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DOCS = ROOT / "sample_docs"


def test_auto_backend_prefers_mcp_when_available(monkeypatch: pytest.MonkeyPatch) -> None:
    mcp_script = Path(r"D:\opencode1\file_brain_mcp.py")
    if not mcp_script.is_file():
        pytest.skip("file_brain_mcp.py not found on this machine")

    monkeypatch.setenv("FILEBRAIN_BACKEND", "auto")
    monkeypatch.setenv("FILEBRAIN_MCP_SCRIPT", str(mcp_script))

    result = asyncio.run(
        run_pipeline(
            "Project Alpha 的缓存策略是什么？",
            SAMPLE_DOCS,
            top_k=5,
            fresh_index=True,
        )
    )

    assert result.ok
    assert "File Brain backend: mcp" in result.note
    assert len(result.hits) > 0
    assert any("project_alpha.md" in h.get("source", "").lower() for h in result.hits)


def test_auto_backend_falls_back_to_direct_when_mcp_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FILEBRAIN_BACKEND", "auto")
    monkeypatch.setenv("FILEBRAIN_MCP_SCRIPT", r"D:\not-exists\file_brain_mcp.py")

    result = asyncio.run(
        run_pipeline(
            "Project Alpha 的缓存策略是什么？",
            SAMPLE_DOCS,
            top_k=5,
            fresh_index=True,
        )
    )

    assert result.ok
    assert "File Brain backend: direct" in result.note
    assert "已回退直连模式" in result.note
    assert len(result.hits) > 0
    assert any("project_alpha.md" in h.get("source", "").lower() for h in result.hits)
