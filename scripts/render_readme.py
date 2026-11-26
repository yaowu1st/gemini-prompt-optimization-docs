#!/usr/bin/env python3
"""Generate README.md and data/catalog.csv from data/catalog.json."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CAT_META = [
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
        "三、Google Cloud 企业级提示词设计与调优全套指南（含 Model Armor 与 Gemini 4 / 3.8 规范）",
        "将提示词调优拆解为清晰指令、XML/Markdown 结构化分隔、上下文、Few-Shot、任务拆解、CoT 推理、思考模式、System Instructions、参数实验、多模态、提示注入防护及 Gemini 4 / 3.8 专属行为约定。",
    ),
    (
        "04-aistudio-gemini-api-docs",
        "四、Gemini Developer API / Google AI Studio 官方提示词与推理优化文档",
        "涵盖核心提示词工程策略、Thinking 思考控制、百万长上下文排布、长解码续航、Structured Outputs、上下文缓存及全模态（图像/视频/世界模型/音乐/语音/Live/LearnLM）提示词指南。",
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
        "由每日凌晨 04:00（北京时间）运行的自动巡检爬虫从 Google 各大官方文档站索引、导航树与 GitHub 官方仓库中新捕获并自动归档的网页与 Notebook。",
    ),
]


def render_all(root: Path = ROOT) -> None:
    catalog_path = root / "data" / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    resources = catalog.get("resources", [])
    portal_only = catalog.get("portal_only_links", [])

    # 1. Write data/catalog.csv (deterministic, no volatile timestamps)
    csv_path = root / "data" / "catalog.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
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
            w.writerow(
                [
                    r["id"],
                    r["cat"],
                    r["title_zh"],
                    r["title_en"],
                    r["web_url"],
                    r.get("local_path", ""),
                    r.get("source_mode", ""),
                    r.get("bytes", 0),
                    r.get("sha256", ""),
                ]
            )
        for p in portal_only:
            w.writerow(
                [
                    p["id"],
                    p["cat"],
                    p["title_zh"],
                    p["title_en"],
                    p["web_url"],
                    "",
                    "online_portal",
                    0,
                    "",
                ]
            )

    # 2. Render README.md
    total_entries = len(resources) + len(portal_only)
    mirrored_ok = sum(1 for r in resources if r.get("status") == "ok")
    nb_count = sum(1 for r in resources if r.get("ext") == "ipynb")

    lines: list[str] = []
    lines.append("# Gemini 官方提示词设计与自动优化全量文档库（全景导航 + 自动追更镜像）\n")
    lines.append(
        "> **仓库定位**：一站式收录并**每日自动巡检追更** Google 全生态（**Google Cloud / Vertex AI**、**Google AI Studio / Gemini API**、**Agent Development Kit (ADK)**、**Google Antigravity**、**Gemini Code Assist / CLI**、**Firebase / Genkit**、**Chrome / Android 端侧 Gemini Nano**、**Google Workspace & Gemini Apps**）中**所有与提示词设计（Prompt Design）、提示词工程（Prompt Engineering）及自动化提示词优化（Automated Prompt Optimization）相关的官方网页链接与原版离线镜像**。\n"
    )
    lines.append("## 📊 收录统计与自动化状态\n")
    lines.append(f"- **收录官方网页/资源总数**：**{total_entries} 项**（含 **{nb_count} 份**官方 `.ipynb` 实战 Notebook 原件）")
    lines.append(
        f"- **本地离线归档文件数**：**{mirrored_ok} 份**（位于 [`mirrors/`](./mirrors/) 目录，支持 `ETag` / `Last-Modified` 条件请求与正文 `SHA-256` 去重增量更新）"
    )
    lines.append(
        "- **云端定时自动追更**：通过 GitHub Actions（[`.github/workflows/daily-sync.yml`](./.github/workflows/daily-sync.yml)）于**北京时间每天凌晨 04:00** 自动扫描各大官方文档站索引，发现新发布的提示词文档/Notebook 后自动拉取归档并更新本目录"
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

    for cat_key, cat_title, cat_desc in CAT_META:
        cat_items = [r for r in resources if r["cat"] == cat_key]
        cat_portals = [p for p in portal_only if p["cat"] == cat_key]
        if not cat_items and not cat_portals and cat_key == "09-auto-discovered":
            # Only render section 10 once new auto-discovered items arrive, or show clean placeholder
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
            local_link = f"[`{r['id']}.{r['ext']}`](./{r['local_path']})" if r.get("local_path") else "*(待同步)*"
            lines.append(
                f"| {idx} | **{r['title_zh']}** | {r['title_en']} | [官方网页]({r['web_url']}) | {local_link} |"
            )
            idx += 1
        for p in cat_portals:
            lines.append(
                f"| {idx} | **{p['title_zh']}** | {p['title_en']} | [官方入口]({p['web_url']}) | *(在线交互入口/超大语料)* |"
            )
            idx += 1
        lines.append("")

    lines.append("---\n")
    lines.append("## 🛠️ 仓库架构与自动化运维命令\n")
    lines.append("```text")
    lines.append("gemini-prompt-optimization-docs/")
    lines.append("├── .github/workflows/")
    lines.append("│   └── daily-sync.yml                          # GitHub Actions 每日 04:00 (UTC+8) 自动发现新链接与增量同步工作流")
    lines.append("├── README.md                                   # 全景分类导航手册（由 render_readme.py 自动生成）")
    lines.append("├── data/")
    lines.append("│   ├── sources.json                            # 核心数据源配置（人工精选列表 + 自动发现列表）")
    lines.append(f"│   ├── catalog.json                            # {total_entries} 项官方资源的完整结构化元数据与 SHA-256/ETag 缓存索引")
    lines.append("│   └── catalog.csv                             # UTF-8-BOM 编码表格索引（可直接用 Excel 打开筛选）")
    lines.append(f"├── mirrors/                                    # {mirrored_ok} 份官方原版文档与实战 Notebook 离线镜像")
    lines.append("│   ├── 01-cloud-prompt-optimizer/              # Cloud / Vertex AI 自动提示词优化器与 Python SDK 参考")
    lines.append("│   ├── 02-agent-optimization-and-example-store/# ADK GEPA 指令优化、上下文压缩、CX Agent Studio 与 Example Store")
    lines.append("│   ├── 03-cloud-prompt-design-strategies/      # Cloud 企业级提示词设计策略、Model Armor 防注入与 Gemini 4 / 3.8 规范")
    lines.append("│   ├── 04-aistudio-gemini-api-docs/            # Google AI Studio / Gemini API 提示词与多模态指南")
    lines.append("│   ├── 05-devtools-code-assist-cli-antigravity/# Antigravity 全套、Gemini CLI 系统提示覆写、Code Assist、Playbook 与 SQL")
    lines.append("│   ├── 06-firebase-genkit-and-on-device-nano/  # Firebase 服务端模板全套、Genkit Dotprompt 与端侧 Gemini Nano")
    lines.append("│   ├── 07-workspace-consumer-and-guides/       # Workspace P.T.C.F. 指南、Gems 重写器与 Google Skills 课程")
    lines.append("│   ├── 08-notebooks/                           # 官方 Jupyter Notebook (.ipynb) 实战源码")
    lines.append("│   └── 09-auto-discovered/                     # 定时爬虫新发现的官方提示词文档归档区")
    lines.append("└── scripts/")
    lines.append("    ├── sync_mirrors.py                         # 核心增量爬虫（支持 --discover 自动发现新链接、ETag 条件请求、指数退避重试）")
    lines.append("    ├── render_readme.py                        # 根据 catalog.json 自动重绘 README.md 与 catalog.csv")
    lines.append("    └── verify_links.py                         # 并发巡检所有官方链接存活状态并输出 JSON/控制台报告")
    lines.append("```\n")

    lines.append("### 本地手动运行命令\n")
    lines.append("```bash")
    lines.append("# 1. 自动扫描 Google 各大文档站发现新链接 + 增量更新有变动的镜像 + 自动重绘 README/CSV")
    lines.append("python scripts/sync_mirrors.py --discover\n")
    lines.append("# 2. 仅执行增量同步（利用 ETag / Last-Modified 秒级跳过未修改页面）")
    lines.append("python scripts/sync_mirrors.py\n")
    lines.append("# 3. 强制全量重抓所有镜像（忽略本地 HTTP 缓存头）")
    lines.append("python scripts/sync_mirrors.py --force\n")
    lines.append("# 4. 仅预览可发现哪些新链接（不写入文件）")
    lines.append("python scripts/sync_mirrors.py --discover --dry-run\n")
    lines.append("# 5. 并发巡检全部官方链接的 HTTP 状态码")
    lines.append("python scripts/verify_links.py")
    lines.append("```\n")

    (root / "README.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    render_all()
    print("Generated README.md and data/catalog.csv successfully!")
