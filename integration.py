"""
File Brain × SplitMind：共享集成逻辑（CLI / Web 共用）。
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def _sibling_repo(name: str) -> Path | None:
    candidate = Path(__file__).resolve().parent.parent / name
    return candidate if candidate.is_dir() else None


def default_filebrain_root() -> Path:
    configured = os.environ.get("FILEBRAIN_ROOT")
    if configured:
        return Path(configured)
    sibling = _sibling_repo("File-Brain")
    if sibling:
        return sibling
    raise RuntimeError(
        "找不到 File-Brain：请设置 FILEBRAIN_ROOT，或把 File-Brain 仓库放在本仓库同级（../File-Brain）。"
        "（旧版本这里是硬编码的 D:\\codex1\\projects\\file-brain，那台机器之外必然不存在）"
    )


def default_splitmind_root() -> Path:
    configured = os.environ.get("SPLITMIND_ROOT")
    if configured:
        return Path(configured)
    sibling = _sibling_repo("SplitMind")
    if sibling:
        return sibling
    raise RuntimeError(
        "找不到 SplitMind：请设置 SPLITMIND_ROOT，或把 SplitMind 仓库放在本仓库同级（../SplitMind）。"
        "（旧版本这里是硬编码的 D:\\codex1\\projects\\splitmind）"
    )


def default_filebrain_mcp_script() -> Path:
    """FILEBRAIN_MCP_SCRIPT -> sibling ../file-brain-mcp/src/file_brain_mcp.py -> 明确报错。

    旧默认值是 D:\\opencode1\\file_brain_mcp.py —— 另一台机器的路径，本机不存在，
    而本仓库本来就按「同级 checkout」约定找兄弟仓库（见上面两个 root 函数）。
    """
    configured = os.environ.get("FILEBRAIN_MCP_SCRIPT")
    if configured:
        return Path(configured)
    sibling = _sibling_repo("file-brain-mcp")
    if sibling:
        return sibling / "src" / "file_brain_mcp.py"
    raise RuntimeError(
        "找不到 file_brain_mcp.py：请设置 FILEBRAIN_MCP_SCRIPT，"
        "或把 file-brain-mcp 仓库放在本仓库同级（../file-brain-mcp）"
    )


def filebrain_backend_mode() -> str:
    mode = os.environ.get("FILEBRAIN_BACKEND", "auto").strip().lower()
    return mode if mode in {"auto", "mcp", "direct"} else "auto"


def setup_imports(filebrain_root: Path, splitmind_root: Path) -> None:
    if filebrain_root.is_dir():
        fb = str(filebrain_root.resolve())
        if fb not in sys.path:
            sys.path.insert(0, fb)
    if (splitmind_root / "splitmind").is_dir():
        sm = str(splitmind_root.resolve())
        if sm not in sys.path:
            sys.path.insert(0, sm)


def patch_filebrain_data_dir(demo_data: Path) -> None:
    try:
        import config as fb_config  # noqa: E402
    except Exception:
        return

    demo_data.mkdir(parents=True, exist_ok=True)
    fb_config.DATA_DIR = demo_data
    fb_config.VECTOR_DB_PATH = demo_data / "vector_db"
    fb_config.VECTOR_DB_PATH.mkdir(parents=True, exist_ok=True)
    fb_config.UPLOAD_DIR = demo_data / "uploads"
    fb_config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def format_search_context(results: list, max_chars: int = 12000) -> str:
    try:
        from core.search_engine import SearchResult
    except Exception:
        SearchResult = ()  # type: ignore[assignment]

    blocks: list[str] = []
    n = max(len(results), 1)
    for i, r in enumerate(results, 1):
        if isinstance(r, SearchResult):
            title = r.title or Path(r.source).name
            source = r.source
            body = (r.content or "")[: max_chars // n]
        elif isinstance(r, dict):
            meta = r.get("metadata") or {}
            source = r.get("source") or meta.get("source", "")
            title = r.get("title") or meta.get("title") or (Path(source).name if source else "")
            body = (
                r.get("content")
                or r.get("context")
                or r.get("preview")
                or ""
            )[: max_chars // n]
        else:
            continue
        blocks.append(f"### 片段 {i} · {title}\n来源: {source}\n\n{body}")
    text = "\n\n---\n\n".join(blocks)
    if len(text) > max_chars:
        return text[:max_chars] + "\n\n…（已截断）"
    return text


def _mcp_result_to_obj(call_result: Any) -> Any:
    chunks: list[str] = []
    for item in getattr(call_result, "content", []) or []:
        text = getattr(item, "text", None)
        if isinstance(text, str):
            chunks.append(text)
    raw = "\n".join(chunks).strip()
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except Exception:
        return {"_raw": raw}


def _convert_mcp_hits(raw_hits: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_hits, list):
        return []
    hits: list[dict[str, Any]] = []
    for item in raw_hits:
        if not isinstance(item, dict):
            continue
        hits.append(
            {
                "source": item.get("source", ""),
                "title": item.get("title", ""),
                "score": float(item.get("score", 0)),
                "context": item.get("context", ""),
                "preview": item.get("preview", ""),
                "content": item.get("context") or item.get("preview") or "",
                "metadata": {
                    "source": item.get("source", ""),
                    "title": item.get("title", ""),
                },
            }
        )
    return hits


async def _search_with_filebrain_mcp(
    question: str,
    knowledge_dir: Path,
    *,
    top_k: int,
    demo_data_dir: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    script = default_filebrain_mcp_script()
    if not script.is_file():
        raise FileNotFoundError(f"MCP script not found: {script}")

    # NOTE:
    # Current file_brain_mcp.py CLI parser may ignore `--index-dir` when used with `--mcp`.
    # We isolate by running the server in a dedicated cwd so default `.file_brain_index`
    # stays inside demo data.
    runtime_cwd = demo_data_dir / "mcp_runtime"
    runtime_cwd.mkdir(parents=True, exist_ok=True)

    server = StdioServerParameters(
        command=sys.executable,
        args=[
            str(script),
            "--",
            "--mcp",
        ],
        cwd=str(runtime_cwd),
    )

    async with stdio_client(server) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            idx_res = await session.call_tool(
                "index_directory",
                {
                    "path": str(knowledge_dir),
                    "recursive": True,
                    "incremental": True,
                },
            )
            search_res = await session.call_tool(
                "search",
                {"query": question, "top_k": top_k},
            )
            index_stats = _mcp_result_to_obj(idx_res)
            raw_hits = _mcp_result_to_obj(search_res)
            hits = _convert_mcp_hits(raw_hits)
            if not hits:
                vec_res = await session.call_tool(
                    "vector_search",
                    {"query": question, "top_k": top_k},
                )
                hits = _convert_mcp_hits(_mcp_result_to_obj(vec_res))
            return (index_stats if isinstance(index_stats, dict) else {}, hits)


def _tokenize(text: str) -> set[str]:
    words = {w.lower() for w in re.findall(r"[A-Za-z0-9_\-]+", text)}
    cjk = re.findall(r"[\u4e00-\u9fff]{2,}", text)
    for chunk in cjk:
        words.update(chunk[i : i + 2] for i in range(max(len(chunk) - 1, 0)))
        words.update(chunk[i : i + 3] for i in range(max(len(chunk) - 2, 0)))
    return words


def _search_with_builtin_direct(
    question: str,
    knowledge_dir: Path,
    *,
    top_k: int,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    q_tokens = _tokenize(question)
    hits: list[dict[str, Any]] = []
    indexed = 0
    suffixes = {".md", ".txt", ".rst", ".json", ".yaml", ".yml"}
    for path in sorted(knowledge_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        indexed += 1
        tokens = _tokenize(content)
        lower_content = content.lower()
        overlap = len(q_tokens & tokens)
        keyword_bonus = sum(1 for token in q_tokens if token and token in lower_content)
        score = float(overlap * 2 + keyword_bonus)
        if score <= 0:
            continue
        rel = str(path.relative_to(knowledge_dir.parent))
        preview = content[:1200]
        hits.append(
            {
                "source": rel,
                "title": path.name,
                "score": score,
                "content": preview,
                "preview": preview,
                "metadata": {"source": rel, "title": path.name},
            }
        )
    hits.sort(key=lambda h: float(h.get("score", 0)), reverse=True)
    return {"backend": "builtin", "indexed_files": indexed}, hits[:top_k]


def _search_with_filebrain_direct(
    question: str,
    knowledge_dir: Path,
    *,
    top_k: int,
) -> tuple[dict[str, Any], list]:
    try:
        from file_brain import FileBrain

        brain = FileBrain()
        index_stats = brain.add_directory(knowledge_dir, recursive=True)
        hits = brain.indexer.search(question, top_k=top_k)
        return index_stats, hits
    except Exception as e:
        stats, hits = _search_with_builtin_direct(question, knowledge_dir, top_k=top_k)
        stats["fallback_reason"] = f"File Brain direct unavailable: {e}"
        return stats, hits


async def _search_with_filebrain_backend(
    question: str,
    knowledge_dir: Path,
    *,
    top_k: int,
    demo_data_dir: Path,
) -> tuple[str, dict[str, Any], list, str]:
    mode = filebrain_backend_mode()
    fallback_note = ""

    if mode in {"auto", "mcp"}:
        try:
            stats, hits = await _search_with_filebrain_mcp(
                question,
                knowledge_dir,
                top_k=top_k,
                demo_data_dir=demo_data_dir,
            )
            return "mcp", stats, hits, fallback_note
        except Exception as e:
            if mode == "mcp":
                raise
            fallback_note = f"File Brain MCP 不可用，已回退直连模式：{e}"

    stats, hits = _search_with_filebrain_direct(
        question,
        knowledge_dir,
        top_k=top_k,
    )
    return "direct", stats, hits, fallback_note


def build_providers():
    providers = []

    key = os.getenv("OPENAI_API_KEY")
    if key:
        try:
            from splitmind.providers.built_in.openai_provider import OpenAIProvider

            providers.append(OpenAIProvider(api_key=key))
            return providers
        except Exception:
            pass

    key = os.getenv("KIMI_API_KEY")
    if key:
        try:
            from splitmind.providers.built_in.kimi_provider import KimiProvider

            providers.append(KimiProvider(api_key=key))
            return providers
        except Exception:
            pass

    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        try:
            from splitmind.providers.built_in.anthropic_provider import AnthropicProvider

            providers.append(AnthropicProvider(api_key=key))
            return providers
        except Exception:
            pass

    return providers


def _hits_to_public(hits: list, preview_len: int = 400) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for h in hits:
        if isinstance(h, dict):
            meta = h.get("metadata") or {}
            src = h.get("source") or meta.get("source", "")
            score = float(h.get("score", 0))
            content = h.get("content") or h.get("context") or h.get("preview") or ""
        else:
            src = getattr(h, "source", "")
            score = float(getattr(h, "score", 0))
            content = getattr(h, "content", "") or ""
        out.append(
            {
                "source": src,
                "score": round(score, 4),
                "preview": content[:preview_len] + ("…" if len(content) > preview_len else ""),
            }
        )
    return out


def offline_answer(question: str, hits: list[dict[str, Any]], max_sources: int = 3) -> str:
    """
    极简离线回答器（MVP）：基于检索命中片段做“引用驱动摘要”，不做模型推理。
    """
    if not hits:
        return "知识库无命中：无法从本地材料回答。"

    lines: list[str] = []
    lines.append("（离线回答）根据本地知识库命中片段整理：")
    lines.append("")

    # 取前 N 条命中预览，截断后直接作为“证据摘要”
    used = 0
    for h in hits:
        src = h.get("source") or ""
        prev = (h.get("preview") or "").strip()
        if not src or not prev:
            continue
        used += 1
        lines.append(f"- 证据 {used}: {src}")
        lines.append(f"  {prev.replace('\\n', ' ')}")
        lines.append("")
        if used >= max_sources:
            break

    lines.append("结论（仅基于以上证据，不含外部推理）：")
    # 尝试抓取一个“高置信事实”（简单关键字）
    joined = "\n".join([h.get("preview", "") for h in hits[:5]])
    if "Redis" in joined or "redis" in joined.lower():
        lines.append("- 命中片段里明确提到使用 Redis。")
    if "TTL" in joined or "ttl" in joined.lower():
        lines.append("- 命中片段里提到 TTL（缓存过期时间）设置。")
    if len(lines) == 0:
        lines.append("- 命中片段可用，但未匹配到明显关键词。")

    return "\n".join(lines).strip()


def extract_facts_from_hits(hits: list[dict[str, Any]]) -> dict[str, Any]:
    """
    极简事实抽取（离线）：从 preview 文本里抓关键字段用于演示。
    目标是“看起来像产品”，不追求完美召回。
    """
    text = "\n".join([(h.get("preview") or "") for h in hits[:8]])
    t = text.lower()

    facts: dict[str, Any] = {}

    # cache backend
    if "redis" in t:
        facts["cache_backend"] = "Redis"

    # ttl minutes
    m = re.search(r"ttl[^0-9]{0,10}(\d{1,3})\s*分", text, re.IGNORECASE)
    if m:
        facts["cache_ttl_minutes"] = int(m.group(1))

    # database
    if "postgresql" in t or "postgres" in t:
        facts["database"] = "PostgreSQL"

    # orchestration
    if "kubernetes" in t or "k8s" in t:
        facts["orchestration"] = "Kubernetes"

    # region
    m2 = re.search(r"区域[:：]\s*([^\n\r]+)", text)
    if m2:
        facts["region"] = m2.group(1).strip()

    # iteration
    m3 = re.search(r"迭代\s*(\d+)", text)
    if m3:
        facts["iteration"] = int(m3.group(1))

    return facts


def render_extracted_facts_lines(facts: dict[str, Any]) -> list[str]:
    if not facts:
        return []
    lines: list[str] = []
    lines.append("结构化要点（离线抽取）：")
    for k, v in facts.items():
        lines.append(f"- {k}: {v}")
    return lines


def render_citations_lines(citations: list[dict[str, Any]], max_citations: int = 10) -> list[str]:
    if not citations:
        return []
    lines: list[str] = []
    lines.append("引用（去重后）：")
    for c in citations[:max_citations]:
        src = c.get("source") or ""
        sc = float(c.get("score", 0))
        lines.append(f"- {src} (score={sc:.4f})")
    return lines


@dataclass
class PipelineResult:
    ok: bool
    question: str
    index_stats: dict[str, Any] = field(default_factory=dict)
    hits: list[dict[str, Any]] = field(default_factory=list)
    citations: list[dict[str, Any]] = field(default_factory=list)
    extracted_facts: dict[str, Any] = field(default_factory=dict)
    context: str = ""
    final_result: str = ""
    success: bool = False
    execution_time: float = 0.0
    providers_used: list[str] = field(default_factory=list)
    note: str = ""
    privacy_demo: dict[str, Any] | None = None
    error: str | None = None


def _dedupe_citations(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    best_by_source: dict[str, dict[str, Any]] = {}
    for h in hits:
        src = h.get("source") or ""
        if not src:
            continue
        if src not in best_by_source or float(h.get("score", 0)) > float(best_by_source[src].get("score", 0)):
            best_by_source[src] = {"source": src, "score": float(h.get("score", 0))}
    # score desc
    return sorted(best_by_source.values(), key=lambda x: x["score"], reverse=True)


def _maybe_clear_demo_data_dir(demo_data_dir: Path, fresh: bool) -> None:
    if not fresh:
        return
    # 只清理 demo 目录本身，避免误删用户真实数据目录
    name = demo_data_dir.name.lower()
    if "_fb_demo_data" not in name and "demo" not in name:
        return
    shutil.rmtree(demo_data_dir, ignore_errors=True)


async def run_pipeline(
    question: str,
    knowledge_dir: Path,
    *,
    filebrain_root: Path | None = None,
    splitmind_root: Path | None = None,
    top_k: int = 5,
    demo_data_dir: Path | None = None,
    fresh_index: bool = True,
) -> PipelineResult:
    """
    knowledge_dir: 要索引的目录（如 sample_docs 或你自己的笔记目录）。
    demo_data_dir: File Brain 向量数据落盘位置，默认本包下 _fb_demo_data。
    """
    os.environ.setdefault("EMBEDDING_MODEL", "tfidf")

    fb_root = filebrain_root or default_filebrain_root()
    sm_root = splitmind_root or default_splitmind_root()
    setup_imports(fb_root, sm_root)

    data_dir = demo_data_dir or (Path(__file__).resolve().parent / "_fb_demo_data")
    _maybe_clear_demo_data_dir(data_dir, fresh=fresh_index)
    patch_filebrain_data_dir(data_dir)

    env_file = sm_root / ".env"
    if env_file.is_file():
        from dotenv import load_dotenv

        load_dotenv(env_file)

    try:
        from splitmind import SplitMindEngine
        from splitmind.core.engine import ExecutionConfig, ExecutionMode
    except Exception:
        SplitMindEngine = None  # type: ignore[assignment]
        ExecutionConfig = None  # type: ignore[assignment]
        ExecutionMode = None  # type: ignore[assignment]

    result = PipelineResult(ok=True, question=question)

    try:
        backend, index_stats, hits, backend_note = await _search_with_filebrain_backend(
            question,
            knowledge_dir,
            top_k=top_k,
            demo_data_dir=data_dir,
        )
        result.index_stats = index_stats
        result.hits = _hits_to_public(hits)
        result.citations = _dedupe_citations(result.hits)
        result.extracted_facts = extract_facts_from_hits(result.hits)

        context = format_search_context(hits)
        if not context.strip():
            context = "（检索无命中；请仅根据任务本身作答或说明无法从知识库推断。）"
        result.context = context
        result.note = f"File Brain backend: {backend}"
        if backend_note:
            result.note += f"\n{backend_note}"

        # 本地隐私分析（纯展示用，不依赖在线 provider）
        try:
            from splitmind.demo import PrivacyDemo

            demo = PrivacyDemo()
            full_input = f"{context}\n\n{question}" if context else question
            demo_r = demo.analyze(full_input)
            result.privacy_demo = demo_r.to_dict()
        except Exception:
            result.privacy_demo = None

        providers = build_providers()
        result.providers_used = [p.get_info().name for p in providers]
        if not providers:
            model_note = (
                "未配置 OPENAI_API_KEY / KIMI_API_KEY / ANTHROPIC_API_KEY："
                "此时不会调用在线模型；已返回本地隐私分析示例。"
            )
            result.note = (result.note + "\n" + model_note).strip()

        engine = None
        if SplitMindEngine is not None and ExecutionConfig is not None and ExecutionMode is not None:
            config = ExecutionConfig(
                enable_privacy_protection=True,
                execution_mode=ExecutionMode.HYBRID,
            )
            engine = SplitMindEngine(providers=providers, config=config)
            if not providers:
                for name in list(engine.get_available_providers()):
                    engine.unregister_provider(name)
        else:
            result.note = (result.note + "\nSplitMind 不可用：已使用离线回答模式。").strip()

        if providers and engine is not None:
            ex = await engine.execute(
                task=question,
                context=context,
                split_strategy="auto",
            )
            # 在线模式：模型输出 + 本地抽取要点/引用（来自同一次检索）
            sections: list[str] = [ex.final_result]
            facts_lines = render_extracted_facts_lines(result.extracted_facts)
            cit_lines = render_citations_lines(result.citations)
            if facts_lines:
                sections.append("")
                sections.extend(facts_lines)
            if cit_lines:
                sections.append("")
                sections.extend(cit_lines)
            if result.privacy_demo:
                sections.append("")
                sections.append("隐私分析（本地）：")
                sections.append(f"- risk_level: {result.privacy_demo.get('risk_level')}")
                sections.append(f"- risk_score: {result.privacy_demo.get('risk_score')}")
                sections.append(f"- detected_items: {result.privacy_demo.get('detected_items')}")

            result.final_result = "\n".join(sections).strip()
            result.success = ex.success
            result.execution_time = ex.execution_time
        else:
            # 离线模式：给出“可回答 + 可解释”的输出
            lines: list[str] = []
            lines.append(offline_answer(question, result.hits))
            facts_lines = render_extracted_facts_lines(result.extracted_facts)
            if facts_lines:
                lines.append("")
                lines.extend(facts_lines)
            if result.privacy_demo:
                lines.append("")
                lines.append("隐私分析（本地）：")
                lines.append(f"- risk_level: {result.privacy_demo.get('risk_level')}")
                lines.append(f"- risk_score: {result.privacy_demo.get('risk_score')}")
                lines.append(f"- detected_items: {result.privacy_demo.get('detected_items')}")
            cit_lines = render_citations_lines(result.citations)
            if cit_lines:
                lines.append("")
                lines.extend(cit_lines)
            result.final_result = "\n".join(lines).strip()
            result.success = True
            result.execution_time = 0.0
    except Exception as e:
        result.ok = False
        result.error = str(e)

    return result


def run_pipeline_sync(**kwargs) -> PipelineResult:
    return asyncio.run(run_pipeline(**kwargs))
