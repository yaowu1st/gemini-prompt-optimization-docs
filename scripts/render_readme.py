#!/usr/bin/env python3
"""
Deterministic, generation-agnostic generator for `README.md`, `data/catalog.csv`,
GitHub Actions `$GITHUB_STEP_SUMMARY` telemetry reports, and structured commit messages.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from mirror_lib.atomic_io import (
    atomic_write_bytes,
    atomic_write_text,
    escape_markdown_link_url,
    escape_markdown_table_cell,
)

ROOT = SCRIPT_DIR.parent

VALID_CATEGORY_KEYS: frozenset[str] = frozenset(
    {
        "01-cloud-prompt-optimizer",
        "02-agent-optimization-and-example-store",
        "03-cloud-prompt-design-strategies",
        "04-aistudio-gemini-api-docs",
        "05-devtools-code-assist-cli-antigravity",
        "06-firebase-genkit-and-on-device-nano",
        "07-workspace-consumer-and-guides",
        "08-notebooks/vertex-prompt-optimizer",
        "08-notebooks/gemini-cookbook-prompting",
        "09-auto-discovered",
    }
)

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(authorization\s*[:=]\s*(?:bearer|token|basic)\s+)[^\s,;\"')]+"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{16,}|github_pat_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{30,}|sk-[A-Za-z0-9_-]{20,})\b"),
)


def redact_secrets(text: Any) -> str:
    """Redact credentials, Bearer headers, and API tokens from logs and persisted diagnostics."""
    out = str(text or "")
    for env_key in ("GITHUB_TOKEN", "GH_TOKEN"):
        secret_val = (os.environ.get(env_key) or "").strip()
        if len(secret_val) >= 8 and secret_val in out:
            out = out.replace(secret_val, "***")
    out = _SECRET_PATTERNS[0].sub(r"\1***", out)
    out = _SECRET_PATTERNS[1].sub("***", out)
    return out


def log_event(level: str, phase: str, message: str, *, to_stderr: bool | None = None) -> None:
    """Emit structured ISO-8601 UTC log lines and GitHub Actions workflow annotations."""
    lvl = level.upper()
    ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    safe_msg = redact_secrets(message)
    use_err = (lvl in ("WARN", "WARNING", "ERROR")) if to_stderr is None else to_stderr
    stream = sys.stderr if use_err else sys.stdout
    print(f"{ts} [{lvl}] [{phase}] {safe_msg}", file=stream, flush=True)
    if (
        os.environ.get("GITHUB_ACTIONS", "").lower() == "true"
        and os.environ.get("GITHUB_ACTIONS_ANNOTATIONS", "1") != "0"
        and lvl in ("WARN", "WARNING", "ERROR")
    ):
        gha_cmd = "error" if lvl == "ERROR" else "warning"
        escaped = safe_msg.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::{gha_cmd} title={phase}::{escaped}", file=sys.stderr, flush=True)


def resolve_repo_root(cli_root: Path | None = None) -> Path:
    """Resolve repository root from CLI `--root`, `GEMINI_DOCS_ROOT` env var, or script parent."""
    if cli_root is not None:
        candidate = cli_root.expanduser().resolve()
    else:
        env_root = (os.environ.get("GEMINI_DOCS_ROOT") or "").strip()
        candidate = Path(env_root).expanduser().resolve() if env_root else ROOT
    if not candidate.exists() or not candidate.is_dir():
        raise ValueError(f"Repository root directory does not exist: {candidate}")
    return candidate


_GEN_RE = re.compile(r"(?:guides/gemini-|whats-new-gemini-)(\d+)(?:[.-](\d+))?(?=-|$|\s|/|\.(?!\d))")


def _extract_generation_tuples(pool: list[dict[str, Any]]) -> set[tuple[int, int, str]]:
    gens: set[tuple[int, int, str]] = set()
    for r in pool:
        for field in (str(r.get("web_url", "")), str(r.get("id", ""))):
            for m in _GEN_RE.finditer(field.lower()):
                major = int(m.group(1))
                minor_str = m.group(2)
                minor = int(minor_str) if minor_str is not None else 0
                label = f"{major}.{minor}" if minor_str is not None else f"{major}"
                gens.add((major, minor, label))
    return gens


def _active_gemini_generations_label(resources: list[dict[str, Any]]) -> str:
    """
    Dynamically derive the active Gemini model generation tag (e.g., `Gemini 4 / 3.8`)
    from currently surviving Chapter 3 Cloud model guides (falling back to all resources
    if none exist in Chapter 3), eliminating hardcoded version text so `README.md`
    automatically updates when legacy generations are retired or new ones launch.
    """
    ch3_resources = [r for r in resources if r.get("cat") == "03-cloud-prompt-design-strategies"]
    gens = _extract_generation_tuples(ch3_resources if ch3_resources else resources)
    if not gens and ch3_resources:
        gens = _extract_generation_tuples(resources)
    if not gens:
        return "现役旗舰模型"
    ordered = [lbl for _, _, lbl in sorted(gens, key=lambda x: (x[0], x[1]), reverse=True)]
    return "Gemini " + " / ".join(ordered)


def _build_cat_meta(resources: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
    gen_label = _active_gemini_generations_label(resources)
    has_learnlm = any("learnlm" in f"{r.get('id', '')} {r.get('web_url', '')}".lower() for r in resources)
    modalities = "图像/视频/世界模型/音乐/语音/Live/LearnLM" if has_learnlm else "图像/视频/世界模型/音乐/语音/Live"
    return [
        (
            "01-cloud-prompt-optimizer",
            "一、自动提示词优化器与底层 SDK 参考（Vertex AI / Cloud Prompt Optimizer）",
            "涵盖零样本实时重写、少样本修正、基于评估集的数据驱动迭代优化（APO）、AI 辅助编写、模板版本管理及底层 Python SDK API 参考。",
        ),
        (
            "02-agent-optimization-and-example-store",
            "二、智能体提示词进化优化（ADK / GEPA）、上下文压缩与动态示例库（Example Store）",
            "涵盖 Agent 系统指令自动进化算法（`adk optimize`、`SimplePromptOptimizer`、`GEPARootAgentPromptOptimizer`）、ADK 上下文自动压缩与渐进式加载、CX Agent Studio、动态 Few-Shot 检索注入及配套评估基准。",
        ),
        (
            "03-cloud-prompt-design-strategies",
            f"三、Google Cloud 企业级提示词设计与调优全套指南（含 Model Armor 与 {gen_label} 规范）",
            f"将提示词调优拆解为清晰指令、XML/Markdown 结构化分隔、上下文、Few-Shot、任务拆解、CoT 推理、思考模式、System Instructions、参数实验、多模态、提示注入防护及 {gen_label} 专属行为约定。",
        ),
        (
            "04-aistudio-gemini-api-docs",
            "四、Gemini Developer API / Google AI Studio 官方提示词与推理优化文档",
            f"涵盖核心提示词工程策略、Thinking 思考控制、百万长上下文排布、长解码续航、Structured Outputs、上下文缓存及全模态（{modalities}）提示词指南。",
        ),
        (
            "05-devtools-code-assist-cli-antigravity",
            "五、开发者工具链：Antigravity、Gemini CLI、Code Assist、Playbooks 与云数据库 SQL",
            "涵盖 Google Antigravity 全套 CLI/Rules/Skills/Personas 规范、Gemini CLI 底层系统提示覆写（`GEMINI_SYSTEM_MD`）与引导、Code Assist、Dialogflow Playbook 指令及 BigQuery/AlloyDB SQL 提示词。",
        ),
        (
            "06-firebase-genkit-and-on-device-nano",
            "六、移动端 / Web 全栈（Firebase & Genkit）与端侧小模型（Gemini Nano / Gemma）",
            "涵盖 Firebase 服务端提示词安全托管模板全集与 Remote Config 灰度调优、Genkit `Dotprompt`（提示词即代码）、Chrome 内置 AI Prompt API、ML Kit Gemini Nano 端侧提示词及 Gemma 控制标记规范。",
        ),
        (
            "07-workspace-consumer-and-guides",
            "七、日常办公（Google Workspace）、消费级 Gems 指令重写、实训课与白皮书",
            "涵盖著名的 P.T.C.F.（角色/任务/上下文/格式）法则、Gemini App 内置 Gems 指令重写器说明、Google Skills 官方实验课及 Google × Kaggle 68 页《Prompt Engineering》技术白皮书。",
        ),
        (
            "08-notebooks/vertex-prompt-optimizer",
            "八、官方实战 Jupyter Notebooks（A）：Vertex AI Prompt Optimizer 与安全防护代码集",
            "包含基础调优、自定义评估指标、超长提示词优化、多模态提示词优化、Function Calling 工具调用提示词优化、可视化 UI 面板及提示词注入防御实战 `.ipynb` 原件。",
        ),
        (
            "08-notebooks/gemini-cookbook-prompting",
            "九、官方实战 Jupyter Notebooks（B）：Gemini API Cookbook 提示词技法全集",
            "包含 CoT 思维链、Self-Ask 自我追问、前缀引导、防幻觉边界基准、角色扮演、Few-Shot / Zero-Shot 及分类/抽取/推理/代码生成/代码审查完整 `.ipynb` 原件。",
        ),
        (
            "09-auto-discovered",
            "十、定时爬虫自动发现的最新官方提示词文档（Auto-Discovered）",
            "由每日凌晨 04:00（北京时间）运行的自动巡检爬虫从 Google 各大官方文档站索引、导航树与 GitHub 官方仓库中新捕获并自动归档的网页与 Notebook（已退役模型自动拦截净除）。",
        ),
    ]


def _clean_csv_field(val: Any) -> Any:
    if isinstance(val, str):
        return re.sub(r"[\r\n\t]+", " ", val).strip()
    return val


def _write_if_changed_bytes(path: Path, data: bytes) -> bool:
    if path.exists() and path.read_bytes() == data:
        return False
    atomic_write_bytes(path, data)
    return True


def _write_if_changed_text(path: Path, text: str) -> bool:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    encoded = normalized.encode("utf-8")
    if path.exists() and path.read_bytes() == encoded:
        return False
    atomic_write_text(path, normalized, encoding="utf-8", normalize_lf=False)
    return True


def build_expected_outputs(catalog: dict[str, Any]) -> tuple[bytes, bytes]:
    """
    Deterministically compute `(csv_bytes_utf8_bom, readme_bytes_utf8)` from a parsed
    `catalog.json` object without touching disk (reused by `sync_mirrors.py --check`).
    """
    resources: list[dict[str, Any]] = catalog.get("resources", [])
    portal_only: list[dict[str, Any]] = catalog.get("portal_only_links", [])

    # 1. Deterministic LF UTF-8-BOM CSV generation
    csv_buf = io.StringIO()
    writer = csv.writer(csv_buf, lineterminator="\n")
    writer.writerow(
        [
            "id",
            "category",
            "title_zh",
            "title_en",
            "official_url",
            "local_mirror_path",
            "source_mode",
            "bytes",
            "sha256",
        ]
    )
    for r in resources:
        writer.writerow(
            [
                _clean_csv_field(r["id"]),
                _clean_csv_field(r["cat"]),
                _clean_csv_field(r["title_zh"]),
                _clean_csv_field(r["title_en"]),
                _clean_csv_field(r["web_url"]),
                _clean_csv_field(r.get("local_path", "")),
                _clean_csv_field(r.get("source_mode", "")),
                r.get("bytes", 0),
                _clean_csv_field(r.get("sha256", "")),
            ]
        )
    for p in portal_only:
        writer.writerow(
            [
                _clean_csv_field(p["id"]),
                _clean_csv_field(p["cat"]),
                _clean_csv_field(p["title_zh"]),
                _clean_csv_field(p["title_en"]),
                _clean_csv_field(p["web_url"]),
                "",
                "online_portal",
                0,
                "",
            ]
        )
    csv_bytes = csv_buf.getvalue().encode("utf-8-sig")

    # 2. Deterministic README.md generation with dynamic active-generation headings
    total_entries = len(resources) + len(portal_only)
    mirrored_ok = sum(1 for r in resources if r.get("status") == "ok")
    nb_count = sum(1 for r in resources if r.get("ext") == "ipynb")
    native_md_count = sum(
        1 for r in resources if r.get("source_mode") == "raw_markdown_or_ipynb" and r.get("ext") == "md"
    )
    gen_label = _active_gemini_generations_label(resources)
    cat_meta = _build_cat_meta(resources)

    lines: list[str] = []
    lines.append("# Gemini 官方提示词设计与自动优化全量文档库（全景导航 + 自动追更镜像）\n")
    lines.append(
        "> **仓库定位**：一站式收录并**每日自动巡检追更** Google 全生态（**Google Cloud / Vertex AI**、**Google AI Studio / Gemini API**、**Agent Development Kit (ADK)**、**Google Antigravity**、**Gemini Code Assist / CLI**、**Firebase / Genkit**、**Chrome / Android 端侧 Gemini Nano**、**Google Workspace & Gemini Apps**）中**所有在服（Active）的提示词设计（Prompt Design）、提示词工程（Prompt Engineering）及自动化提示词优化（Automated Prompt Optimization）官方网页链接与原版离线镜像**，并自动拦截与净除全网已下线停服（Retired / Shut down）的旧模型专属文档。\n"
    )
    lines.append("## 📊 收录统计与自动化状态\n")
    lines.append(
        f"- **收录在服官方网页/资源总数**：**{total_entries} 项**（含 **{native_md_count} 份**官方原生 Markdown 源码与 **{nb_count} 份**官方 `.ipynb` 实战 Notebook 原件）"
    )
    lines.append(
        f"- **本地离线归档文件数**：**{mirrored_ok} 份**（位于 [`mirrors/`](./mirrors/) 目录，支持 HTTP Keep-Alive 连接复用、原生 `.md.txt`/`.md` 自动探测、`ETag`/`Last-Modified` 条件请求、正文 `SHA-256` 零噪声去重、已下线模型全生命周期净除与防灾难熔断保护）"
    )
    lines.append(
        "- **云端定时自动追更与退役净除**：通过 GitHub Actions（[`.github/workflows/daily-sync.yml`](./.github/workflows/daily-sync.yml)）于**北京时间每天凌晨 04:00** 先运行离线单测门禁，再同步拉取官方模型生命周期表、扫描 15 个官方源归档新文档、清理已正式停服模型专属条目并输出 `$GITHUB_STEP_SUMMARY` 巡检报表"
    )
    lines.append(
        "- **配置与机器可读索引**：数据源定义 [`data/sources.json`](./data/sources.json) ｜ 完整元数据 [`data/catalog.json`](./data/catalog.json) ｜ Excel 书签表 [`data/catalog.csv`](./data/catalog.csv)\n"
    )

    lines.append("---\n")
    lines.append("## ⚡ 核心速查：Google 官方有哪些「自动优化提示词」的工具？\n")
    lines.append("如果您不想纯靠人工反复试错，Google 官方目前在不同层级提供了 **5 套原生自动提示词优化能力**：\n")
    lines.append(
        "1. **Vertex AI / Cloud Prompt Optimizer（模型级自动优化器）**：支持 **Zero-shot**（零样本毫秒级重写提示词/系统指令，含 `gemini_nano` 端侧压缩模式）、**Few-shot**（根据错误样例与反馈修正指令）和 **Data-driven APO**（基于评估数据集与自定义指标批量迭代寻优）。详见 [第一章](#一自动提示词优化器与底层-sdk-参考vertex-ai--cloud-prompt-optimizer) 与 [第八章专项 Notebook](#八官方实战-jupyter-notebooksavertex-ai-prompt-optimizer-与安全防护代码集)。"
    )
    lines.append(
        "2. **ADK Agent Optimizer（智能体级系统指令自动进化）**：在 Google Agent Development Kit 中通过 `adk optimize` 命令、`SimplePromptOptimizer` 或基于遗传帕累托反射进化的 **`GEPA` (`GEPARootAgentPromptOptimizer`)** 自动重写与演化 Agent 的根级 System Instructions，并配合 `Context Compaction` 自动压缩长对话上下文。详见 [第二章](#二智能体提示词进化优化adk--gepa上下文压缩与动态示例库example-store)。"
    )
    lines.append(
        "3. **Example Store（动态 Few-Shot 检索优化）**：将高质量示例存入向量库，每次推理时按语义动态检索最匹配的 Few-Shot 示例注入提示词，兼顾准确率与 Token 成本。详见 [第二章](#二智能体提示词进化优化adk--gepa上下文压缩与动态示例库example-store)。"
    )
    lines.append(
        "4. **Firebase Server Prompt Templates + Remote Config / Genkit Dotprompt**：将提示词与代码解耦、存储在服务端防泄露，并结合线上指标做多版本提示词 A/B 实验。详见 [第六章](#六移动端--web-全栈firebase--genkit与端侧小模型gemini-nano--gemma)。"
    )
    lines.append(
        "5. **Gemini Apps 内置 Gems 指令重写器（消费级一键扩写）**：在创建自定义 Gem 时点击指令框右下角的重写图标，由 Gemini 按角色/任务/格式结构自动扩写优化提示词。详见 [第七章](#七日常办公google-workspace消费级-gems-指令重写实训课与白皮书)。\n"
    )

    lines.append("---\n")
    lines.append("## 🧭 全量官方网页与本地离线镜像目录\n")

    for cat_key, cat_title, cat_desc in cat_meta:
        cat_items = [r for r in resources if r["cat"] == cat_key]
        cat_portals = [p for p in portal_only if p["cat"] == cat_key]
        if not cat_items and not cat_portals and cat_key == "09-auto-discovered":
            lines.append(f"### {cat_title}\n")
            lines.append(f"{cat_desc}\n")
            lines.append("> 当前所有已知官方页面均已归入上方 1～9 章分类目录；后续每日定时任务新捕获的页面将自动追加在此处。\n")
            continue

        lines.append(f"### {cat_title}\n")
        lines.append(f"{cat_desc}\n")
        lines.append("| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |")
        lines.append("| :-: | :--- | :--- | :--- | :--- |")
        idx = 1
        for r in cat_items:
            t_zh = escape_markdown_table_cell(r["title_zh"])
            t_en = escape_markdown_table_cell(r["title_en"])
            w_url = escape_markdown_link_url(r["web_url"])
            if r.get("local_path"):
                l_path = escape_markdown_link_url(f"./{r['local_path']}")
                local_link = f"[`{escape_markdown_table_cell(r['id'])}.{r['ext']}`]({l_path})"
            else:
                local_link = "*(待同步)*"
            lines.append(f"| {idx} | **{t_zh}** | {t_en} | [官方网页]({w_url}) | {local_link} |")
            idx += 1
        for p in cat_portals:
            t_zh = escape_markdown_table_cell(p["title_zh"])
            t_en = escape_markdown_table_cell(p["title_en"])
            w_url = escape_markdown_link_url(p["web_url"])
            lines.append(f"| {idx} | **{t_zh}** | {t_en} | [官方入口]({w_url}) | *(在线交互入口/超大语料)* |")
            idx += 1
        lines.append("")

    lines.append("---\n")
    lines.append("## 🛠️ 仓库架构与自动化运维命令\n")
    lines.append("```text")
    lines.append("gemini-prompt-optimization-docs/")
    lines.append("├── .github/workflows/")
    lines.append("│   └── daily-sync.yml                          # GitHub Actions 每日 04:00 (UTC+8) 单测门禁 + 自动发现同步 + 退役清理")
    lines.append("├── README.md                                   # 全景分类导航手册（由 render_readme.py 动态无硬编码确定性生成）")
    lines.append("├── data/")
    lines.append("│   ├── sources.json                            # 核心数据源配置（人工精选列表 + 自动发现列表）")
    lines.append(f"│   ├── catalog.json                            # {total_entries} 项官方资源的完整结构化元数据与 SHA-256/ETag 缓存索引")
    lines.append("│   └── catalog.csv                             # UTF-8-BOM 编码表格索引（可直接用 Excel 打开筛选）")
    lines.append(f"├── mirrors/                                    # {mirrored_ok} 份官方原版文档与实战 Notebook 离线镜像")
    lines.append("│   ├── 01-cloud-prompt-optimizer/              # Cloud / Vertex AI 自动提示词优化器与 Python SDK 参考")
    lines.append("│   ├── 02-agent-optimization-and-example-store/# ADK GEPA 指令优化、上下文压缩、CX Agent Studio 与 Example Store")
    lines.append(f"│   ├── 03-cloud-prompt-design-strategies/      # Cloud 企业级提示词设计策略、Model Armor 防注入与 {gen_label} 规范")
    lines.append("│   ├── 04-aistudio-gemini-api-docs/            # Google AI Studio / Gemini API 提示词与多模态指南")
    lines.append("│   ├── 05-devtools-code-assist-cli-antigravity/# Antigravity 全套、Gemini CLI 系统提示覆写、Code Assist、Playbook 与 SQL")
    lines.append("│   ├── 06-firebase-genkit-and-on-device-nano/  # Firebase 服务端模板全套、Genkit Dotprompt 与端侧 Gemini Nano")
    lines.append("│   ├── 07-workspace-consumer-and-guides/       # Workspace P.T.C.F. 指南、Gems 重写器与 Google Skills 课程")
    lines.append("│   ├── 08-notebooks/                           # 官方 Jupyter Notebook (.ipynb) 实战源码")
    lines.append("│   └── 09-auto-discovered/                     # 定时爬虫新发现的在服官方提示词文档归档区")
    lines.append("├── scripts/")
    lines.append("│   ├── mirror_lib/                             # 核心库（Keep-Alive 连接池、模型生命周期引擎、DOM 解析器、防污染护栏、原子 I/O）")
    lines.append("│   ├── sync_mirrors.py                         # 增量同步、自动发现与下线模型净除 CLI（支持 --discover / --prune-retired / --check）")
    lines.append("│   ├── render_readme.py                        # 确定性 README/CSV 渲染器与 GitHub Step Summary 报表生成器")
    lines.append("│   └── verify_links.py                         # 双通道（web_url + raw_url）并发存活、下线预警与 301/308 迁移巡检器")
    lines.append("└── tests/                                      # 零网络依赖自动化单元测试套件（unittest）")
    lines.append("```\n")

    lines.append("### 本地运维与校验命令\n")
    lines.append("```bash")
    lines.append("# 1. 运行全量离线单元测试套件（零警告严格模式）")
    lines.append("python -W error -m unittest discover -s tests -v\n")
    lines.append("# 2. 自动扫描 15 个官方源发现新链接 + 增量更新镜像 + 自动清理已下线停服模型专属文档")
    lines.append("python scripts/sync_mirrors.py --discover\n")
    lines.append("# 3. 仅预览自动发现、拟清理下线模型与即将到期弃用预警（不修改任何本地文件）")
    lines.append("python scripts/sync_mirrors.py --discover --dry-run\n")
    lines.append("# 4. 独立执行下线模型清理检查（或使用 --no-prune-retired 临时跳过 / --force-prune 突破熔断阈值）")
    lines.append("python scripts/sync_mirrors.py --prune-retired\n")
    lines.append("# 5. 单点调试指定 ID/关键词或指定分类目录（自动无损合并回 catalog.json）")
    lines.append("python scripts/sync_mirrors.py --only prompt-optimizer --force")
    lines.append("python scripts/sync_mirrors.py --category 08-notebooks\n")
    lines.append("# 6. 离线一致性自检（校验本地文件存在性、SHA-256/body_sha256、Schema 唯一性、README 同步与孤儿文件）")
    lines.append("python scripts/sync_mirrors.py --check\n")
    lines.append("# 7. 双通道（web_url + raw_url）并发巡检官方链接存活、退役状态与 301/308 永久重定向漂移")
    lines.append("python scripts/verify_links.py")
    lines.append("```\n")

    readme_text = ("\n".join(lines) + "\n").replace("\r\n", "\n").replace("\r", "\n")
    return csv_bytes, readme_text.encode("utf-8")


def _load_json_dict(path: Path) -> dict[str, Any]:
    raw_text = path.read_text(encoding="utf-8")
    parsed = json.loads(raw_text)
    if not isinstance(parsed, dict):
        raise TypeError(f"Expected JSON object at root of {path}")
    return parsed


def render_all(root: Path = ROOT) -> tuple[bool, bool]:
    """Deterministically render `data/catalog.csv` and `README.md` from `data/catalog.json`."""
    catalog_path = root / "data" / "catalog.json"
    if not catalog_path.exists():
        raise FileNotFoundError(f"Catalog file not found: {catalog_path}")
    catalog = _load_json_dict(catalog_path)
    csv_bytes, readme_bytes = build_expected_outputs(catalog)
    csv_changed = _write_if_changed_bytes(root / "data" / "catalog.csv", csv_bytes)
    readme_changed = _write_if_changed_text(root / "README.md", readme_bytes.decode("utf-8"))
    return csv_changed, readme_changed


def _format_bytes_human(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024.0:.1f} KB"
    return f"{num_bytes / (1024.0 * 1024.0):.2f} MB"


def format_commit_message(report: dict[str, Any] | None, *, commit_date: str, fallback_files: int = 0) -> str:
    """
    Build a deterministic single-line git commit subject from a `sync_mirrors.py` JSON report.
    Eliminates fragile inline shell/Python quote-escaping in GitHub Actions YAML.
    """
    clean_date = re.sub(r"[^0-9-]", "", str(commit_date or "")).strip() or datetime.now(UTC).strftime("%Y-%m-%d")
    stats = report.get("stats", {}) if isinstance(report, dict) and isinstance(report.get("stats"), dict) else {}

    parts: list[str] = []
    newly_disc = int(stats.get("newly_discovered") or 0)
    created = int(stats.get("created") or 0)
    updated = int(stats.get("updated") or 0)
    pruned = int(stats.get("pruned_retired") or 0)

    if newly_disc > 0:
        parts.append(f"+{newly_disc} new")
    elif created > 0:
        parts.append(f"+{created} created")
    if updated > 0:
        parts.append(f"~{updated} updated")
    if pruned > 0:
        parts.append(f"-{pruned} retired")

    healed = len(report.get("healed_redirects", [])) if isinstance(report, dict) and isinstance(report.get("healed_redirects"), list) else 0
    if healed > 0:
        parts.append(f"{healed} healed")

    detail = ", ".join(parts) if parts else f"{max(0, int(fallback_files))} files"
    return f"chore(sync): auto-sync Gemini prompt docs ({clean_date}: {detail})"


def format_step_summary(report: dict[str, Any]) -> str:
    """Format a `sync_mirrors.py --report-json` payload into a rich GitHub Actions Step Summary."""
    stats = report.get("stats", {}) if isinstance(report.get("stats"), dict) else {}
    elapsed = report.get("elapsed_seconds", 0)

    md: list[str] = [
        "## 🔄 Gemini Prompt Docs Daily Sync & Lifecycle Summary\n",
        f"- **Elapsed Time**: `{elapsed}s`",
        f"- **Total Active Registered Mirrors**: `{stats.get('total_registered', 0)}`",
        "",
        "| Metric | Count |",
        "| :--- | ---: |",
        f"| ✨ Newly Discovered Active Links | **{stats.get('newly_discovered', 0)}** |",
        f"| 🗑️ Pruned Retired Model Links | **{stats.get('pruned_retired', 0)}** |",
        f"| 🚫 Blocked Retired Discovery Candidates | `{stats.get('skipped_retired_discovery', 0)}` |",
        f"| ⏳ Upcoming Deprecation Warnings | `{stats.get('deprecated_upcoming', 0)}` |",
        f"| 🆕 Newly Created Mirrors | **{stats.get('created', 0)}** |",
        f"| 📝 Content Updated Mirrors | **{stats.get('updated', 0)}** |",
        f"| ⚡ HTTP `304 Not Modified` Hits | `{stats.get('not_modified_304', 0)}` |",
        f"| 🔒 Unchanged `SHA-256` Skips | `{stats.get('unchanged_hash', 0)}` |",
        f"| 🛡️ Anti-Shrinkage Guarded | `{stats.get('shrunk_guarded', 0)}` |",
        f"| ♻️ Cached Fallback on Error | `{stats.get('kept_cached_on_error', 0)}` |",
        f"| ❌ Unrecovered Failures | `{stats.get('failed', 0)}` |",
        "",
    ]

    if report.get("prune_circuit_breaker_tripped"):
        blocked = report.get("blocked_prune_candidates", [])
        md.append("> [!CAUTION]")
        md.append(
            f"> **🛑 防灾难熔断已触发（Blast-Radius Circuit Breaker）**：单次拟清理条目数（`{len(blocked)}` 项）超过安全阈值，已自动拒绝执行破坏性删除并完整保留本地镜像！人工核实无误后可通过 `--force-prune` 确认执行。\n"
        )
        if blocked:
            md.append("### 🛑 熔断拦截待人工复核清单\n")
            for b in blocked:
                md.append(
                    f"- **`{b['id']}`** ({b['web_url']}) — `{b.get('evidence', '')}`: {escape_markdown_table_cell(redact_secrets(b.get('reason', '')))}"
                )
            md.append("")

    pruned = report.get("pruned_retired_items", [])
    if pruned:
        md.append("### 🗑️ 已自动清理下线模型链接\n")
        for p in pruned:
            models_str = ", ".join(p.get("subject_models", [])) or "N/A"
            md.append(
                f"- **`{p['id']}`** (`{models_str}`) — `{p.get('evidence', '')}`: {escape_markdown_table_cell(redact_secrets(p.get('reason', '')))} ([原链接]({p['web_url']}))"
            )
        md.append("")

    skipped_disc = report.get("skipped_retired_candidates", [])
    if skipped_disc:
        md.append("### 🚫 发现阶段已拦截下线模型候选\n")
        for s in skipped_disc:
            models_str = ", ".join(s.get("subject_models", [])) or "N/A"
            md.append(
                f"- `{s['web_url']}` (`{models_str}`) — `{s.get('evidence', '')}`: {escape_markdown_table_cell(redact_secrets(s.get('reason', '')))}"
            )
        md.append("")

    upcoming = report.get("deprecated_upcoming_items", [])
    if upcoming:
        md.append("### ⏳ 即将到期弃用模型预警\n")
        for u in upcoming:
            models_str = ", ".join(u.get("subject_models", []))
            repl = f" → 建议迁移 `{u['replacement']}`" if u.get("replacement") else ""
            md.append(
                f"- **`{u['id']}`** (`{models_str}`, 预计停服/自动路由日期: `{u.get('shutdown_date') or '待定'}`{repl}): [官方网页]({u['web_url']})"
            )
        md.append("")

    telemetry = report.get("domain_telemetry", [])
    if telemetry:
        md.append("### 🌐 Per-Domain HTTP & Cache Telemetry\n")
        md.append(
            "| Domain | Requests | Keep-Alive Reuse | `304` Hit Rate | Downloaded | Avg Latency | Errors / 429 / Breaker |"
        )
        md.append("| :--- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for t in telemetry:
            domain = escape_markdown_table_cell(t.get("domain", "unknown"))
            reqs = t.get("requests", 0)
            reused = f"{t.get('reused_connections', 0)} ({t.get('reuse_rate_pct', 0.0)}%)"
            hits_304 = f"{t.get('status_304', 0)} ({t.get('hit_304_rate_pct', 0.0)}%)"
            dl = _format_bytes_human(int(t.get("bytes_downloaded", 0)))
            avg_lat = f"{t.get('avg_latency_ms', 0.0)} ms"
            err_col = f"{t.get('errors', 0)} / {t.get('rate_limited', 0)} / {t.get('circuit_breaker_trips', 0)}"
            md.append(f"| `{domain}` | `{reqs}` | `{reused}` | `{hits_304}` | `{dl}` | `{avg_lat}` | `{err_col}` |")
        md.append("")

    newly = report.get("newly_discovered_items", [])
    if newly:
        md.append("### ✨ Newly Discovered Official Pages\n")
        for item in newly:
            md.append(
                f"- **`{item['id']}`** ({item['cat']}): [{escape_markdown_table_cell(item['title_en'])}]({item['web_url']})"
            )
        md.append("")

    updated = report.get("updated_items", [])
    if updated:
        md.append("### 📝 Updated / Created Mirrors\n")
        for item in updated:
            md.append(
                f"- **`{item['id']}`** (`{item['action']}`, `{item['bytes']} B`): [{escape_markdown_table_cell(item['title_zh'])}]({item['url']})"
            )
        md.append("")

    healed = report.get("healed_redirects", [])
    if healed:
        md.append("### 🔧 Self-Healed Permanent Redirects (`--fix-redirects`)\n")
        for h in healed:
            md.append(f"- **`{h['id']}`** (`{h.get('field', 'web_url')}`): `{h['from']}` → `{h['to']}`")
        md.append("")

    backfilled = report.get("backfilled_raw_urls", [])
    if backfilled:
        md.append("### 📌 Backfilled Native Raw Markdown URLs (`--backfill-raw-urls`)\n")
        for b in backfilled:
            md.append(f"- **`{b['id']}`**: `{b['raw_url']}`")
        md.append("")

    for section_title, key in (
        ("### ⚠️ Permanent Upstream Issues (404 / 410 / Soft-404)", "permanent_issues"),
        ("### 🛡️ Anti-Corruption / Shrinkage Guard Alerts", "guarded_items"),
        ("### ⏳ Transient Upstream Warnings (Cached Mirror Preserved)", "transient_warnings"),
    ):
        arr = report.get(key, [])
        if arr:
            md.append(f"{section_title}\n")
            for entry in arr:
                diag = redact_secrets(entry.get("diagnostic", ""))
                md.append(f"- **`{entry['id']}`** ({entry['url']}): `{diag}`")
            md.append("")

    drifts = report.get("redirect_drifts", [])
    if drifts:
        md.append("### 🔀 Permanent Redirect Drifts (`301` / `308`)\n")
        for d in drifts:
            md.append(f"- **`{d['id']}`**: `{d['from']}` → `{d['to']}`")
        md.append("")

    disc_warns = report.get("discovery_warnings", [])
    if disc_warns:
        md.append("### 🔎 Discovery & Lifecycle Feed Warnings\n")
        for w in disc_warns:
            md.append(f"- `{escape_markdown_table_cell(redact_secrets(w))}`")
        md.append("")

    orphans = report.get("orphan_files", [])
    if orphans:
        md.append("### 🧹 Untracked Orphan Mirror Files\n")
        for o in orphans:
            md.append(f"- `{o}`")
        md.append("")

    return "\n".join(md) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render README.md, catalog.csv, Step Summary, or CI commit message.")
    ap.add_argument("--root", type=Path, default=None, help="Repository root path (or set GEMINI_DOCS_ROOT)")
    ap.add_argument(
        "--step-summary-from",
        type=Path,
        default=None,
        help="Read sync report JSON and print GitHub Step Summary Markdown to stdout",
    )
    ap.add_argument(
        "--commit-msg-from",
        type=Path,
        default=None,
        help="Read sync report JSON (if present) and print deterministic git commit message to stdout",
    )
    ap.add_argument("--commit-date", type=str, default="", help="Commit date label YYYY-MM-DD for --commit-msg-from")
    ap.add_argument("--fallback-count", type=int, default=0, help="Staged file count fallback for --commit-msg-from")
    args = ap.parse_args(argv)

    try:
        if args.commit_msg_from is not None:
            rep_obj: dict[str, Any] | None = None
            if args.commit_msg_from.exists():
                try:
                    rep_obj = _load_json_dict(args.commit_msg_from)
                except (OSError, UnicodeDecodeError, TypeError, ValueError, json.JSONDecodeError) as exc:
                    log_event("WARN", "render:commit-msg", f"Ignoring unreadable sync report ({exc}); using file count fallback.")
            print(
                format_commit_message(
                    rep_obj,
                    commit_date=args.commit_date,
                    fallback_files=max(0, args.fallback_count),
                )
            )
            return 0

        if args.step_summary_from is not None:
            if not args.step_summary_from.exists():
                sys.stdout.write("## ⚠️ Sync report file not found\n")
                return 0
            try:
                rep = _load_json_dict(args.step_summary_from)
            except (OSError, UnicodeDecodeError, TypeError, ValueError, json.JSONDecodeError) as exc:
                log_event("WARN", "render:step-summary", f"Failed to parse sync report {args.step_summary_from}: {exc}")
                sys.stdout.write(f"## ⚠️ Sync report unreadable (`{escape_markdown_table_cell(redact_secrets(exc))}`)\n")
                return 0
            sys.stdout.write(format_step_summary(rep))
            return 0

        repo_root = resolve_repo_root(args.root)
        csv_changed, readme_changed = render_all(repo_root)
        log_event(
            "INFO",
            "render",
            f"Rendered outputs (csv_updated={csv_changed}, readme_updated={readme_changed}) at {repo_root}",
        )
        return 0
    except KeyboardInterrupt:
        log_event("WARN", "render", "Interrupted by user (SIGINT).")
        return 130
    except Exception as exc:  # noqa: BLE001
        log_event("ERROR", "render", f"Fatal render error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
