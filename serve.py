"""
简易 Web：展示检索命中 + SplitMind 最终输出。

  python serve.py
  python serve.py --port 8765 --knowledge-dir "D:\\notes"
"""

from __future__ import annotations

import argparse
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from integration import default_filebrain_root, default_splitmind_root, run_pipeline

STATIC = Path(__file__).resolve().parent / "static"


class RunBody(BaseModel):
    question: str = Field(..., min_length=1)
    top_k: int = Field(5, ge=1, le=30)
    fresh: bool = True


def create_app(knowledge_dir: Path) -> FastAPI:
    app = FastAPI(title="File Brain × SplitMind Demo", version="0.1.0")

    if STATIC.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")

    @app.get("/", response_class=HTMLResponse)
    async def index():
        index_html = STATIC / "index.html"
        if not index_html.is_file():
            return HTMLResponse(
                "<p>缺少 static/index.html</p>",
                status_code=500,
            )
        return HTMLResponse(index_html.read_text(encoding="utf-8"))

    @app.get("/api/health")
    async def health():
        # 找不到兄弟仓库时，root 函数会抛 RuntimeError 并给出设置指引；
        # 健康检查不应该因此 500，所以这里降级成一条说明。
        def _root_or_hint(resolver):
            try:
                return str(resolver())
            except RuntimeError as exc:
                return f"not found: {exc}"

        return {
            "ok": True,
            "knowledge_dir": str(knowledge_dir.resolve()),
            "filebrain_root": _root_or_hint(default_filebrain_root),
            "splitmind_root": _root_or_hint(default_splitmind_root),
        }

    @app.post("/api/run")
    async def api_run(body: RunBody):
        r = await run_pipeline(
            body.question,
            knowledge_dir,
            top_k=body.top_k,
            fresh_index=body.fresh,
        )
        if not r.ok:
            raise HTTPException(status_code=500, detail=r.error or "pipeline failed")
        return {
            "question": r.question,
            "index_stats": r.index_stats,
            "hits": r.hits,
            "citations": r.citations,
            "extracted_facts": r.extracted_facts,
            "final_result": r.final_result,
            "success": r.success,
            "execution_time": r.execution_time,
            "providers_used": r.providers_used,
            "note": r.note,
            "privacy_demo": r.privacy_demo,
        }

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="File Brain × SplitMind 简易 Web")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--knowledge-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "sample_docs",
        help="作为知识库的目录（会先索引再检索）",
    )
    args = parser.parse_args()

    if not args.knowledge_dir.is_dir():
        raise SystemExit(f"知识库目录不存在: {args.knowledge_dir}")

    import uvicorn

    app = create_app(args.knowledge_dir)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
