# Gemini 官方提示词设计与自动优化全量文档库（全景导航 + 自动追更镜像）

> **仓库定位**：一站式收录并**每日自动巡检追更** Google 全生态（**Google Cloud / Vertex AI**、**Google AI Studio / Gemini API**、**Agent Development Kit (ADK)**、**Google Antigravity**、**Gemini Code Assist / CLI**、**Firebase / Genkit**、**Chrome / Android 端侧 Gemini Nano**、**Google Workspace & Gemini Apps**）中**所有在服（Active）的提示词设计（Prompt Design）、提示词工程（Prompt Engineering）及自动化提示词优化（Automated Prompt Optimization）官方网页链接与原版离线镜像**，并自动拦截与净除全网已下线停服（Retired / Shut down）的旧模型专属文档。

## 📊 收录统计与自动化状态

- **收录在服官方网页/资源总数**：**201 项**（含 **151 份**官方原生 Markdown 源码与 **39 份**官方 `.ipynb` 实战 Notebook 原件）
- **本地离线归档文件数**：**198 份**（位于 [`mirrors/`](./mirrors/) 目录，支持 HTTP Keep-Alive 连接复用、原生 `.md.txt`/`.md` 自动探测、`ETag`/`Last-Modified` 条件请求、正文 `SHA-256` 零噪声去重、已下线模型全生命周期净除与防灾难熔断保护）
- **云端定时自动追更与退役净除**：通过 GitHub Actions（[`.github/workflows/daily-sync.yml`](./.github/workflows/daily-sync.yml)）于**北京时间每天凌晨 04:00** 先运行离线单测门禁，再同步拉取官方模型生命周期表、扫描 15 个官方源归档新文档、清理已正式停服模型专属条目并输出 `$GITHUB_STEP_SUMMARY` 巡检报表
- **配置与机器可读索引**：数据源定义 [`data/sources.json`](./data/sources.json) ｜ 完整元数据 [`data/catalog.json`](./data/catalog.json) ｜ Excel 书签表 [`data/catalog.csv`](./data/catalog.csv)

---

## ⚡ 核心速查：Google 官方有哪些「自动优化提示词」的工具？

如果您不想纯靠人工反复试错，Google 官方目前在不同层级提供了 **5 套原生自动提示词优化能力**：

1. **Vertex AI / Cloud Prompt Optimizer（模型级自动优化器）**：支持 **Zero-shot**（零样本毫秒级重写提示词/系统指令，含 `gemini_nano` 端侧压缩模式）、**Few-shot**（根据错误样例与反馈修正指令）和 **Data-driven APO**（基于评估数据集与自定义指标批量迭代寻优）。详见 [第一章](#一自动提示词优化器与底层-sdk-参考vertex-ai--cloud-prompt-optimizer) 与 [第八章专项 Notebook](#八官方实战-jupyter-notebooksavertex-ai-prompt-optimizer-与安全防护代码集)。
2. **ADK Agent Optimizer（智能体级系统指令自动进化）**：在 Google Agent Development Kit 中通过 `adk optimize` 命令、`SimplePromptOptimizer` 或基于遗传帕累托反射进化的 **`GEPA` (`GEPARootAgentPromptOptimizer`)** 自动重写与演化 Agent 的根级 System Instructions，并配合 `Context Compaction` 自动压缩长对话上下文。详见 [第二章](#二智能体提示词进化优化adk--gepa上下文压缩与动态示例库example-store)。
3. **Example Store（动态 Few-Shot 检索优化）**：将高质量示例存入向量库，每次推理时按语义动态检索最匹配的 Few-Shot 示例注入提示词，兼顾准确率与 Token 成本。详见 [第二章](#二智能体提示词进化优化adk--gepa上下文压缩与动态示例库example-store)。
4. **Firebase Server Prompt Templates + Remote Config / Genkit Dotprompt**：将提示词与代码解耦、存储在服务端防泄露，并结合线上指标做多版本提示词 A/B 实验。详见 [第六章](#六移动端--web-全栈firebase--genkit与端侧小模型gemini-nano--gemma)。
5. **Gemini Apps 内置 Gems 指令重写器（消费级一键扩写）**：在创建自定义 Gem 时点击指令框右下角的重写图标，由 Gemini 按角色/任务/格式结构自动扩写优化提示词。详见 [第七章](#七日常办公google-workspace消费级-gems-指令重写实训课与白皮书)。

---

## 🧭 全量官方网页与本地离线镜像目录

### 一、自动提示词优化器与底层 SDK 参考（Vertex AI / Cloud Prompt Optimizer）

涵盖零样本实时重写、少样本修正、基于评估集的数据驱动迭代优化（APO）、AI 辅助编写、模板版本管理及底层 Python SDK API 参考。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **提示词优化器总览** | Optimize prompts | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-optimizer) | [`cloud-prompt-optimizer.md`](./mirrors/01-cloud-prompt-optimizer/cloud-prompt-optimizer.md) |
| 2 | **零样本实时提示词优化器** | Zero-shot optimizer | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/zero-shot-optimizer) | [`cloud-zero-shot-optimizer.md`](./mirrors/01-cloud-prompt-optimizer/cloud-zero-shot-optimizer.md) |
| 3 | **少样本提示词优化器** | Few-shot prompt optimizer | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/few-shot-optimizer) | [`cloud-few-shot-optimizer.md`](./mirrors/01-cloud-prompt-optimizer/cloud-few-shot-optimizer.md) |
| 4 | **数据驱动提示词优化器 (APO)** | Data-driven prompt optimizer | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/data-driven-optimizer) | [`cloud-data-driven-optimizer.md`](./mirrors/01-cloud-prompt-optimizer/cloud-data-driven-optimizer.md) |
| 5 | **使用 AI 辅助提示词编写工具** | Use AI-powered prompt writing tools | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/ai-powered-prompt-writing) | [`cloud-ai-powered-prompt-writing.md`](./mirrors/01-cloud-prompt-optimizer/cloud-ai-powered-prompt-writing.md) |
| 6 | **提示词迭代策略** | Prompt iteration strategies | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-iteration) | [`cloud-prompt-iteration.md`](./mirrors/01-cloud-prompt-optimizer/cloud-prompt-iteration.md) |
| 7 | **对比与评估不同提示词** | Compare prompts | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/compare-prompts) | [`cloud-compare-prompts.md`](./mirrors/01-cloud-prompt-optimizer/cloud-compare-prompts.md) |
| 8 | **使用提示词模板** | Use prompt templates | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-templates) | [`cloud-prompt-templates.md`](./mirrors/01-cloud-prompt-optimizer/cloud-prompt-templates.md) |
| 9 | **提示词管理与共享** | Prompt sharing | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompt-sharing) | [`cloud-prompt-sharing.md`](./mirrors/01-cloud-prompt-optimizer/cloud-prompt-sharing.md) |
| 10 | **Prompt Management 类参考总览** | Prompt management classes reference | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/models/prompt-classes) | [`cloud-prompt-classes-ref.md`](./mirrors/01-cloud-prompt-optimizer/cloud-prompt-classes-ref.md) |
| 11 | **Python SDK prompt_optimizer 模块参考** | Python SDK vertexai._genai.prompt_optimizer | [官方网页](https://docs.cloud.google.com/python/docs/reference/vertexai/latest/vertexai._genai.prompt_optimizer.html) | [`sdk-python-prompt-optimizer.md`](./mirrors/01-cloud-prompt-optimizer/sdk-python-prompt-optimizer.md) |
| 12 | **Python SDK prompts 版本管理模块参考** | Python SDK vertexai._genai.prompts | [官方网页](https://docs.cloud.google.com/python/docs/reference/vertexai/latest/vertexai._genai.prompts.html) | [`sdk-python-prompts.md`](./mirrors/01-cloud-prompt-optimizer/sdk-python-prompts.md) |
| 13 | **Python SDK OptimizeConfig 配置类参考** | Python SDK OptimizeConfig | [官方网页](https://docs.cloud.google.com/python/docs/reference/vertexai/latest/vertexai._genai.types.OptimizeConfig.html) | [`sdk-python-optimize-config.md`](./mirrors/01-cloud-prompt-optimizer/sdk-python-optimize-config.md) |
| 14 | **Python SDK OptimizeTarget 目标类参考** | Python SDK OptimizeTarget | [官方网页](https://docs.cloud.google.com/python/docs/reference/vertexai/latest/vertexai._genai.types.OptimizeTarget.html) | [`sdk-python-optimize-target.md`](./mirrors/01-cloud-prompt-optimizer/sdk-python-optimize-target.md) |

### 二、智能体提示词进化优化（ADK / GEPA）、上下文压缩与动态示例库（Example Store）

涵盖 Agent 系统指令自动进化算法（`adk optimize`、`SimplePromptOptimizer`、`GEPARootAgentPromptOptimizer`）、ADK 上下文自动压缩与渐进式加载、CX Agent Studio、动态 Few-Shot 检索注入及配套评估基准。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **智能体提示词自动优化** | Optimize agent prompts | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/optimize-agent) | [`cloud-optimize-agent.md`](./mirrors/02-agent-optimization-and-example-store/cloud-optimize-agent.md) |
| 2 | **ADK 智能体提示词自动优化器 (SimplePromptOptimizer & GEPA)** | ADK Optimization (adk optimize) | [官方网页](https://adk.dev/optimize/) | [`adk-optimize.md`](./mirrors/02-agent-optimization-and-example-store/adk-optimize.md) |
| 3 | **动态 Few-Shot 示例库总览** | Example Store overview | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/overview) | [`example-store-overview.md`](./mirrors/02-agent-optimization-and-example-store/example-store-overview.md) |
| 4 | **Example Store 快速入门** | Example Store quickstart | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/quickstart) | [`example-store-quickstart.md`](./mirrors/02-agent-optimization-and-example-store/example-store-quickstart.md) |
| 5 | **创建 Example Store 实例** | Create an Example Store | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/create-examplestore) | [`example-store-create.md`](./mirrors/02-agent-optimization-and-example-store/example-store-create.md) |
| 6 | **上传动态 Few-Shot 示例** | Upload examples to Example Store | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/upload-examples) | [`example-store-upload.md`](./mirrors/02-agent-optimization-and-example-store/example-store-upload.md) |
| 7 | **检索动态示例注入提示词** | Retrieve examples from Example Store | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/retrieve-examples) | [`example-store-retrieve.md`](./mirrors/02-agent-optimization-and-example-store/example-store-retrieve.md) |
| 8 | **在 Agent Studio 中设计智能体指令** | Design agents in Agent Studio | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-studio/design-agents) | [`agent-studio-design-agents.md`](./mirrors/02-agent-optimization-and-example-store/agent-studio-design-agents.md) |
| 9 | **将 Agent Studio 提示词部署为应用** | Deploy Agent Studio prompt as a web application | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-studio/deploy-vais-prompt) | [`agent-studio-deploy-prompt.md`](./mirrors/02-agent-optimization-and-example-store/agent-studio-deploy-prompt.md) |
| 10 | **Gen AI 评估服务总览 (提示词调优基准)** | Gen AI evaluation service overview | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview) | [`cloud-eval-overview.md`](./mirrors/02-agent-optimization-and-example-store/cloud-eval-overview.md) |
| 11 | **双盲并排对比评估 (Side-by-side eval)** | Side-by-side evaluation | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval) | [`cloud-side-by-side-eval.md`](./mirrors/02-agent-optimization-and-example-store/cloud-side-by-side-eval.md) |
| 12 | **自适应评分量表指标详情 (Rubric metrics)** | Rubric metric details | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details) | [`cloud-rubric-metrics.md`](./mirrors/02-agent-optimization-and-example-store/cloud-rubric-metrics.md) |
| 13 | **ADK LLM Agents 系统指令与动态模板设计** | ADK LLM Agents & Instructions | [官方网页](https://adk.dev/agents/llm-agents/) | [`adk-llm-agents-instructions.md`](./mirrors/02-agent-optimization-and-example-store/adk-llm-agents-instructions.md) |
| 14 | **ADK 上下文工程总览 (Context Management)** | ADK Context Overview | [官方网页](https://adk.dev/context/) | [`adk-context-management.md`](./mirrors/02-agent-optimization-and-example-store/adk-context-management.md) |
| 15 | **ADK 上下文自动压缩优化 (Context Compaction)** | ADK Context Compaction | [官方网页](https://adk.dev/context/compaction/) | [`adk-context-compaction.md`](./mirrors/02-agent-optimization-and-example-store/adk-context-compaction.md) |
| 16 | **ADK 上下文缓存优化 (Context Caching)** | ADK Context Caching | [官方网页](https://adk.dev/context/caching/) | [`adk-context-caching.md`](./mirrors/02-agent-optimization-and-example-store/adk-context-caching.md) |
| 17 | **ADK Skills 渐进式指令按需加载优化** | ADK Skills (Progressive Instruction Loading) | [官方网页](https://adk.dev/skills/) | [`adk-skills-progressive-disclosure.md`](./mirrors/02-agent-optimization-and-example-store/adk-skills-progressive-disclosure.md) |
| 18 | **ADK 智能体与指令评估体系 (adk eval)** | ADK Agent Evaluation | [官方网页](https://adk.dev/evaluate/) | [`adk-evaluate.md`](./mirrors/02-agent-optimization-and-example-store/adk-evaluate.md) |
| 19 | **CX Agent Studio 智能体指令编写规范** | CX Agent Studio Instructions | [官方网页](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/instruction) | [`cx-agent-studio-instructions.md`](./mirrors/02-agent-optimization-and-example-store/cx-agent-studio-instructions.md) |
| 20 | **CX Agent Studio 提示词安全护栏配置** | CX Agent Studio Guardrails | [官方网页](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail) | [`cx-agent-studio-guardrails.md`](./mirrors/02-agent-optimization-and-example-store/cx-agent-studio-guardrails.md) |
| 21 | **CX Agent Studio 智能体效果评估** | CX Agent Studio Evaluation | [官方网页](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation) | [`cx-agent-studio-evaluation.md`](./mirrors/02-agent-optimization-and-example-store/cx-agent-studio-evaluation.md) |
| 22 | **Cloud 平台级智能体轨迹与响应评估** | Agent evaluation | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation) | [`cloud-agent-evaluation.md`](./mirrors/02-agent-optimization-and-example-store/cloud-agent-evaluation.md) |
| 23 | **模型评估指标底层裁判提示词模板库 (Metric prompt templates)** | Metric prompt templates for model-based evaluation | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/metrics-templates) | [`cloud-metrics-prompt-templates.md`](./mirrors/02-agent-optimization-and-example-store/cloud-metrics-prompt-templates.md) |

### 三、Google Cloud 企业级提示词设计与调优全套指南（含 Model Armor 与 Gemini 4 / 3.8 规范）

将提示词调优拆解为清晰指令、XML/Markdown 结构化分隔、上下文、Few-Shot、任务拆解、CoT 推理、思考模式、System Instructions、参数实验、多模态、提示注入防护及 Gemini 4 / 3.8 专属行为约定。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **提示词设计导论** | Introduction to prompting | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/introduction-prompt-design) | [`cloud-intro-prompt-design.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-intro-prompt-design.md) |
| 2 | **提示词策略总览** | Overview of prompting strategies | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-design-strategies) | [`cloud-prompt-design-strategies.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-prompt-design-strategies.md) |
| 3 | **提供清晰具体的指令** | Give clear and specific instructions | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/clear-instructions) | [`cloud-clear-instructions.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-clear-instructions.md) |
| 4 | **结构化提示词设计 (XML/分隔符)** | Structure prompts | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/structure-prompts) | [`cloud-structure-prompts.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-structure-prompts.md) |
| 5 | **添加上下文背景信息** | Add contextual information | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/contextual-information) | [`cloud-contextual-information.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-contextual-information.md) |
| 6 | **引入少样本示例 (Few-shot)** | Include few-shot examples | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/few-shot-examples) | [`cloud-few-shot-examples.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-few-shot-examples.md) |
| 7 | **将复杂任务拆解为更简单的提示词链** | Break down complex tasks into simpler prompts | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/break-down-prompts) | [`cloud-break-down-prompts.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-break-down-prompts.md) |
| 8 | **引导模型解释推理过程 (CoT)** | Instruct the model to explain its reasoning | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/explain-reasoning) | [`cloud-explain-reasoning.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-explain-reasoning.md) |
| 9 | **思考模型专属提示词指南** | Thinking models prompting guide | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking/prompting-guide) | [`cloud-thinking-prompting-guide.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-thinking-prompting-guide.md) |
| 10 | **系统指令概念介绍** | System instructions introduction | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/system-instruction-introduction) | [`cloud-system-instruction-intro.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-system-instruction-intro.md) |
| 11 | **使用系统指令实战配置** | Use system instructions | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/system-instructions) | [`cloud-system-instructions-use.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-system-instructions-use.md) |
| 12 | **安全边界系统指令设计** | Safety system instructions | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/safety-system-instructions) | [`cloud-safety-system-instructions.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-safety-system-instructions.md) |
| 13 | **调整生成参数优化输出** | Experiment with parameter values | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/adjust-parameter-values) | [`cloud-adjust-parameter-values.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-adjust-parameter-values.md) |
| 14 | **内容生成采样参数完整参考** | Content generation parameters | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/content-generation-parameters) | [`cloud-content-gen-params.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-content-gen-params.md) |
| 15 | **控制结构化生成输出 (Response Schema)** | Structured output / Control generated output | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/control-generated-output) | [`cloud-control-generated-output.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-control-generated-output.md) |
| 16 | **多轮对话提示词设计** | Multi-turn chat prompts | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/chat/chat-prompts) | [`cloud-chat-prompts.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-chat-prompts.md) |
| 17 | **设计多模态提示词** | Design multimodal prompts | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/design-multimodal-prompts) | [`cloud-design-multimodal-prompts.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-design-multimodal-prompts.md) |
| 18 | **Gemini 图像生成提示词最佳实践** | Gemini image generation best practices | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/gemini-image-generation-best-practices) | [`cloud-image-gen-best-practices.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-image-gen-best-practices.md) |
| 19 | **视频生成提示词指南** | Video generation prompt guide | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/video-gen-prompt-guide) | [`cloud-video-gen-prompt-guide.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-video-gen-prompt-guide.md) |
| 20 | **视频生成最佳实践** | Best practices for generating videos | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/best-practice) | [`cloud-video-best-practice.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-video-best-practice.md) |
| 21 | **音乐生成提示词指南** | Music generation prompt guide | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/music/music-gen-prompt-guide) | [`cloud-music-gen-prompt-guide.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-music-gen-prompt-guide.md) |
| 22 | **语音合成 (TTS) 提示词指南** | Text-to-speech prompting guide | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/text-to-speech/prompting-guide) | [`cloud-tts-prompting-guide.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-tts-prompting-guide.md) |
| 23 | **Gemini 4 Carbon 开发者行为规范与迁移指南** | Developer's guide to Gemini 4 Carbon | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon) | [`cloud-guide-gemini-4-carbon.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-guide-gemini-4-carbon.md) |
| 24 | **Gemini 4 Argon 开发者行为规范与迁移指南** | Developer's guide to Gemini 4 Argon | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-argon) | [`cloud-guide-gemini-4-argon.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-guide-gemini-4-argon.md) |
| 25 | **Gemini 4 Neon 开发者行为规范与迁移指南** | Developer's guide to Gemini 4 Neon | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-neon) | [`cloud-guide-gemini-4-neon.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-guide-gemini-4-neon.md) |
| 26 | **Gemini 4 Hydrogen 开发者行为规范与迁移指南** | Developer's guide to Gemini 4 Hydrogen | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-hydrogen) | [`cloud-guide-gemini-4-hydrogen.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-guide-gemini-4-hydrogen.md) |
| 27 | **Gemini 3.8 Flash 开发者行为规范指南** | Developer's guide to Gemini 3.8 Flash | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-flash) | [`cloud-guide-gemini-3-8-flash.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-guide-gemini-3-8-flash.md) |
| 28 | **Gemini 3.8 Live 开发者行为规范指南** | Developer's guide to Gemini 3.8 Live | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-live) | [`cloud-guide-gemini-3-8-live.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-guide-gemini-3-8-live.md) |
| 29 | **Vertex AI 官方生成式 AI 提示词模板样例库** | Generative AI prompt samples (Prompt Gallery) | [官方网页](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/prompt-gallery) | [`vertex-prompt-gallery-samples.md`](./mirrors/03-cloud-prompt-design-strategies/vertex-prompt-gallery-samples.md) |
| 30 | **Model Armor 提示词注入检测与输入输出安全防护** | Model Armor overview (Prompt Injection Defense) | [官方网页](https://docs.cloud.google.com/model-armor/overview) | [`cloud-model-armor-overview.md`](./mirrors/03-cloud-prompt-design-strategies/cloud-model-armor-overview.md) |

### 四、Gemini Developer API / Google AI Studio 官方提示词与推理优化文档

涵盖核心提示词工程策略、Thinking 思考控制、百万长上下文排布、长解码续航、Structured Outputs、上下文缓存及全模态（图像/视频/世界模型/音乐/语音/Live）提示词指南。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Gemini API 提示词工程与设计策略总指南** | Prompt design strategies | [官方网页](https://aistudio.google.com/docs/prompting-strategies) | [`aistudio-prompting-strategies.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-prompting-strategies.md) |
| 2 | **思考与推理能力调优指南** | Thinking capabilities | [官方网页](https://aistudio.google.com/docs/thinking) | [`aistudio-thinking.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-thinking.md) |
| 3 | **思考签名与多步推理上下文保持** | Thought signatures | [官方网页](https://aistudio.google.com/docs/thought-signatures) | [`aistudio-thought-signatures.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-thought-signatures.md) |
| 4 | **百万级长上下文提示词排布与优化** | Long context | [官方网页](https://aistudio.google.com/docs/long-context) | [`aistudio-long-context.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-long-context.md) |
| 5 | **Gemini 4 超长输出解码指南 (Long decode)** | Long decode | [官方网页](https://aistudio.google.com/docs/long-decode) | [`aistudio-long-decode.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-long-decode.md) |
| 6 | **结构化 JSON 输出控制** | Structured outputs | [官方网页](https://aistudio.google.com/docs/structured-output) | [`aistudio-structured-output.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-structured-output.md) |
| 7 | **函数调用提示词与工具声明最佳实践** | Function calling best practices | [官方网页](https://aistudio.google.com/docs/function-calling#best-practices) | [`aistudio-function-calling.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-function-calling.md) |
| 8 | **API 推理成本与延迟优化总览** | Optimization overview | [官方网页](https://aistudio.google.com/docs/optimization) | [`aistudio-optimization.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-optimization.md) |
| 9 | **上下文缓存优化 (Context caching)** | Context caching | [官方网页](https://aistudio.google.com/docs/caching) | [`aistudio-caching.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-caching.md) |
| 10 | **多模态媒体文件提示词技巧** | Prompting with media files | [官方网页](https://aistudio.google.com/docs/files#prompt-guide) | [`aistudio-files-prompt-guide.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-files-prompt-guide.md) |
| 11 | **Nano Banana 图像生成提示词指南** | Image generation prompt guide | [官方网页](https://aistudio.google.com/docs/image-generation#prompt-guide) | [`aistudio-image-generation.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-image-generation.md) |
| 12 | **Gemini Omni Flash 对话式视频编辑提示词指南** | Gemini Omni Flash prompt guide | [官方网页](https://aistudio.google.com/docs/omni#prompt-guide) | [`aistudio-omni-flash.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-omni-flash.md) |
| 13 | **Genie 4 交互世界提示词与控制指南** | Genie 4 prompt and controls guide | [官方网页](https://aistudio.google.com/docs/genie-prompting) | [`aistudio-genie-prompting.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-genie-prompting.md) |
| 14 | **Lyria 3.5 音乐生成提示词指南** | Lyria prompt guide | [官方网页](https://aistudio.google.com/docs/lyria-prompt-guide) | [`aistudio-lyria-prompt-guide.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-lyria-prompt-guide.md) |
| 15 | **TTS 自然语言音色设计提示词指南** | Text-to-speech Voice design | [官方网页](https://aistudio.google.com/docs/voice-design) | [`aistudio-voice-design.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-voice-design.md) |
| 16 | **TTS 自然语言音色混音指令指南** | Text-to-speech Voice remixing | [官方网页](https://aistudio.google.com/docs/voice-remixing) | [`aistudio-voice-remixing.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-voice-remixing.md) |
| 17 | **Gemini Live API 实时交互最佳实践** | Live API best practices | [官方网页](https://aistudio.google.com/docs/live-api/best-practices) | [`aistudio-live-best-practices.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-live-best-practices.md) |
| 18 | **缓解安全与幻觉风险的提示词调整指南** | Safety and factuality guidance | [官方网页](https://aistudio.google.com/docs/safety-guidance) | [`aistudio-safety-guidance.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-safety-guidance.md) |
| 19 | **为编程 Agent 配置官方 Gemini 上下文与 Skills** | Coding agent setup | [官方网页](https://aistudio.google.com/docs/coding-agents) | [`aistudio-coding-agents.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-coding-agents.md) |
| 20 | **Gemini 4 Carbon 新特性与思考层级指南** | Gemini 4 Carbon - what's new | [官方网页](https://aistudio.google.com/docs/whats-new-gemini-4-carbon) | [`aistudio-whats-new-gemini-4-carbon.md`](./mirrors/04-aistudio-gemini-api-docs/aistudio-whats-new-gemini-4-carbon.md) |
| 21 | **AI Studio 官方机器可读文档总索引 (llms.txt)** | AI Studio llms.txt index | [官方网页](https://aistudio.google.com/llms.txt) | [`aistudio-llms-index.txt`](./mirrors/04-aistudio-gemini-api-docs/aistudio-llms-index.txt) |
| 22 | **Google AI Studio 官方提示词示例画廊 (交互式 Web 应用)** | Google AI Studio Prompt Gallery | [官方入口](https://aistudio.google.com/gallery) | *(在线交互入口/超大语料)* |
| 23 | **AI Studio 全站文档单文件完整语料库 (llms-full.txt, 供大模型上下文缓存使用)** | Full documentation corpus (llms-full.txt) | [官方入口](https://aistudio.google.com/llms-full.txt) | *(在线交互入口/超大语料)* |

### 五、开发者工具链：Antigravity、Gemini CLI、Code Assist、Playbooks 与云数据库 SQL

涵盖 Google Antigravity 全套 CLI/Rules/Skills/Personas 规范、Gemini CLI 底层系统提示覆写（`GEMINI_SYSTEM_MD`）与引导、Code Assist、Dialogflow Playbook 指令及 BigQuery/AlloyDB SQL 提示词。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Google Antigravity 官方提示词与指令编写规范** | Prompting and instructions - Google Antigravity | [官方网页](https://antigravity.google/docs/learn/prompting/) | [`antigravity-prompting.md`](./mirrors/05-devtools-code-assist-cli-antigravity/antigravity-prompting.md) |
| 2 | **为 Gemini in Google Cloud 编写更优质的提示词** | Write better prompts for Gemini in Google Cloud | [官方网页](https://docs.cloud.google.com/gemini/docs/discover/write-prompts) | [`gcloud-write-prompts.md`](./mirrors/05-devtools-code-assist-cli-antigravity/gcloud-write-prompts.md) |
| 3 | **面向 Agentic AI 的系统指令与提示词工程** | System instructions and prompt engineering for agentic AI | [官方网页](https://docs.cloud.google.com/gemini/docs/discover/engineer-agentic-prompts) | [`gcloud-engineer-agentic-prompts.md`](./mirrors/05-devtools-code-assist-cli-antigravity/gcloud-engineer-agentic-prompts.md) |
| 4 | **BigQuery 中使用 Gemini 辅助编写 SQL 提示词指南** | Write queries with Gemini assistance in BigQuery | [官方网页](https://docs.cloud.google.com/bigquery/docs/write-sql-gemini) | [`gcloud-bigquery-sql-gemini.md`](./mirrors/05-devtools-code-assist-cli-antigravity/gcloud-bigquery-sql-gemini.md) |
| 5 | **Gemini Code Assist Agent 模式结对编程提示指南** | Use the Gemini Code Assist agent mode | [官方网页](https://docs.cloud.google.com/gemini/docs/codeassist/use-agentic-chat-pair-programmer) | [`codeassist-agent-mode.md`](./mirrors/05-devtools-code-assist-cli-antigravity/codeassist-agent-mode.md) |
| 6 | **使用 Gemini Code Assist 编写代码提示词技巧** | Code with Gemini Code Assist | [官方网页](https://docs.cloud.google.com/gemini/docs/codeassist/write-code-gemini) | [`codeassist-write-code.md`](./mirrors/05-devtools-code-assist-cli-antigravity/codeassist-write-code.md) |
| 7 | **自定义代码审查提示规则 (styleguide.md)** | Code review style guide | [官方网页](https://docs.cloud.google.com/gemini/docs/code-review/style-guide) | [`codeassist-review-style-guide.md`](./mirrors/05-devtools-code-assist-cli-antigravity/codeassist-review-style-guide.md) |
| 8 | **Gemini CLI 使用 GEMINI.md 提供持久化上下文与指令** | Provide context with GEMINI.md files | [官方网页](https://geminicli.com/docs/cli/gemini-md/) | [`gemini-cli-gemini-md.md`](./mirrors/05-devtools-code-assist-cli-antigravity/gemini-cli-gemini-md.md) |
| 9 | **Dialogflow CX Playbooks 自然语言指令设计** | Dialogflow CX Playbooks | [官方网页](https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook) | [`dialogflow-cx-playbooks.md`](./mirrors/05-devtools-code-assist-cli-antigravity/dialogflow-cx-playbooks.md) |
| 10 | **Android Studio 使用提示词库保存与管理提示词** | Save and manage prompts with the Prompt Library | [官方网页](https://developer.android.com/studio/gemini/prompt-library) | [`android-studio-prompt-library.md`](./mirrors/05-devtools-code-assist-cli-antigravity/android-studio-prompt-library.md) |
| 11 | **Antigravity CLI 终端提示词与交互指南** | Prompting and interaction - Antigravity CLI | [官方网页](https://antigravity.google/docs/cli/prompting/) | [`antigravity-cli-prompting.md`](./mirrors/05-devtools-code-assist-cli-antigravity/antigravity-cli-prompting.md) |
| 12 | **Antigravity CLI 提示与工作流最佳实践** | CLI best practices - Antigravity CLI | [官方网页](https://antigravity.google/docs/cli/best-practices/) | [`antigravity-cli-best-practices.md`](./mirrors/05-devtools-code-assist-cli-antigravity/antigravity-cli-best-practices.md) |
| 13 | **Antigravity 上下文窗口与 Token 优化指南** | Context windows and tokens - Google Antigravity | [官方网页](https://antigravity.google/docs/learn/context-and-tokens/) | [`antigravity-context-and-tokens.md`](./mirrors/05-devtools-code-assist-cli-antigravity/antigravity-context-and-tokens.md) |
| 14 | **Antigravity 验证闭环与提示护栏指南** | Verification and guardrails - Google Antigravity | [官方网页](https://antigravity.google/docs/learn/verification-and-guardrails/) | [`antigravity-verification-guardrails.md`](./mirrors/05-devtools-code-assist-cli-antigravity/antigravity-verification-guardrails.md) |
| 15 | **Antigravity Rules 持久化规则指令配置** | Rules - Google Antigravity | [官方网页](https://antigravity.google/docs/rules/) | [`antigravity-rules.md`](./mirrors/05-devtools-code-assist-cli-antigravity/antigravity-rules.md) |
| 16 | **Antigravity Agent Skills 模块化指令封装规范** | Agent skills - Google Antigravity | [官方网页](https://antigravity.google/docs/skills/) | [`antigravity-skills.md`](./mirrors/05-devtools-code-assist-cli-antigravity/antigravity-skills.md) |
| 17 | **Antigravity SDK Personas 角色系统提示词设计** | Personas - Antigravity SDK | [官方网页](https://antigravity.google/docs/sdk/personas/) | [`antigravity-sdk-personas.md`](./mirrors/05-devtools-code-assist-cli-antigravity/antigravity-sdk-personas.md) |
| 18 | **Gemini CLI 底层系统提示词覆写指南 (GEMINI_SYSTEM_MD)** | System Prompt Override (GEMINI_SYSTEM_MD) | [官方网页](https://geminicli.com/docs/cli/system-prompt/) | [`gemini-cli-system-prompt-override.md`](./mirrors/05-devtools-code-assist-cli-antigravity/gemini-cli-system-prompt-override.md) |
| 19 | **Gemini CLI 模型行为引导指南 (Model Steering)** | Model steering - Gemini CLI | [官方网页](https://geminicli.com/docs/cli/model-steering/) | [`gemini-cli-model-steering.md`](./mirrors/05-devtools-code-assist-cli-antigravity/gemini-cli-model-steering.md) |
| 20 | **Gemini CLI 高级模型采样与思考参数配置** | Advanced Model Configuration - Gemini CLI | [官方网页](https://geminicli.com/docs/cli/generation-settings/) | [`gemini-cli-generation-settings.md`](./mirrors/05-devtools-code-assist-cli-antigravity/gemini-cli-generation-settings.md) |
| 21 | **Gemini CLI 自定义复用提示词命令 (.toml)** | Custom commands - Gemini CLI | [官方网页](https://geminicli.com/docs/cli/custom-commands/) | [`gemini-cli-custom-commands.md`](./mirrors/05-devtools-code-assist-cli-antigravity/gemini-cli-custom-commands.md) |
| 22 | **Gemini CLI 编写高质量 Agent Skill 指令最佳实践** | Agent Skill best practices - Gemini CLI | [官方网页](https://geminicli.com/docs/cli/skills-best-practices/) | [`gemini-cli-skills-best-practices.md`](./mirrors/05-devtools-code-assist-cli-antigravity/gemini-cli-skills-best-practices.md) |
| 23 | **Dialogflow CX Playbook 步骤化提示指令规范** | Playbook instructions - Dialogflow CX | [官方网页](https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook/instruction) | [`dialogflow-playbook-instructions.md`](./mirrors/05-devtools-code-assist-cli-antigravity/dialogflow-playbook-instructions.md) |
| 24 | **Dialogflow CX Playbook 少样本对话轨迹示例设计** | Playbook examples - Dialogflow CX | [官方网页](https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook/example) | [`dialogflow-playbook-examples.md`](./mirrors/05-devtools-code-assist-cli-antigravity/dialogflow-playbook-examples.md) |
| 25 | **Dialogflow CX Playbook 高层目标提示定义** | Playbook goals - Dialogflow CX | [官方网页](https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook/goal) | [`dialogflow-playbook-goals.md`](./mirrors/05-devtools-code-assist-cli-antigravity/dialogflow-playbook-goals.md) |
| 26 | **AlloyDB 使用 Gemini 自然语言提示词编写与优化 SQL** | Write SQL with Gemini assistance in AlloyDB | [官方网页](https://docs.cloud.google.com/alloydb/docs/write-sql-gemini) | [`alloydb-write-sql-gemini.md`](./mirrors/05-devtools-code-assist-cli-antigravity/alloydb-write-sql-gemini.md) |
| 27 | **Apigee AI 网关提示词 Token 限流保护策略** | Apigee PromptTokenLimit policy | [官方网页](https://docs.cloud.google.com/apigee/docs/api-platform/reference/policies/prompt-token-limit-policy) | [`apigee-prompt-token-limit-policy.md`](./mirrors/05-devtools-code-assist-cli-antigravity/apigee-prompt-token-limit-policy.md) |

### 六、移动端 / Web 全栈（Firebase & Genkit）与端侧小模型（Gemini Nano / Gemma）

涵盖 Firebase 服务端提示词安全托管模板全集与 Remote Config 灰度调优、Genkit `Dotprompt`（提示词即代码）、Chrome 内置 AI Prompt API、ML Kit Gemini Nano 端侧提示词及 Gemma 控制标记规范。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Firebase AI Logic 理解提示词设计** | Understand prompt design - Firebase AI Logic | [官方网页](https://firebase.google.com/docs/ai-logic/prompt-design) | [`firebase-prompt-design.md`](./mirrors/06-firebase-genkit-and-on-device-nano/firebase-prompt-design.md) |
| 2 | **Firebase AI Logic 使用系统指令引导模型** | Use system instructions - Firebase AI Logic | [官方网页](https://firebase.google.com/docs/ai-logic/system-instructions) | [`firebase-system-instructions.md`](./mirrors/06-firebase-genkit-and-on-device-nano/firebase-system-instructions.md) |
| 3 | **Firebase 服务端提示词模板快速入门** | Get started with server prompt templates | [官方网页](https://firebase.google.com/docs/ai-logic/server-prompt-templates/get-started) | [`firebase-server-templates-start.md`](./mirrors/06-firebase-genkit-and-on-device-nano/firebase-server-templates-start.md) |
| 4 | **Firebase 服务端提示词模板最佳实践** | Best practices for server prompt templates | [官方网页](https://firebase.google.com/docs/ai-logic/server-prompt-templates/best-practices-and-considerations) | [`firebase-server-templates-best-practices.md`](./mirrors/06-firebase-genkit-and-on-device-nano/firebase-server-templates-best-practices.md) |
| 5 | **Firebase 服务端提示词模板语法与示例** | Server prompt templates syntax and examples | [官方网页](https://firebase.google.com/docs/ai-logic/server-prompt-templates/syntax-and-examples) | [`firebase-server-templates-syntax.md`](./mirrors/06-firebase-genkit-and-on-device-nano/firebase-server-templates-syntax.md) |
| 6 | **结合 Remote Config 进行提示词版本控制与实验** | Prompt versioning with Remote Config | [官方网页](https://firebase.google.com/docs/ai-logic/server-prompt-templates/versioning-with-remote-config) | [`firebase-server-templates-versioning.md`](./mirrors/06-firebase-genkit-and-on-device-nano/firebase-server-templates-versioning.md) |
| 7 | **Genkit Dotprompt 提示词即代码管理指南** | Managing prompts with Dotprompt - Genkit | [官方网页](https://genkit.dev/docs/js/dotprompt/) | [`genkit-dotprompt.md`](./mirrors/06-firebase-genkit-and-on-device-nano/genkit-dotprompt.md) |
| 8 | **Chrome 内置 AI (Gemini Nano) Prompt API 指南** | Chrome Built-in AI - The Prompt API | [官方网页](https://developer.chrome.com/docs/ai/prompt-api) | [`chrome-prompt-api.md`](./mirrors/06-firebase-genkit-and-on-device-nano/chrome-prompt-api.md) |
| 9 | **Chrome 端侧 AI 提示词与调用准则 (Do's and don'ts)** | Built-in AI APIs: Do's and don'ts | [官方网页](https://developer.chrome.com/docs/ai/built-in-ai-dos-donts) | [`chrome-built-in-ai-dos-donts.md`](./mirrors/06-firebase-genkit-and-on-device-nano/chrome-built-in-ai-dos-donts.md) |
| 10 | **Chrome Prompt API JSON Schema 结构化输出支持** | Structured output support for the Prompt API | [官方网页](https://developer.chrome.com/docs/ai/structured-output-for-prompt-api) | [`chrome-prompt-api-structured-output.md`](./mirrors/06-firebase-genkit-and-on-device-nano/chrome-prompt-api-structured-output.md) |
| 11 | **ML Kit Android 端侧 Gemini Nano 自定义提示词指南** | ML Kit GenAI Prompt API (Gemini Nano) | [官方网页](https://developers.google.com/ml-kit/genai/prompt/android) | [`mlkit-gemini-nano-prompt.md`](./mirrors/06-firebase-genkit-and-on-device-nano/mlkit-gemini-nano-prompt.md) |
| 12 | **Gemma 控制标记与提示词底层结构指南** | Gemma prompt formatting and system instructions | [官方网页](https://gemma.ai/get-started/prompt-formatting/) | [`gemma-prompt-formatting.md`](./mirrors/06-firebase-genkit-and-on-device-nano/gemma-prompt-formatting.md) |
| 13 | **Firebase 服务端提示词模板多轮对话集成** | Multi-turn interactions with server prompt templates | [官方网页](https://firebase.google.com/docs/ai-logic/server-prompt-templates/multi-turn-interactions) | [`firebase-server-templates-multiturn.md`](./mirrors/06-firebase-genkit-and-on-device-nano/firebase-server-templates-multiturn.md) |
| 14 | **Firebase 服务端提示词模板高阶工作流** | Advanced workflows for server prompt templates | [官方网页](https://firebase.google.com/docs/ai-logic/server-prompt-templates/advanced-workflows) | [`firebase-server-templates-advanced.md`](./mirrors/06-firebase-genkit-and-on-device-nano/firebase-server-templates-advanced.md) |

### 七、日常办公（Google Workspace）、消费级 Gems 指令重写、实训课与白皮书

涵盖著名的 P.T.C.F.（角色/任务/上下文/格式）法则、Gemini App 内置 Gems 指令重写器说明、Google Skills 官方实验课及 Google × Kaggle 68 页《Prompt Engineering》技术白皮书。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Gemini for Workspace 高效商业提示词指南 (P.T.C.F. 法则)** | Writing effective AI prompts - Gemini for Workspace | [官方网页](https://workspace.google.com/resources/ai/writing-effective-prompts/) | [`workspace-writing-effective-prompts.md`](./mirrors/07-workspace-consumer-and-guides/workspace-writing-effective-prompts.md) |
| 2 | **Gemini App 自定义 Gems 与内置指令重写工具帮助** | Use Gems in Gemini Apps (Instruction Rewrite) | [官方网页](https://support.google.com/gemini/answer/15146780?hl=en) | [`gemini-app-gems-rewrite.md`](./mirrors/07-workspace-consumer-and-guides/gemini-app-gems-rewrite.md) |
| 3 | **Gemini App 生成与编辑图像提示词帮助** | Generate & edit images with Gemini Apps | [官方网页](https://support.google.com/gemini/answer/14286560?hl=en) | [`gemini-app-image-prompts.md`](./mirrors/07-workspace-consumer-and-guides/gemini-app-image-prompts.md) |
| 4 | **Google Cloud 什么是提示词工程科普指南** | Prompt Engineering for AI Guide | [官方网页](https://cloud.google.com/discover/what-is-prompt-engineering) | [`cloud-discover-prompt-engineering.md`](./mirrors/07-workspace-consumer-and-guides/cloud-discover-prompt-engineering.md) |
| 5 | **Google Skills 官方实验课：Prompt Design in Agent Platform** | Prompt Design in Agent Platform (Course 976) | [官方网页](https://www.skills.google/course_templates/976) | [`google-skills-course-976.md`](./mirrors/07-workspace-consumer-and-guides/google-skills-course-976.md) |
| 6 | **Google × Kaggle 官方《Prompt Engineering》68页深度技术白皮书** | Google Prompt Engineering Whitepaper (Kaggle) | [官方入口](https://www.kaggle.com/whitepaper-prompt-engineering) | *(在线交互入口/超大语料)* |

### 八、官方实战 Jupyter Notebooks（A）：Vertex AI Prompt Optimizer 与安全防护代码集

包含基础调优、自定义评估指标、超长提示词优化、多模态提示词优化、Function Calling 工具调用提示词优化、可视化 UI 面板及提示词注入防御实战 `.ipynb` 原件。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Vertex AI Prompt Optimizer 快速入门 Notebook** | Get Started with Vertex AI Prompt Optimizer | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer.ipynb) | [`nb-optimizer-getting-started.ipynb`](./mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer-getting-started.ipynb) |
| 2 | **Vertex AI Prompt Optimizer 自定义评估指标优化 Notebook** | Vertex AI Prompt Optimizer - Custom Metric | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_custom_metric.ipynb) | [`nb-optimizer-custom-metric.ipynb`](./mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer-custom-metric.ipynb) |
| 3 | **Vertex AI Prompt Optimizer 长提示词自动优化 Notebook** | Vertex AI Prompt Optimizer - Long Prompt | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_long_prompt.ipynb) | [`nb-optimizer-long-prompt.ipynb`](./mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer-long-prompt.ipynb) |
| 4 | **Vertex AI Prompt Optimizer 多模态提示词自动优化 Notebook** | Vertex AI Prompt Optimizer - Multimodality | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_multimodality.ipynb) | [`nb-optimizer-multimodality.ipynb`](./mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer-multimodality.ipynb) |
| 5 | **Vertex AI Prompt Optimizer 工具调用提示词自动优化 Notebook** | Vertex AI Prompt Optimizer - Tool Usage | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_tool_usage.ipynb) | [`nb-optimizer-tool-usage.ipynb`](./mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer-tool-usage.ipynb) |
| 6 | **Vertex AI Prompt Optimizer 可视化 UI 调优面板 Notebook** | Vertex AI Prompt Optimizer UI | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/vertex_ai_prompt_optimizer_ui.ipynb) | [`nb-optimizer-ui.ipynb`](./mirrors/08-notebooks/vertex-prompt-optimizer/nb-optimizer-ui.ipynb) |
| 7 | **Google Cloud Gemini 提示词设计导论实战 Notebook** | Intro to Prompt Design (GCP) | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/intro_prompt_design.ipynb) | [`nb-gcp-intro-prompt-design.ipynb`](./mirrors/08-notebooks/vertex-prompt-optimizer/nb-gcp-intro-prompt-design.ipynb) |
| 8 | **Gemini 提示词攻击与注入防御实战 Notebook** | Gemini Prompt Attacks Mitigation Examples | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/responsible-ai/gemini_prompt_attacks_mitigation_examples.ipynb) | [`nb-prompt-attacks-mitigation.ipynb`](./mirrors/08-notebooks/vertex-prompt-optimizer/nb-prompt-attacks-mitigation.ipynb) |

### 九、官方实战 Jupyter Notebooks（B）：Gemini API Cookbook 提示词技法全集

包含 CoT 思维链、Self-Ask 自我追问、前缀引导、防幻觉边界基准、角色扮演、Few-Shot / Zero-Shot 及分类/抽取/推理/代码生成/代码审查完整 `.ipynb` 原件。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Gemini Cookbook 提示词快速入门** | Prompting Quickstart | [官方网页](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Prompting.ipynb) | [`nb-cookbook-quickstart-prompting.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-quickstart-prompting.ipynb) |
| 2 | **思维链提示词 (Chain-of-thought prompting)** | Chain-of-thought prompting | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Chain_of_thought_prompting.ipynb) | [`nb-cookbook-cot.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-cot.ipynb) |
| 3 | **自我追问拆解提示词 (Self-ask prompting)** | Self-ask prompting | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Self_ask_prompting.ipynb) | [`nb-cookbook-self-ask.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-self-ask.ipynb) |
| 4 | **输出前缀引导技巧 (Add prefixes)** | Add prefixes | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Add_prefixes.ipynb) | [`nb-cookbook-add-prefixes.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-add-prefixes.ipynb) |
| 5 | **提供基准边界条件防幻觉 (Providing base cases)** | Providing base cases | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Providing_base_cases.ipynb) | [`nb-cookbook-base-cases.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-base-cases.ipynb) |
| 6 | **角色扮演提示词 (Role prompting)** | Role prompting | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Role_prompting.ipynb) | [`nb-cookbook-role-prompting.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-role-prompting.ipynb) |
| 7 | **少样本提示词 (Few-shot prompting)** | Few-shot prompting | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Few_shot_prompting.ipynb) | [`nb-cookbook-few-shot.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-few-shot.ipynb) |
| 8 | **零样本提示词 (Zero-shot prompting)** | Zero-shot prompting | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Zero_shot_prompting.ipynb) | [`nb-cookbook-zero-shot.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-zero-shot.ipynb) |
| 9 | **添加背景上下文信息 (Adding context information)** | Adding context information | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Adding_context_information.ipynb) | [`nb-cookbook-adding-context.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-adding-context.ipynb) |
| 10 | **基础模型输出评估 (Basic Evaluation)** | Basic Evaluation | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Evaluation.ipynb) | [`nb-cookbook-basic-eval.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-basic-eval.ipynb) |
| 11 | **分类任务提示词模板 (Basic Classification)** | Basic Classification | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Classification.ipynb) | [`nb-cookbook-basic-classification.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-basic-classification.ipynb) |
| 12 | **信息抽取提示词模板 (Basic Information Extraction)** | Basic Information Extraction | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Information_Extraction.ipynb) | [`nb-cookbook-basic-extraction.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-basic-extraction.ipynb) |
| 13 | **逻辑推理提示词模板 (Basic Reasoning)** | Basic Reasoning | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Reasoning.ipynb) | [`nb-cookbook-basic-reasoning.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-basic-reasoning.ipynb) |
| 14 | **代码生成提示词模板 (Basic Code Generation)** | Basic Code Generation | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Code_Generation.ipynb) | [`nb-cookbook-basic-codegen.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-basic-codegen.ipynb) |
| 15 | **代码审查提示词模板 (Basic Code Review)** | Basic Code Review | [官方网页](https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Code_Review.ipynb) | [`nb-cookbook-basic-codereview.ipynb`](./mirrors/08-notebooks/gemini-cookbook-prompting/nb-cookbook-basic-codereview.ipynb) |

### 十、定时爬虫自动发现的最新官方提示词文档（Auto-Discovered）

由每日凌晨 04:00（北京时间）运行的自动巡检爬虫从 Google 各大官方文档站索引、导航树与 GitHub 官方仓库中新捕获并自动归档的网页与 Notebook（已退役模型自动拦截净除）。

| # | 中文名称 | 英文标题 | 官方网页链接 | 本地离线镜像 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **[自动发现] Agent Threat Rules (ATR) guardrail plugin for ADK** | Agent Threat Rules (ATR) guardrail plugin for ADK | [官方网页](https://adk.dev/integrations/atr-guardrail/) | [`auto-adk-atr-guardrail.md`](./mirrors/09-auto-discovered/auto-adk-atr-guardrail.md) |
| 2 | **[自动发现] Guardrails for live agents** | Guardrails for live agents | [官方网页](https://adk.dev/live/guardrails/) | [`auto-adk-guardrails.md`](./mirrors/09-auto-discovered/auto-adk-guardrails.md) |
| 3 | **[自动发现] Thinking** | Thinking | [官方网页](https://aistudio.google.com/docs/live-api/thinking) | [`auto-aistudio-thinking.md`](./mirrors/09-auto-discovered/auto-aistudio-thinking.md) |
| 4 | **[自动发现] Gemini 3.8 Live Extended Thinking** | Gemini 3.8 Live Extended Thinking | [官方网页](https://aistudio.google.com/docs/models/gemini-3.8-live-extended-thinking) | [`auto-aistudio-gemini-3-8-live-extended-thinking.md`](./mirrors/09-auto-discovered/auto-aistudio-gemini-3-8-live-extended-thinking.md) |
| 5 | **[自动发现] Latest Gemini models — Gemini 4 Hydrogen - what's new** | Latest Gemini models — Gemini 4 Hydrogen - what's new | [官方网页](https://aistudio.google.com/docs/whats-new-gemini-4-hydrogen) | [`auto-aistudio-whats-new-gemini-4-hydrogen.md`](./mirrors/09-auto-discovered/auto-aistudio-whats-new-gemini-4-hydrogen.md) |
| 6 | **[自动发现] Latest Gemini models — Gemini 4 Neon - what's new** | Latest Gemini models — Gemini 4 Neon - what's new | [官方网页](https://aistudio.google.com/docs/whats-new-gemini-4-neon) | [`auto-aistudio-whats-new-gemini-4-neon.md`](./mirrors/09-auto-discovered/auto-aistudio-whats-new-gemini-4-neon.md) |
| 7 | **[自动发现] Outputs, inputs, and streaming** | Outputs, inputs, and streaming | [官方网页](https://antigravity.google/docs/sdk/structured-output/) | [`auto-antigravity-structured-output.md`](./mirrors/09-auto-discovered/auto-antigravity-structured-output.md) |
| 8 | **[自动发现] Thinking** | Thinking | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking) | [`auto-cloud-thinking.md`](./mirrors/09-auto-discovered/auto-cloud-thinking.md) |
| 9 | **[自动发现] Thought signatures** | Thought signatures | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking/thought-signatures) | [`auto-cloud-thought-signatures.md`](./mirrors/09-auto-discovered/auto-cloud-thought-signatures.md) |
| 10 | **[自动发现] Context caching in Firebase AI Logic** | Context caching in Firebase AI Logic | [官方网页](https://firebase.google.com/docs/ai-logic/context-caching) | [`auto-firebase-context-caching.md`](./mirrors/09-auto-discovered/auto-firebase-context-caching.md) |
| 11 | **[自动发现] Generate structured output (like JSON and enums) using the Gemini API** | Generate structured output (like JSON and enums) using the Gemini API | [官方网页](https://firebase.google.com/docs/ai-logic/generate-structured-output) | [`auto-firebase-generate-structured-output.md`](./mirrors/09-auto-discovered/auto-firebase-generate-structured-output.md) |
| 12 | **[自动发现] Generate structured output for hybrid experiences in Android apps** | Generate structured output for hybrid experiences in Android apps | [官方网页](https://firebase.google.com/docs/ai-logic/hybrid/android/generate-structured-output) | [`auto-firebase-generate-structured-output-b4af1e63.md`](./mirrors/09-auto-discovered/auto-firebase-generate-structured-output-b4af1e63.md) |
| 13 | **[自动发现] Generate structured output for hybrid experiences in Web apps** | Generate structured output for hybrid experiences in Web apps | [官方网页](https://firebase.google.com/docs/ai-logic/hybrid/web/generate-structured-output) | [`auto-firebase-generate-structured-output-1d9853f0.md`](./mirrors/09-auto-discovered/auto-firebase-generate-structured-output-1d9853f0.md) |
| 14 | **[自动发现] Manage templates** | Manage templates | [官方网页](https://firebase.google.com/docs/ai-logic/server-prompt-templates/manage-templates) | [`auto-firebase-manage-templates.md`](./mirrors/09-auto-discovered/auto-firebase-manage-templates.md) |
| 15 | **[自动发现] Enforce template-only mode** | Enforce template-only mode | [官方网页](https://firebase.google.com/docs/ai-logic/server-prompt-templates/template-only-mode) | [`auto-firebase-template-only-mode.md`](./mirrors/09-auto-discovered/auto-firebase-template-only-mode.md) |
| 16 | **[自动发现] Thinking** | Thinking | [官方网页](https://firebase.google.com/docs/ai-logic/thinking) | [`auto-firebase-thinking.md`](./mirrors/09-auto-discovered/auto-firebase-thinking.md) |
| 17 | **[自动发现] guardrail-classifier** | guardrail-classifier | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/agents/genai-experience-concierge/agent-design-patterns/guardrail-classifier.ipynb) | [`auto-nb-gcp-guardrail-classifier.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-guardrail-classifier.ipynb) |
| 18 | **[自动发现] gemini 4 per model prompt caching** | gemini 4 per model prompt caching | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/context-caching/gemini_4_per_model_prompt_caching.ipynb) | [`auto-nb-gcp-gemini-4-per-model-prompt-caching.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-gemini-4-per-model-prompt-caching.ipynb) |
| 19 | **[自动发现] intro context caching** | intro context caching | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/context-caching/intro_context_caching.ipynb) | [`auto-nb-gcp-intro-context-caching.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-intro-context-caching.ipynb) |
| 20 | **[自动发现] prompt engineering gen ai evaluation service sdk** | prompt engineering gen ai evaluation service sdk | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/prompt_engineering_gen_ai_evaluation_service_sdk.ipynb) | [`auto-nb-gcp-prompt-engineering-gen-ai-evaluation-service-s.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-prompt-engineering-gen-ai-evaluation-service-s.ipynb) |
| 21 | **[自动发现] evaluate gemini structured output** | evaluate gemini structured output | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaluate_gemini_structured_output.ipynb) | [`auto-nb-gcp-evaluate-gemini-structured-output.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-evaluate-gemini-structured-output.ipynb) |
| 22 | **[自动发现] intro long context** | intro long context | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/long-context/intro_long_context.ipynb) | [`auto-nb-gcp-intro-long-context.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-intro-long-context.ipynb) |
| 23 | **[自动发现] chain of thought react** | chain of thought react | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/examples/chain_of_thought_react.ipynb) | [`auto-nb-gcp-chain-of-thought-react.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-chain-of-thought-react.ipynb) |
| 24 | **[自动发现] question answering** | question answering | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/examples/question_answering.ipynb) | [`auto-nb-gcp-question-answering.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-question-answering.ipynb) |
| 25 | **[自动发现] text classification** | text classification | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/examples/text_classification.ipynb) | [`auto-nb-gcp-text-classification.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-text-classification.ipynb) |
| 26 | **[自动发现] text extraction** | text extraction | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/examples/text_extraction.ipynb) | [`auto-nb-gcp-text-extraction.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-text-extraction.ipynb) |
| 27 | **[自动发现] text summarization** | text summarization | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/examples/text_summarization.ipynb) | [`auto-nb-gcp-text-summarization.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-text-summarization.ipynb) |
| 28 | **[自动发现] intro thought signatures** | intro thought signatures | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/thinking/intro_thought_signatures.ipynb) | [`auto-nb-gcp-intro-thought-signatures.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-intro-thought-signatures.ipynb) |
| 29 | **[自动发现] intro thought signatures rest** | intro thought signatures rest | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/thinking/intro_thought_signatures_rest.ipynb) | [`auto-nb-gcp-intro-thought-signatures-rest.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-intro-thought-signatures-rest.ipynb) |
| 30 | **[自动发现] Latest Gemini models — Gemini 3.5 Flash - what's new** | Latest Gemini models — Gemini 3.5 Flash - what's new | [官方网页](https://aistudio.google.com/docs/whats-new-gemini-3.5) | [`auto-aistudio-whats-new-gemini-3-5.md`](./mirrors/09-auto-discovered/auto-aistudio-whats-new-gemini-3-5.md) |
| 31 | **[自动发现] Latest Gemini models — Gemini 3.6 & 3.5 Flash-Lite - what's new** | Latest Gemini models — Gemini 3.6 & 3.5 Flash-Lite - what's new | [官方网页](https://aistudio.google.com/docs/whats-new-gemini-3.6) | [`auto-aistudio-whats-new-gemini-3-6.md`](./mirrors/09-auto-discovered/auto-aistudio-whats-new-gemini-3-6.md) |
| 32 | **[自动发现] Latest Gemini models — Gemini 3.7 Flash - what's new** | Latest Gemini models — Gemini 3.7 Flash - what's new | [官方网页](https://aistudio.google.com/docs/whats-new-gemini-3.7) | [`auto-aistudio-whats-new-gemini-3-7.md`](./mirrors/09-auto-discovered/auto-aistudio-whats-new-gemini-3-7.md) |
| 33 | **[自动发现] Latest Gemini models — Gemini 3.8 Flash - what's new** | Latest Gemini models — Gemini 3.8 Flash - what's new | [官方网页](https://aistudio.google.com/docs/whats-new-gemini-3.8) | [`auto-aistudio-whats-new-gemini-3-8.md`](./mirrors/09-auto-discovered/auto-aistudio-whats-new-gemini-3-8.md) |
| 34 | **[自动发现] Developer's guide to Gemini 3.5 Flash** | Developer's guide to Gemini 3.5 Flash | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-5-flash) | [`auto-cloud-gemini-3-5-flash.md`](./mirrors/09-auto-discovered/auto-cloud-gemini-3-5-flash.md) |
| 35 | **[自动发现] Developer's guide to Gemini 3.7 Flash** | Developer's guide to Gemini 3.7 Flash | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-7-flash) | [`auto-cloud-gemini-3-7-flash.md`](./mirrors/09-auto-discovered/auto-cloud-gemini-3-7-flash.md) |
| 36 | **[自动发现] context compaction and caching** | context compaction and caching | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/context-caching/context_compaction_and_caching.ipynb) | [`auto-nb-gcp-context-compaction-and-caching.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-context-compaction-and-caching.ipynb) |
| 37 | **[自动发现] long decode** | long decode | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/long-context/long_decode.ipynb) | [`auto-nb-gcp-long-decode.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-long-decode.ipynb) |
| 38 | **[自动发现] thinking and orchestration** | thinking and orchestration | [官方网页](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/thinking/thinking_and_orchestration.ipynb) | [`auto-nb-gcp-thinking-and-orchestration.ipynb`](./mirrors/09-auto-discovered/auto-nb-gcp-thinking-and-orchestration.ipynb) |
| 39 | **[自动发现] Developer's guide to Gemini 3.6 Flash** | Developer's guide to Gemini 3.6 Flash | [官方网页](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-6-flash) | [`auto-cloud-gemini-3-6-flash.md`](./mirrors/09-auto-discovered/auto-cloud-gemini-3-6-flash.md) |
| 40 | **[自动发现] How to prompt Gemini 3.1's text to speech model** | How to prompt Gemini 3.1's text to speech model | [官方网页](https://aistudio.google.com/learn/gemini-tts-prompt-guide-with-tags) | [`auto-aistudio-gemini-tts-prompt-guide-with-tags.md`](./mirrors/09-auto-discovered/auto-aistudio-gemini-tts-prompt-guide-with-tags.md) |
| 41 | **[自动发现] Gemini Helium** | Gemini Helium | [官方网页](https://aistudio.google.com/docs/whats-new-gemini-helium) | [`auto-aistudio-whats-new-gemini-helium.md`](./mirrors/09-auto-discovered/auto-aistudio-whats-new-gemini-helium.md) |

---

## 🛠️ 仓库架构与自动化运维命令

```text
gemini-prompt-optimization-docs/
├── .github/workflows/
│   └── daily-sync.yml                          # GitHub Actions 每日 04:00 (UTC+8) 单测门禁 + 自动发现同步 + 退役清理
├── README.md                                   # 全景分类导航手册（由 render_readme.py 动态无硬编码确定性生成）
├── data/
│   ├── sources.json                            # 核心数据源配置（人工精选列表 + 自动发现列表）
│   ├── catalog.json                            # 201 项官方资源的完整结构化元数据与 SHA-256/ETag 缓存索引
│   └── catalog.csv                             # UTF-8-BOM 编码表格索引（可直接用 Excel 打开筛选）
├── mirrors/                                    # 198 份官方原版文档与实战 Notebook 离线镜像
│   ├── 01-cloud-prompt-optimizer/              # Cloud / Vertex AI 自动提示词优化器与 Python SDK 参考
│   ├── 02-agent-optimization-and-example-store/# ADK GEPA 指令优化、上下文压缩、CX Agent Studio 与 Example Store
│   ├── 03-cloud-prompt-design-strategies/      # Cloud 企业级提示词设计策略、Model Armor 防注入与 Gemini 4 / 3.8 规范
│   ├── 04-aistudio-gemini-api-docs/            # Google AI Studio / Gemini API 提示词与多模态指南
│   ├── 05-devtools-code-assist-cli-antigravity/# Antigravity 全套、Gemini CLI 系统提示覆写、Code Assist、Playbook 与 SQL
│   ├── 06-firebase-genkit-and-on-device-nano/  # Firebase 服务端模板全套、Genkit Dotprompt 与端侧 Gemini Nano
│   ├── 07-workspace-consumer-and-guides/       # Workspace P.T.C.F. 指南、Gems 重写器与 Google Skills 课程
│   ├── 08-notebooks/                           # 官方 Jupyter Notebook (.ipynb) 实战源码
│   └── 09-auto-discovered/                     # 定时爬虫新发现的在服官方提示词文档归档区
├── scripts/
│   ├── mirror_lib/                             # 核心库（Keep-Alive 连接池、模型生命周期引擎、DOM 解析器、防污染护栏、原子 I/O）
│   ├── sync_mirrors.py                         # 增量同步、自动发现与下线模型净除 CLI（支持 --discover / --prune-retired / --check）
│   ├── render_readme.py                        # 确定性 README/CSV 渲染器与 GitHub Step Summary 报表生成器
│   └── verify_links.py                         # 双通道（web_url + raw_url）并发存活、下线预警与 301/308 迁移巡检器
└── tests/                                      # 零网络依赖自动化单元测试套件（unittest）
```

### 本地运维与校验命令

```bash
# 1. 运行全量离线单元测试套件（零警告严格模式）
python -W error -m unittest discover -s tests -v

# 2. 自动扫描 15 个官方源发现新链接 + 增量更新镜像 + 自动清理已下线停服模型专属文档
python scripts/sync_mirrors.py --discover

# 3. 仅预览自动发现、拟清理下线模型与即将到期弃用预警（不修改任何本地文件）
python scripts/sync_mirrors.py --discover --dry-run

# 4. 独立执行下线模型清理检查（或使用 --no-prune-retired 临时跳过 / --force-prune 突破熔断阈值）
python scripts/sync_mirrors.py --prune-retired

# 5. 单点调试指定 ID/关键词或指定分类目录（自动无损合并回 catalog.json）
python scripts/sync_mirrors.py --only prompt-optimizer --force
python scripts/sync_mirrors.py --category 08-notebooks

# 6. 离线一致性自检（校验本地文件存在性、SHA-256/body_sha256、Schema 唯一性、README 同步与孤儿文件）
python scripts/sync_mirrors.py --check

# 7. 双通道（web_url + raw_url）并发巡检官方链接存活、退役状态与 301/308 永久重定向漂移
python scripts/verify_links.py
```

