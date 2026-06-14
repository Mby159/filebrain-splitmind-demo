"""
统一入口：CLI 跑一遍 或 启动 Web。

  python cli.py run
  python cli.py run --question "..." --knowledge-dir sample_docs
  python cli.py serve --port 8765
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path


def _ensure_utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _cmd_run(args: argparse.Namespace) -> None:
    from integration import run_pipeline

    kd = Path(args.knowledge_dir)
    if not kd.is_dir():
        raise SystemExit(f"知识库目录不存在: {kd}")

    async def _():
        r = await run_pipeline(
            args.question,
            kd,
            top_k=args.top_k,
            fresh_index=args.fresh,
        )
        if not r.ok:
            raise SystemExit(r.error or "pipeline failed")
        print("=== File Brain：索引 ===\n")
        print(r.index_stats)
        print("\n=== 检索命中 ===\n")
        for j, h in enumerate(r.hits[:10], 1):
            print(f"  [{j}] score={h['score']:.4f}  {h['source']}")
        print("\n=== SplitMind ===\n")
        if r.note:
            print(r.note + "\n")
        print(r.final_result)
        print(f"\n（success={r.success}，{r.execution_time:.2f}s）")

    asyncio.run(_())


def _cmd_serve(args: argparse.Namespace) -> None:
    import uvicorn

    from serve import create_app

    kd = Path(args.knowledge_dir)
    if not kd.is_dir():
        raise SystemExit(f"知识库目录不存在: {kd}")

    app = create_app(kd)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


def _apply_mode(args: argparse.Namespace) -> None:
    mode = getattr(args, "mode", None)
    if mode:
        os.environ["FILEBRAIN_BACKEND"] = mode


def main() -> None:
    _ensure_utf8_stdout()
    root = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description="File Brain × SplitMind Demo")
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("run", help="命令行跑通检索 + SplitMind")
    pr.add_argument(
        "--question",
        default="Project Alpha 的缓存策略是什么？请根据知识库简要说明。",
    )
    pr.add_argument(
        "--knowledge-dir",
        type=Path,
        default=root / "sample_docs",
    )
    pr.add_argument("--top-k", type=int, default=5, dest="top_k")
    pr.add_argument(
        "--mode",
        choices=["auto", "mcp", "direct"],
        default="auto",
        help="File Brain backend mode",
    )
    pr.add_argument(
        "--fresh",
        action="store_true",
        default=True,
        help="每次运行前清理 demo 索引目录（默认开启，结果更稳定）",
    )
    pr.add_argument(
        "--no-fresh",
        action="store_false",
        dest="fresh",
        help="不清理 demo 索引目录（会累积索引，适合观察增量）",
    )
    pr.set_defaults(func=_cmd_run)

    ps = sub.add_parser("serve", help="启动简易 Web（默认 http://127.0.0.1:8765）")
    ps.add_argument("--host", default="127.0.0.1")
    ps.add_argument("--port", type=int, default=8765)
    ps.add_argument(
        "--mode",
        choices=["auto", "mcp", "direct"],
        default="auto",
        help="File Brain backend mode",
    )
    ps.add_argument(
        "--knowledge-dir",
        type=Path,
        default=root / "sample_docs",
    )
    ps.set_defaults(func=_cmd_serve)

    args = p.parse_args()
    _apply_mode(args)
    args.func(args)


if __name__ == "__main__":
    main()
