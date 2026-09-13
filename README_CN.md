# File Brain x SplitMind 演示

[English](./README.md) | 中文

这是一个 MCP 优先（MCP-first）的集成演示：

- 优先通过 MCP 调用 `file-brain`
- MCP 不可用时自动回退到本地直连模式
- 如果 File Brain 或 SplitMind 无法导入，会使用内置本地文本检索/离线回答回退
- 即使没有在线模型 API Key，也可以跑通完整流程

## 快速演示

在本仓库根目录执行：

```bash
python cli.py run --mode auto --question "Project Alpha 的缓存策略是什么？"
```

预期结果：

- 输出中显示后端模式（`mcp` 或 `direct`）
- 命中 `sample_docs` 检索结果
- 返回最终回答 + 结构化要点 + 引用
- 返回隐私分析摘要

## 演示内容

1. 用 File Brain 索引本地文档
2. 基于问题检索相关上下文
3. 运行 SplitMind（或离线回退）并输出：
   - 回答
   - 结构化要点
   - 引用来源
   - 本地隐私分析摘要

## 环境要求

- Python 3.11+
- 只有使用 `start.ps1` 时需要 Windows PowerShell；CLI/Web 也支持 Linux/macOS/Termux/Ubuntu。

安装依赖：

```bash
pip install -r requirements.txt
```

## 3 分钟启动

在本仓库根目录执行：

1. 先跑一次 CLI：

```bash
python cli.py run --mode auto
```

2. 启动 Web 演示：

```bash
python cli.py serve --mode auto --port 8765
```

Windows PowerShell 也可以使用：

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Mode auto -Port 8765
```

3. 打开：

`http://127.0.0.1:8765`

## 后端模式

- `auto`（推荐）：先尝试 MCP，失败自动回退直连
- `mcp`：强制 MCP（MCP 不可用会失败）
- `direct`：强制本地直连

示例：

```bash
python cli.py run --mode auto
python cli.py run --mode mcp --question "Project Alpha 的缓存策略是什么？"
python cli.py run --mode direct --question "Project Alpha 的缓存策略是什么？"
python cli.py serve --mode auto --port 8765
```

## 环境变量

- `FILEBRAIN_BACKEND`: `auto` / `mcp` / `direct`
- `FILEBRAIN_MCP_SCRIPT`: `file_brain_mcp.py` 路径；未设置时会自动检测同级 `../file-brain-mcp`（`src/file_brain_mcp.py`），都找不到就**直接报错并提示你设置该变量**（旧默认值是硬编码的 `D:\opencode1\file_brain_mcp.py`，只有那一台机器上存在）。
- `FILEBRAIN_ROOT`: File Brain 项目根目录；未设置时自动检测同级 `../File-Brain`，找不到就报错（不再回退到别的机器的路径）。
- `SPLITMIND_ROOT`: SplitMind 项目根目录；未设置时自动检测同级 `../SplitMind`，找不到就报错。

## 关于 API Key

- 如果 `OPENAI_API_KEY`、`KIMI_API_KEY`、`ANTHROPIC_API_KEY` 都未配置：
  - 演示仍可运行
  - 输出会使用本地/离线回退能力

## 常见问题

1. MCP 模式命中效果异常：
   - 先用 `--mode direct` 验证文档和主流程是否正常
   - 检查 `FILEBRAIN_MCP_SCRIPT` 是否指向可用脚本

2. 导入或路径报错：
   - 可以把项目放在本仓库同级：
     - `../File-Brain`
     - `../SplitMind`
   - 或显式设置 `FILEBRAIN_ROOT` / `SPLITMIND_ROOT`。
   - 如果这些项目或重依赖不可用，演示仍会使用内置离线回退。

3. Web 无法访问：
   - 检查端口是否被占用
   - 换端口重启，例如 `-Port 8777`

## 快速测试

```bash
python -m pytest -q tests/test_filebrain_backend.py
```

预期结果：

- 没有 MCP 脚本时：`1 passed, 1 skipped`
- 有 MCP 脚本时：`2 passed`
