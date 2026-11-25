import json
import os
import re
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROOT.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) GeminiPromptDocsArchiver/1.0"
}

class SimpleHTMLToText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_ignore = 0
        self.in_main = False
        self.has_main = False
        self.chunks = []
        self.current_tag = None

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        if tag in ("script", "style", "noscript", "svg", "nav", "header", "footer"):
            self.in_ignore += 1
            return
        if tag in ("main", "article") or attrs_dict.get("role") == "main" or "devsite-article-body" in attrs_dict.get("class", ""):
            self.in_main = True
            self.has_main = True
        if self.in_ignore > 0:
            return
        if tag in ("h1", "h2", "h3", "h4"):
            level = int(tag[1])
            self.chunks.append(f"\n\n{'#' * level} ")
        elif tag == "li":
            self.chunks.append("\n- ")
        elif tag in ("p", "div", "section", "tr", "br"):
            self.chunks.append("\n")
        elif tag == "pre":
            self.chunks.append("\n```\n")
        elif tag == "code":
            self.chunks.append("`")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg", "nav", "header", "footer"):
            if self.in_ignore > 0:
                self.in_ignore -= 1
            return
        if self.in_ignore > 0:
            return
        if tag == "pre":
            self.chunks.append("\n```\n")
        elif tag == "code":
            self.chunks.append("`")
        elif tag in ("main", "article"):
            self.in_main = False

    def handle_data(self, data):
        if self.in_ignore > 0:
            return
        self.chunks.append(data)

    def get_markdown(self):
        raw = "".join(self.chunks)
        raw = re.sub(r"`\s*```", "```", raw)
        raw = re.sub(r"```\s*`", "```", raw)
        raw = re.sub(r"[ \t]+\n", "\n", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()

def fetch_bytes(url, timeout=20):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(), resp.geturl(), resp.status, resp.headers.get("Content-Type", "")

RESOURCES = [
    # === 1. Google Cloud Prompt Optimizer & Prompt Design (/models/prompts/) ===
    {"id": "cloud-prompt-optimizer", "cat": "01-cloud-prompt-optimizer", "title_zh": "提示词优化器总览", "title_en": "Optimize prompts", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-optimizer", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-optimizer.md.txt", "ext": "md"},
    {"id": "cloud-zero-shot-optimizer", "cat": "01-cloud-prompt-optimizer", "title_zh": "零样本实时提示词优化器", "title_en": "Zero-shot optimizer", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/zero-shot-optimizer", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/zero-shot-optimizer.md.txt", "ext": "md"},
    {"id": "cloud-few-shot-optimizer", "cat": "01-cloud-prompt-optimizer", "title_zh": "少样本提示词优化器", "title_en": "Few-shot prompt optimizer", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/few-shot-optimizer", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/few-shot-optimizer.md.txt", "ext": "md"},
    {"id": "cloud-data-driven-optimizer", "cat": "01-cloud-prompt-optimizer", "title_zh": "数据驱动提示词优化器 (APO)", "title_en": "Data-driven prompt optimizer", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/data-driven-optimizer", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/data-driven-optimizer.md.txt", "ext": "md"},
    {"id": "cloud-ai-powered-prompt-writing", "cat": "01-cloud-prompt-optimizer", "title_zh": "使用 AI 辅助提示词编写工具", "title_en": "Use AI-powered prompt writing tools", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/ai-powered-prompt-writing", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/ai-powered-prompt-writing.md.txt", "ext": "md"},
    {"id": "cloud-prompt-iteration", "cat": "01-cloud-prompt-optimizer", "title_zh": "提示词迭代策略", "title_en": "Prompt iteration strategies", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-iteration", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-iteration.md.txt", "ext": "md"},
    {"id": "cloud-compare-prompts", "cat": "01-cloud-prompt-optimizer", "title_zh": "对比与评估不同提示词", "title_en": "Compare prompts", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/compare-prompts", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/compare-prompts.md.txt", "ext": "md"},
    {"id": "cloud-prompt-templates", "cat": "01-cloud-prompt-optimizer", "title_zh": "使用提示词模板", "title_en": "Use prompt templates", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-templates", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-templates.md.txt", "ext": "md"},
    {"id": "cloud-prompt-sharing", "cat": "01-cloud-prompt-optimizer", "title_zh": "提示词管理与共享", "title_en": "Prompt sharing", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompt-sharing", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompt-sharing.md.txt", "ext": "md"},
    {"id": "cloud-prompt-classes-ref", "cat": "01-cloud-prompt-optimizer", "title_zh": "Prompt Management 类参考总览", "title_en": "Prompt management classes reference", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/models/prompt-classes", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/models/prompt-classes.md.txt", "ext": "md"},
    {"id": "sdk-python-prompt-optimizer", "cat": "01-cloud-prompt-optimizer", "title_zh": "Python SDK prompt_optimizer 模块参考", "title_en": "Python SDK vertexai._genai.prompt_optimizer", "web_url": "https://docs.cloud.google.com/python/docs/reference/vertexai/latest/vertexai._genai.prompt_optimizer.html", "raw_url": None, "ext": "md"},
    {"id": "sdk-python-prompts", "cat": "01-cloud-prompt-optimizer", "title_zh": "Python SDK prompts 版本管理模块参考", "title_en": "Python SDK vertexai._genai.prompts", "web_url": "https://docs.cloud.google.com/python/docs/reference/vertexai/latest/vertexai._genai.prompts.html", "raw_url": None, "ext": "md"},
    {"id": "sdk-python-optimize-config", "cat": "01-cloud-prompt-optimizer", "title_zh": "Python SDK OptimizeConfig 配置类参考", "title_en": "Python SDK OptimizeConfig", "web_url": "https://docs.cloud.google.com/python/docs/reference/vertexai/latest/vertexai._genai.types.OptimizeConfig.html", "raw_url": None, "ext": "md"},
    {"id": "sdk-python-optimize-target", "cat": "01-cloud-prompt-optimizer", "title_zh": "Python SDK OptimizeTarget 目标类参考", "title_en": "Python SDK OptimizeTarget", "web_url": "https://docs.cloud.google.com/python/docs/reference/vertexai/latest/vertexai._genai.types.OptimizeTarget.html", "raw_url": None, "ext": "md"},

    # === 2. Agent Optimization, ADK GEPA & Example Store ===
    {"id": "cloud-optimize-agent", "cat": "02-agent-optimization-and-example-store", "title_zh": "智能体提示词自动优化", "title_en": "Optimize agent prompts", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/optimize-agent", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/optimize-agent.md.txt", "ext": "md"},
    {"id": "adk-optimize", "cat": "02-agent-optimization-and-example-store", "title_zh": "ADK 智能体提示词自动优化器 (SimplePromptOptimizer & GEPA)", "title_en": "ADK Optimization (adk optimize)", "web_url": "https://adk.dev/optimize/", "raw_url": "https://raw.githubusercontent.com/google/adk-docs/main/docs/optimize/index.md", "ext": "md"},
    {"id": "example-store-overview", "cat": "02-agent-optimization-and-example-store", "title_zh": "动态 Few-Shot 示例库总览", "title_en": "Example Store overview", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/overview", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/overview.md.txt", "ext": "md"},
    {"id": "example-store-quickstart", "cat": "02-agent-optimization-and-example-store", "title_zh": "Example Store 快速入门", "title_en": "Example Store quickstart", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/quickstart", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/quickstart.md.txt", "ext": "md"},
    {"id": "example-store-create", "cat": "02-agent-optimization-and-example-store", "title_zh": "创建 Example Store 实例", "title_en": "Create an Example Store", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/create-examplestore", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/create-examplestore.md.txt", "ext": "md"},
    {"id": "example-store-upload", "cat": "02-agent-optimization-and-example-store", "title_zh": "上传动态 Few-Shot 示例", "title_en": "Upload examples to Example Store", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/upload-examples", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/upload-examples.md.txt", "ext": "md"},
    {"id": "example-store-retrieve", "cat": "02-agent-optimization-and-example-store", "title_zh": "检索动态示例注入提示词", "title_en": "Retrieve examples from Example Store", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/retrieve-examples", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/retrieve-examples.md.txt", "ext": "md"},
    {"id": "agent-studio-design-agents", "cat": "02-agent-optimization-and-example-store", "title_zh": "在 Agent Studio 中设计智能体指令", "title_en": "Design agents in Agent Studio", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-studio/design-agents", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-studio/design-agents.md.txt", "ext": "md"},
    {"id": "agent-studio-deploy-prompt", "cat": "02-agent-optimization-and-example-store", "title_zh": "将 Agent Studio 提示词部署为应用", "title_en": "Deploy Agent Studio prompt as a web application", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-studio/deploy-vais-prompt", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-studio/deploy-vais-prompt.md.txt", "ext": "md"},
    {"id": "cloud-eval-overview", "cat": "02-agent-optimization-and-example-store", "title_zh": "Gen AI 评估服务总览 (提示词调优基准)", "title_en": "Gen AI evaluation service overview", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview.md.txt", "ext": "md"},
    {"id": "cloud-side-by-side-eval", "cat": "02-agent-optimization-and-example-store", "title_zh": "双盲并排对比评估 (Side-by-side eval)", "title_en": "Side-by-side evaluation", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval.md.txt", "ext": "md"},
    {"id": "cloud-rubric-metrics", "cat": "02-agent-optimization-and-example-store", "title_zh": "自适应评分量表指标详情 (Rubric metrics)", "title_en": "Rubric metric details", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt", "ext": "md"},

    # === 3. Cloud Enterprise Prompt Design Strategies ===
    {"id": "cloud-intro-prompt-design", "cat": "03-cloud-prompt-design-strategies", "title_zh": "提示词设计导论", "title_en": "Introduction to prompting", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/introduction-prompt-design", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/introduction-prompt-design.md.txt", "ext": "md"},
    {"id": "cloud-prompt-design-strategies", "cat": "03-cloud-prompt-design-strategies", "title_zh": "提示词策略总览", "title_en": "Overview of prompting strategies", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-design-strategies", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-design-strategies.md.txt", "ext": "md"},
    {"id": "cloud-clear-instructions", "cat": "03-cloud-prompt-design-strategies", "title_zh": "提供清晰具体的指令", "title_en": "Give clear and specific instructions", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/clear-instructions", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/clear-instructions.md.txt", "ext": "md"},
    {"id": "cloud-structure-prompts", "cat": "03-cloud-prompt-design-strategies", "title_zh": "结构化提示词设计 (XML/分隔符)", "title_en": "Structure prompts", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/structure-prompts", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/structure-prompts.md.txt", "ext": "md"},
    {"id": "cloud-contextual-information", "cat": "03-cloud-prompt-design-strategies", "title_zh": "添加上下文背景信息", "title_en": "Add contextual information", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/contextual-information", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/contextual-information.md.txt", "ext": "md"},
    {"id": "cloud-few-shot-examples", "cat": "03-cloud-prompt-design-strategies", "title_zh": "引入少样本示例 (Few-shot)", "title_en": "Include few-shot examples", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/few-shot-examples", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/few-shot-examples.md.txt", "ext": "md"},
    {"id": "cloud-break-down-prompts", "cat": "03-cloud-prompt-design-strategies", "title_zh": "将复杂任务拆解为更简单的提示词链", "title_en": "Break down complex tasks into simpler prompts", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/break-down-prompts", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/break-down-prompts.md.txt", "ext": "md"},
    {"id": "cloud-explain-reasoning", "cat": "03-cloud-prompt-design-strategies", "title_zh": "引导模型解释推理过程 (CoT)", "title_en": "Instruct the model to explain its reasoning", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/explain-reasoning", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/explain-reasoning.md.txt", "ext": "md"},
    {"id": "cloud-thinking-prompting-guide", "cat": "03-cloud-prompt-design-strategies", "title_zh": "思考模型专属提示词指南", "title_en": "Thinking models prompting guide", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking/prompting-guide", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking/prompting-guide.md.txt", "ext": "md"},
    {"id": "cloud-system-instruction-intro", "cat": "03-cloud-prompt-design-strategies", "title_zh": "系统指令概念介绍", "title_en": "System instructions introduction", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/system-instruction-introduction", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/system-instruction-introduction.md.txt", "ext": "md"},
    {"id": "cloud-system-instructions-use", "cat": "03-cloud-prompt-design-strategies", "title_zh": "使用系统指令实战配置", "title_en": "Use system instructions", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/system-instructions", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/system-instructions.md.txt", "ext": "md"},
    {"id": "cloud-safety-system-instructions", "cat": "03-cloud-prompt-design-strategies", "title_zh": "安全边界系统指令设计", "title_en": "Safety system instructions", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/safety-system-instructions", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/safety-system-instructions.md.txt", "ext": "md"},
    {"id": "cloud-adjust-parameter-values", "cat": "03-cloud-prompt-design-strategies", "title_zh": "调整生成参数优化输出", "title_en": "Experiment with parameter values", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/adjust-parameter-values", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/adjust-parameter-values.md.txt", "ext": "md"},
    {"id": "cloud-content-gen-params", "cat": "03-cloud-prompt-design-strategies", "title_zh": "内容生成采样参数完整参考", "title_en": "Content generation parameters", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/content-generation-parameters", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/content-generation-parameters.md.txt", "ext": "md"},
    {"id": "cloud-control-generated-output", "cat": "03-cloud-prompt-design-strategies", "title_zh": "控制结构化生成输出 (Response Schema)", "title_en": "Structured output / Control generated output", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/control-generated-output", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/control-generated-output.md.txt", "ext": "md"},
    {"id": "cloud-chat-prompts", "cat": "03-cloud-prompt-design-strategies", "title_zh": "多轮对话提示词设计", "title_en": "Multi-turn chat prompts", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/chat/chat-prompts", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/chat/chat-prompts.md.txt", "ext": "md"},
    {"id": "cloud-design-multimodal-prompts", "cat": "03-cloud-prompt-design-strategies", "title_zh": "设计多模态提示词", "title_en": "Design multimodal prompts", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/design-multimodal-prompts", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/design-multimodal-prompts.md.txt", "ext": "md"},
    {"id": "cloud-image-gen-best-practices", "cat": "03-cloud-prompt-design-strategies", "title_zh": "Gemini 图像生成提示词最佳实践", "title_en": "Gemini image generation best practices", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/gemini-image-generation-best-practices", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/gemini-image-generation-best-practices.md.txt", "ext": "md"},
    {"id": "cloud-video-gen-prompt-guide", "cat": "03-cloud-prompt-design-strategies", "title_zh": "视频生成提示词指南", "title_en": "Video generation prompt guide", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/video-gen-prompt-guide", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/video-gen-prompt-guide.md.txt", "ext": "md"},
    {"id": "cloud-video-best-practice", "cat": "03-cloud-prompt-design-strategies", "title_zh": "视频生成最佳实践", "title_en": "Best practices for generating videos", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/best-practice", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/best-practice.md.txt", "ext": "md"},
    {"id": "cloud-music-gen-prompt-guide", "cat": "03-cloud-prompt-design-strategies", "title_zh": "音乐生成提示词指南", "title_en": "Music generation prompt guide", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/music/music-gen-prompt-guide", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/music/music-gen-prompt-guide.md.txt", "ext": "md"},
    {"id": "cloud-tts-prompting-guide", "cat": "03-cloud-prompt-design-strategies", "title_zh": "语音合成 (TTS) 提示词指南", "title_en": "Text-to-speech prompting guide", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/text-to-speech/prompting-guide", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/text-to-speech/prompting-guide.md.txt", "ext": "md"},
    {"id": "cloud-guide-gemini-4-carbon", "cat": "03-cloud-prompt-design-strategies", "title_zh": "Gemini 4 Carbon 开发者行为规范与迁移指南", "title_en": "Developer's guide to Gemini 4 Carbon", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-carbon.md.txt", "ext": "md"},
    {"id": "cloud-guide-gemini-4-argon", "cat": "03-cloud-prompt-design-strategies", "title_zh": "Gemini 4 Argon 开发者行为规范与迁移指南", "title_en": "Developer's guide to Gemini 4 Argon", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-argon", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-argon.md.txt", "ext": "md"},
    {"id": "cloud-guide-gemini-4-neon", "cat": "03-cloud-prompt-design-strategies", "title_zh": "Gemini 4 Neon 开发者行为规范与迁移指南", "title_en": "Developer's guide to Gemini 4 Neon", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-neon", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-neon.md.txt", "ext": "md"},
    {"id": "cloud-guide-gemini-4-hydrogen", "cat": "03-cloud-prompt-design-strategies", "title_zh": "Gemini 4 Hydrogen 开发者行为规范与迁移指南", "title_en": "Developer's guide to Gemini 4 Hydrogen", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-hydrogen", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-hydrogen.md.txt", "ext": "md"},
    {"id": "cloud-guide-gemini-3-8-flash", "cat": "03-cloud-prompt-design-strategies", "title_zh": "Gemini 3.8 Flash 开发者行为规范指南", "title_en": "Developer's guide to Gemini 3.8 Flash", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-flash", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-flash.md.txt", "ext": "md"},
    {"id": "cloud-guide-gemini-3-8-live", "cat": "03-cloud-prompt-design-strategies", "title_zh": "Gemini 3.8 Live 开发者行为规范指南", "title_en": "Developer's guide to Gemini 3.8 Live", "web_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-live", "raw_url": "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-live.md.txt", "ext": "md"},

    # === 4. AI Studio & Gemini Developer API Docs ===
    {"id": "aistudio-prompting-strategies", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Gemini API 提示词工程与设计策略总指南", "title_en": "Prompt design strategies", "web_url": "https://aistudio.google.com/docs/prompting-strategies", "raw_url": "https://aistudio.google.com/docs/prompting-strategies.md", "ext": "md"},
    {"id": "aistudio-thinking", "cat": "04-aistudio-gemini-api-docs", "title_zh": "思考与推理能力调优指南", "title_en": "Thinking capabilities", "web_url": "https://aistudio.google.com/docs/thinking", "raw_url": "https://aistudio.google.com/docs/thinking.md", "ext": "md"},
    {"id": "aistudio-thought-signatures", "cat": "04-aistudio-gemini-api-docs", "title_zh": "思考签名与多步推理上下文保持", "title_en": "Thought signatures", "web_url": "https://aistudio.google.com/docs/thought-signatures", "raw_url": "https://aistudio.google.com/docs/thought-signatures.md", "ext": "md"},
    {"id": "aistudio-long-context", "cat": "04-aistudio-gemini-api-docs", "title_zh": "百万级长上下文提示词排布与优化", "title_en": "Long context", "web_url": "https://aistudio.google.com/docs/long-context", "raw_url": "https://aistudio.google.com/docs/long-context.md", "ext": "md"},
    {"id": "aistudio-long-decode", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Gemini 4 超长输出解码指南 (Long decode)", "title_en": "Long decode", "web_url": "https://aistudio.google.com/docs/long-decode", "raw_url": "https://aistudio.google.com/docs/long-decode.md", "ext": "md"},
    {"id": "aistudio-structured-output", "cat": "04-aistudio-gemini-api-docs", "title_zh": "结构化 JSON 输出控制", "title_en": "Structured outputs", "web_url": "https://aistudio.google.com/docs/structured-output", "raw_url": "https://aistudio.google.com/docs/structured-output.md", "ext": "md"},
    {"id": "aistudio-function-calling", "cat": "04-aistudio-gemini-api-docs", "title_zh": "函数调用提示词与工具声明最佳实践", "title_en": "Function calling best practices", "web_url": "https://aistudio.google.com/docs/function-calling#best-practices", "raw_url": "https://aistudio.google.com/docs/function-calling.md", "ext": "md"},
    {"id": "aistudio-optimization", "cat": "04-aistudio-gemini-api-docs", "title_zh": "API 推理成本与延迟优化总览", "title_en": "Optimization overview", "web_url": "https://aistudio.google.com/docs/optimization", "raw_url": "https://aistudio.google.com/docs/optimization.md", "ext": "md"},
    {"id": "aistudio-caching", "cat": "04-aistudio-gemini-api-docs", "title_zh": "上下文缓存优化 (Context caching)", "title_en": "Context caching", "web_url": "https://aistudio.google.com/docs/caching", "raw_url": "https://aistudio.google.com/docs/caching.md", "ext": "md"},
    {"id": "aistudio-files-prompt-guide", "cat": "04-aistudio-gemini-api-docs", "title_zh": "多模态媒体文件提示词技巧", "title_en": "Prompting with media files", "web_url": "https://aistudio.google.com/docs/files#prompt-guide", "raw_url": "https://aistudio.google.com/docs/files.md", "ext": "md"},
    {"id": "aistudio-image-generation", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Nano Banana 图像生成提示词指南", "title_en": "Image generation prompt guide", "web_url": "https://aistudio.google.com/docs/image-generation#prompt-guide", "raw_url": "https://aistudio.google.com/docs/image-generation.md", "ext": "md"},
    {"id": "aistudio-veo", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Veo 视频生成提示词指南", "title_en": "Veo video generation prompt guide", "web_url": "https://aistudio.google.com/docs/veo#prompt-guide", "raw_url": "https://aistudio.google.com/docs/veo.md", "ext": "md"},
    {"id": "aistudio-omni-flash", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Gemini Omni Flash 对话式视频编辑提示词指南", "title_en": "Gemini Omni Flash prompt guide", "web_url": "https://aistudio.google.com/docs/omni#prompt-guide", "raw_url": "https://aistudio.google.com/docs/omni.md", "ext": "md"},
    {"id": "aistudio-genie-prompting", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Genie 4 交互世界提示词与控制指南", "title_en": "Genie 4 prompt and controls guide", "web_url": "https://aistudio.google.com/docs/genie-prompting", "raw_url": "https://aistudio.google.com/docs/genie-prompting.md", "ext": "md"},
    {"id": "aistudio-lyria-prompt-guide", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Lyria 3.5 音乐生成提示词指南", "title_en": "Lyria prompt guide", "web_url": "https://aistudio.google.com/docs/lyria-prompt-guide", "raw_url": "https://aistudio.google.com/docs/lyria-prompt-guide.md", "ext": "md"},
    {"id": "aistudio-voice-design", "cat": "04-aistudio-gemini-api-docs", "title_zh": "TTS 自然语言音色设计提示词指南", "title_en": "Text-to-speech Voice design", "web_url": "https://aistudio.google.com/docs/voice-design", "raw_url": "https://aistudio.google.com/docs/voice-design.md", "ext": "md"},
    {"id": "aistudio-voice-remixing", "cat": "04-aistudio-gemini-api-docs", "title_zh": "TTS 自然语言音色混音指令指南", "title_en": "Text-to-speech Voice remixing", "web_url": "https://aistudio.google.com/docs/voice-remixing", "raw_url": "https://aistudio.google.com/docs/voice-remixing.md", "ext": "md"},
    {"id": "aistudio-live-best-practices", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Gemini Live API 实时交互最佳实践", "title_en": "Live API best practices", "web_url": "https://aistudio.google.com/docs/live-api/best-practices", "raw_url": "https://aistudio.google.com/docs/live-api/best-practices.md", "ext": "md"},
    {"id": "aistudio-learnlm", "cat": "04-aistudio-gemini-api-docs", "title_zh": "LearnLM 教育教学法系统指令模板指南", "title_en": "LearnLM pedagogical system instructions", "web_url": "https://aistudio.google.com/docs/learnlm", "raw_url": "https://aistudio.google.com/docs/learnlm.md", "ext": "md"},
    {"id": "aistudio-safety-guidance", "cat": "04-aistudio-gemini-api-docs", "title_zh": "缓解安全与幻觉风险的提示词调整指南", "title_en": "Safety and factuality guidance", "web_url": "https://aistudio.google.com/docs/safety-guidance", "raw_url": "https://aistudio.google.com/docs/safety-guidance.md", "ext": "md"},
    {"id": "aistudio-coding-agents", "cat": "04-aistudio-gemini-api-docs", "title_zh": "为编程 Agent 配置官方 Gemini 上下文与 Skills", "title_en": "Coding agent setup", "web_url": "https://aistudio.google.com/docs/coding-agents", "raw_url": "https://aistudio.google.com/docs/coding-agents.md", "ext": "md"},
    {"id": "aistudio-whats-new-gemini-4-carbon", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Gemini 4 Carbon 新特性与思考层级指南", "title_en": "Gemini 4 Carbon - what's new", "web_url": "https://aistudio.google.com/docs/whats-new-gemini-4-carbon", "raw_url": "https://aistudio.google.com/docs/whats-new-gemini-4-carbon.md", "ext": "md"},
    {"id": "aistudio-llms-index", "cat": "04-aistudio-gemini-api-docs", "title_zh": "AI Studio 官方机器可读文档总索引 (llms.txt)", "title_en": "AI Studio llms.txt index", "web_url": "https://aistudio.google.com/llms.txt", "raw_url": "https://aistudio.google.com/llms.txt", "ext": "txt"},

    # === 5. Cloud DevTools, Code Assist, CLI & Antigravity ===
    {"id": "antigravity-prompting", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "Google Antigravity 官方提示词与指令编写规范", "title_en": "Prompting and instructions - Google Antigravity", "web_url": "https://antigravity.google/docs/learn/prompting/", "raw_url": None, "ext": "md"},
    {"id": "gcloud-write-prompts", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "为 Gemini in Google Cloud 编写更优质的提示词", "title_en": "Write better prompts for Gemini in Google Cloud", "web_url": "https://docs.cloud.google.com/gemini/docs/discover/write-prompts", "raw_url": "https://docs.cloud.google.com/gemini/docs/discover/write-prompts.md.txt", "ext": "md"},
    {"id": "gcloud-engineer-agentic-prompts", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "面向 Agentic AI 的系统指令与提示词工程", "title_en": "System instructions and prompt engineering for agentic AI", "web_url": "https://docs.cloud.google.com/gemini/docs/discover/engineer-agentic-prompts", "raw_url": "https://docs.cloud.google.com/gemini/docs/discover/engineer-agentic-prompts.md.txt", "ext": "md"},
    {"id": "gcloud-bigquery-sql-gemini", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "BigQuery 中使用 Gemini 辅助编写 SQL 提示词指南", "title_en": "Write queries with Gemini assistance in BigQuery", "web_url": "https://docs.cloud.google.com/bigquery/docs/write-sql-gemini", "raw_url": "https://docs.cloud.google.com/bigquery/docs/write-sql-gemini.md.txt", "ext": "md"},
    {"id": "codeassist-agent-mode", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "Gemini Code Assist Agent 模式结对编程提示指南", "title_en": "Use the Gemini Code Assist agent mode", "web_url": "https://docs.cloud.google.com/gemini/docs/codeassist/use-agentic-chat-pair-programmer", "raw_url": "https://docs.cloud.google.com/gemini/docs/codeassist/use-agentic-chat-pair-programmer.md.txt", "ext": "md"},
    {"id": "codeassist-write-code", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "使用 Gemini Code Assist 编写代码提示词技巧", "title_en": "Code with Gemini Code Assist", "web_url": "https://docs.cloud.google.com/gemini/docs/codeassist/write-code-gemini", "raw_url": "https://docs.cloud.google.com/gemini/docs/codeassist/write-code-gemini.md.txt", "ext": "md"},
    {"id": "codeassist-review-style-guide", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "自定义代码审查提示规则 (styleguide.md)", "title_en": "Code review style guide", "web_url": "https://docs.cloud.google.com/gemini/docs/code-review/style-guide", "raw_url": "https://docs.cloud.google.com/gemini/docs/code-review/style-guide.md.txt", "ext": "md"},
    {"id": "gemini-cli-gemini-md", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "Gemini CLI 使用 GEMINI.md 提供持久化上下文与指令", "title_en": "Provide context with GEMINI.md files", "web_url": "https://geminicli.com/docs/cli/gemini-md/", "raw_url": "https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/gemini-md.md", "ext": "md"},
    {"id": "dialogflow-cx-playbooks", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "Dialogflow CX Playbooks 自然语言指令设计", "title_en": "Dialogflow CX Playbooks", "web_url": "https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook", "raw_url": "https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook.md.txt", "ext": "md"},
    {"id": "android-studio-prompt-library", "cat": "05-devtools-code-assist-cli-antigravity", "title_zh": "Android Studio 使用提示词库保存与管理提示词", "title_en": "Save and manage prompts with the Prompt Library", "web_url": "https://developer.android.com/studio/gemini/prompt-library", "raw_url": None, "ext": "md"},

    # === 6. Firebase AI Logic, Genkit & On-Device Gemini Nano ===
    {"id": "firebase-prompt-design", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Firebase AI Logic 理解提示词设计", "title_en": "Understand prompt design - Firebase AI Logic", "web_url": "https://firebase.google.com/docs/ai-logic/prompt-design", "raw_url": None, "ext": "md"},
    {"id": "firebase-system-instructions", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Firebase AI Logic 使用系统指令引导模型", "title_en": "Use system instructions - Firebase AI Logic", "web_url": "https://firebase.google.com/docs/ai-logic/system-instructions", "raw_url": None, "ext": "md"},
    {"id": "firebase-server-templates-start", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Firebase 服务端提示词模板快速入门", "title_en": "Get started with server prompt templates", "web_url": "https://firebase.google.com/docs/ai-logic/server-prompt-templates/get-started", "raw_url": None, "ext": "md"},
    {"id": "firebase-server-templates-best-practices", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Firebase 服务端提示词模板最佳实践", "title_en": "Best practices for server prompt templates", "web_url": "https://firebase.google.com/docs/ai-logic/server-prompt-templates/best-practices-and-considerations", "raw_url": None, "ext": "md"},
    {"id": "firebase-server-templates-syntax", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Firebase 服务端提示词模板语法与示例", "title_en": "Server prompt templates syntax and examples", "web_url": "https://firebase.google.com/docs/ai-logic/server-prompt-templates/syntax-and-examples", "raw_url": None, "ext": "md"},
    {"id": "firebase-server-templates-versioning", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "结合 Remote Config 进行提示词版本控制与实验", "title_en": "Prompt versioning with Remote Config", "web_url": "https://firebase.google.com/docs/ai-logic/server-prompt-templates/versioning-with-remote-config", "raw_url": None, "ext": "md"},
    {"id": "genkit-dotprompt", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Genkit Dotprompt 提示词即代码管理指南", "title_en": "Managing prompts with Dotprompt - Genkit", "web_url": "https://genkit.dev/docs/js/dotprompt/", "raw_url": None, "ext": "md"},
    {"id": "chrome-prompt-api", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Chrome 内置 AI (Gemini Nano) Prompt API 指南", "title_en": "Chrome Built-in AI - The Prompt API", "web_url": "https://developer.chrome.com/docs/ai/prompt-api", "raw_url": None, "ext": "md"},
    {"id": "chrome-built-in-ai-dos-donts", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Chrome 端侧 AI 提示词与调用准则 (Do's and don'ts)", "title_en": "Built-in AI APIs: Do's and don'ts", "web_url": "https://developer.chrome.com/docs/ai/built-in-ai-dos-donts", "raw_url": None, "ext": "md"},
    {"id": "chrome-prompt-api-structured-output", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Chrome Prompt API JSON Schema 结构化输出支持", "title_en": "Structured output support for the Prompt API", "web_url": "https://developer.chrome.com/docs/ai/structured-output-for-prompt-api", "raw_url": None, "ext": "md"},
    {"id": "mlkit-gemini-nano-prompt", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "ML Kit Android 端侧 Gemini Nano 自定义提示词指南", "title_en": "ML Kit GenAI Prompt API (Gemini Nano)", "web_url": "https://developers.google.com/ml-kit/genai/prompt/android", "raw_url": None, "ext": "md"},
    {"id": "gemma-prompt-formatting", "cat": "06-firebase-genkit-and-on-device-nano", "title_zh": "Gemma 控制标记与提示词底层结构指南", "title_en": "Gemma prompt formatting and system instructions", "web_url": "https://gemma.ai/get-started/prompt-formatting/", "raw_url": None, "ext": "md"},

    # === 7. Workspace, Consumer Apps, Courses & Whitepapers ===
    {"id": "workspace-writing-effective-prompts", "cat": "07-workspace-consumer-and-guides", "title_zh": "Gemini for Workspace 高效商业提示词指南 (P.T.C.F. 法则)", "title_en": "Writing effective AI prompts - Gemini for Workspace", "web_url": "https://workspace.google.com/resources/ai/writing-effective-prompts/", "raw_url": None, "ext": "md"},
    {"id": "gemini-app-gems-rewrite", "cat": "07-workspace-consumer-and-guides", "title_zh": "Gemini App 自定义 Gems 与内置指令重写工具帮助", "title_en": "Use Gems in Gemini Apps (Instruction Rewrite)", "web_url": "https://support.google.com/gemini/answer/15146780?hl=en", "raw_url": None, "ext": "md"},
    {"id": "gemini-app-image-prompts", "cat": "07-workspace-consumer-and-guides", "title_zh": "Gemini App 生成与编辑图像提示词帮助", "title_en": "Generate & edit images with Gemini Apps", "web_url": "https://support.google.com/gemini/answer/14286560?hl=en", "raw_url": None, "ext": "md"},
    {"id": "cloud-discover-prompt-engineering", "cat": "07-workspace-consumer-and-guides", "title_zh": "Google Cloud 什么是提示词工程科普指南", "title_en": "Prompt Engineering for AI Guide", "web_url": "https://cloud.google.com/discover/what-is-prompt-engineering", "raw_url": None, "ext": "md"},
    {"id": "google-skills-course-976", "cat": "07-workspace-consumer-and-guides", "title_zh": "Google Skills 官方实验课：Prompt Design in Agent Platform", "title_en": "Prompt Design in Agent Platform (Course 976)", "web_url": "https://www.skills.google/course_templates/976", "raw_url": None, "ext": "md"},

    # === 8. Official GitHub Notebooks (.ipynb) ===
    {"id": "nb-optimizer-getting-started", "cat": "08-notebooks/vertex-prompt-optimizer", "title_zh": "Vertex AI Prompt Optimizer 快速入门 Notebook", "title_en": "Get Started with Vertex AI Prompt Optimizer", "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer.ipynb", "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer.ipynb", "ext": "ipynb"},
    {"id": "nb-optimizer-custom-metric", "cat": "08-notebooks/vertex-prompt-optimizer", "title_zh": "Vertex AI Prompt Optimizer 自定义评估指标优化 Notebook", "title_en": "Vertex AI Prompt Optimizer - Custom Metric", "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_custom_metric.ipynb", "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_custom_metric.ipynb", "ext": "ipynb"},
    {"id": "nb-optimizer-long-prompt", "cat": "08-notebooks/vertex-prompt-optimizer", "title_zh": "Vertex AI Prompt Optimizer 长提示词自动优化 Notebook", "title_en": "Vertex AI Prompt Optimizer - Long Prompt", "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_long_prompt.ipynb", "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_long_prompt.ipynb", "ext": "ipynb"},
    {"id": "nb-optimizer-multimodality", "cat": "08-notebooks/vertex-prompt-optimizer", "title_zh": "Vertex AI Prompt Optimizer 多模态提示词自动优化 Notebook", "title_en": "Vertex AI Prompt Optimizer - Multimodality", "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_multimodality.ipynb", "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_multimodality.ipynb", "ext": "ipynb"},
    {"id": "nb-optimizer-tool-usage", "cat": "08-notebooks/vertex-prompt-optimizer", "title_zh": "Vertex AI Prompt Optimizer 工具调用提示词自动优化 Notebook", "title_en": "Vertex AI Prompt Optimizer - Tool Usage", "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_tool_usage.ipynb", "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/prompt_optimizer/get_started_with_vertex_ai_prompt_optimizer_tool_usage.ipynb", "ext": "ipynb"},
    {"id": "nb-optimizer-ui", "cat": "08-notebooks/vertex-prompt-optimizer", "title_zh": "Vertex AI Prompt Optimizer 可视化 UI 调优面板 Notebook", "title_en": "Vertex AI Prompt Optimizer UI", "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/prompt_optimizer/vertex_ai_prompt_optimizer_ui.ipynb", "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/prompt_optimizer/vertex_ai_prompt_optimizer_ui.ipynb", "ext": "ipynb"},
    {"id": "nb-gcp-intro-prompt-design", "cat": "08-notebooks/vertex-prompt-optimizer", "title_zh": "Google Cloud Gemini 提示词设计导论实战 Notebook", "title_en": "Intro to Prompt Design (GCP)", "web_url": "https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/prompts/intro_prompt_design.ipynb", "raw_url": "https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/prompts/intro_prompt_design.ipynb", "ext": "ipynb"},

    # Gemini Cookbook 14 Prompting Notebooks + Quickstart
    {"id": "nb-cookbook-quickstart-prompting", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "Gemini Cookbook 提示词快速入门", "title_en": "Prompting Quickstart", "web_url": "https://github.com/google-gemini/cookbook/blob/main/quickstarts/Prompting.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/quickstarts/Prompting.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-cot", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "思维链提示词 (Chain-of-thought prompting)", "title_en": "Chain-of-thought prompting", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Chain_of_thought_prompting.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Chain_of_thought_prompting.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-self-ask", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "自我追问拆解提示词 (Self-ask prompting)", "title_en": "Self-ask prompting", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Self_ask_prompting.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Self_ask_prompting.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-add-prefixes", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "输出前缀引导技巧 (Add prefixes)", "title_en": "Add prefixes", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Add_prefixes.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Add_prefixes.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-base-cases", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "提供基准边界条件防幻觉 (Providing base cases)", "title_en": "Providing base cases", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Providing_base_cases.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Providing_base_cases.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-role-prompting", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "角色扮演提示词 (Role prompting)", "title_en": "Role prompting", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Role_prompting.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Role_prompting.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-few-shot", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "少样本提示词 (Few-shot prompting)", "title_en": "Few-shot prompting", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Few_shot_prompting.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Few_shot_prompting.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-zero-shot", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "零样本提示词 (Zero-shot prompting)", "title_en": "Zero-shot prompting", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Zero_shot_prompting.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Zero_shot_prompting.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-adding-context", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "添加背景上下文信息 (Adding context information)", "title_en": "Adding context information", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Adding_context_information.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Adding_context_information.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-basic-eval", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "基础模型输出评估 (Basic Evaluation)", "title_en": "Basic Evaluation", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Evaluation.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Basic_Evaluation.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-basic-classification", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "分类任务提示词模板 (Basic Classification)", "title_en": "Basic Classification", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Classification.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Basic_Classification.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-basic-extraction", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "信息抽取提示词模板 (Basic Information Extraction)", "title_en": "Basic Information Extraction", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Information_Extraction.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Basic_Information_Extraction.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-basic-reasoning", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "逻辑推理提示词模板 (Basic Reasoning)", "title_en": "Basic Reasoning", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Reasoning.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Basic_Reasoning.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-basic-codegen", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "代码生成提示词模板 (Basic Code Generation)", "title_en": "Basic Code Generation", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Code_Generation.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Basic_Code_Generation.ipynb", "ext": "ipynb"},
    {"id": "nb-cookbook-basic-codereview", "cat": "08-notebooks/gemini-cookbook-prompting", "title_zh": "代码审查提示词模板 (Basic Code Review)", "title_en": "Basic Code Review", "web_url": "https://github.com/google-gemini/cookbook/blob/main/examples/prompting/Basic_Code_Review.ipynb", "raw_url": "https://raw.githubusercontent.com/google-gemini/cookbook/main/examples/prompting/Basic_Code_Review.ipynb", "ext": "ipynb"},

    # === Round 4 Deep-Audit Additions ===
    {'id': 'adk-llm-agents-instructions', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'ADK LLM Agents 系统指令与动态模板设计', 'title_en': 'ADK LLM Agents & Instructions', 'web_url': 'https://adk.dev/agents/llm-agents/', 'raw_url': 'https://raw.githubusercontent.com/google/adk-docs/main/docs/agents/llm-agents.md', 'ext': 'md'},
    {'id': 'adk-context-management', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'ADK 上下文工程总览 (Context Management)', 'title_en': 'ADK Context Overview', 'web_url': 'https://adk.dev/context/', 'raw_url': 'https://raw.githubusercontent.com/google/adk-docs/main/docs/context/index.md', 'ext': 'md'},
    {'id': 'adk-context-compaction', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'ADK 上下文自动压缩优化 (Context Compaction)', 'title_en': 'ADK Context Compaction', 'web_url': 'https://adk.dev/context/compaction/', 'raw_url': 'https://raw.githubusercontent.com/google/adk-docs/main/docs/context/compaction.md', 'ext': 'md'},
    {'id': 'adk-context-caching', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'ADK 上下文缓存优化 (Context Caching)', 'title_en': 'ADK Context Caching', 'web_url': 'https://adk.dev/context/caching/', 'raw_url': 'https://raw.githubusercontent.com/google/adk-docs/main/docs/context/caching.md', 'ext': 'md'},
    {'id': 'adk-skills-progressive-disclosure', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'ADK Skills 渐进式指令按需加载优化', 'title_en': 'ADK Skills (Progressive Instruction Loading)', 'web_url': 'https://adk.dev/skills/', 'raw_url': 'https://raw.githubusercontent.com/google/adk-docs/main/docs/skills/index.md', 'ext': 'md'},
    {'id': 'adk-evaluate', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'ADK 智能体与指令评估体系 (adk eval)', 'title_en': 'ADK Agent Evaluation', 'web_url': 'https://adk.dev/evaluate/', 'raw_url': 'https://raw.githubusercontent.com/google/adk-docs/main/docs/evaluate/index.md', 'ext': 'md'},
    {'id': 'cx-agent-studio-instructions', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'CX Agent Studio 智能体指令编写规范', 'title_en': 'CX Agent Studio Instructions', 'web_url': 'https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/instruction', 'raw_url': 'https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/instruction.md.txt', 'ext': 'md'},
    {'id': 'cx-agent-studio-guardrails', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'CX Agent Studio 提示词安全护栏配置', 'title_en': 'CX Agent Studio Guardrails', 'web_url': 'https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail', 'raw_url': 'https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt', 'ext': 'md'},
    {'id': 'cx-agent-studio-evaluation', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'CX Agent Studio 智能体效果评估', 'title_en': 'CX Agent Studio Evaluation', 'web_url': 'https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation', 'raw_url': 'https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt', 'ext': 'md'},
    {'id': 'cloud-agent-evaluation', 'cat': '02-agent-optimization-and-example-store', 'title_zh': 'Cloud 平台级智能体轨迹与响应评估', 'title_en': 'Agent evaluation', 'web_url': 'https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation', 'raw_url': 'https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation.md.txt', 'ext': 'md'},
    {'id': 'cloud-metrics-prompt-templates', 'cat': '02-agent-optimization-and-example-store', 'title_zh': '模型评估指标底层裁判提示词模板库 (Metric prompt templates)', 'title_en': 'Metric prompt templates for model-based evaluation', 'web_url': 'https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/metrics-templates', 'raw_url': 'https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/metrics-templates.md.txt', 'ext': 'md'},
    {'id': 'vertex-prompt-gallery-samples', 'cat': '03-cloud-prompt-design-strategies', 'title_zh': 'Vertex AI 官方生成式 AI 提示词模板样例库', 'title_en': 'Generative AI prompt samples (Prompt Gallery)', 'web_url': 'https://docs.cloud.google.com/vertex-ai/generative-ai/docs/prompt-gallery', 'raw_url': None, 'ext': 'md'},
    {'id': 'cloud-model-armor-overview', 'cat': '03-cloud-prompt-design-strategies', 'title_zh': 'Model Armor 提示词注入检测与输入输出安全防护', 'title_en': 'Model Armor overview (Prompt Injection Defense)', 'web_url': 'https://docs.cloud.google.com/model-armor/overview', 'raw_url': 'https://docs.cloud.google.com/model-armor/overview.md.txt', 'ext': 'md'},
    {'id': 'antigravity-cli-prompting', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Antigravity CLI 终端提示词与交互指南', 'title_en': 'Prompting and interaction - Antigravity CLI', 'web_url': 'https://antigravity.google/docs/cli/prompting/', 'raw_url': None, 'ext': 'md'},
    {'id': 'antigravity-cli-best-practices', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Antigravity CLI 提示与工作流最佳实践', 'title_en': 'CLI best practices - Antigravity CLI', 'web_url': 'https://antigravity.google/docs/cli/best-practices/', 'raw_url': None, 'ext': 'md'},
    {'id': 'antigravity-context-and-tokens', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Antigravity 上下文窗口与 Token 优化指南', 'title_en': 'Context windows and tokens - Google Antigravity', 'web_url': 'https://antigravity.google/docs/learn/context-and-tokens/', 'raw_url': None, 'ext': 'md'},
    {'id': 'antigravity-verification-guardrails', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Antigravity 验证闭环与提示护栏指南', 'title_en': 'Verification and guardrails - Google Antigravity', 'web_url': 'https://antigravity.google/docs/learn/verification-and-guardrails/', 'raw_url': None, 'ext': 'md'},
    {'id': 'antigravity-rules', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Antigravity Rules 持久化规则指令配置', 'title_en': 'Rules - Google Antigravity', 'web_url': 'https://antigravity.google/docs/rules/', 'raw_url': None, 'ext': 'md'},
    {'id': 'antigravity-skills', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Antigravity Agent Skills 模块化指令封装规范', 'title_en': 'Agent skills - Google Antigravity', 'web_url': 'https://antigravity.google/docs/skills/', 'raw_url': None, 'ext': 'md'},
    {'id': 'antigravity-sdk-personas', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Antigravity SDK Personas 角色系统提示词设计', 'title_en': 'Personas - Antigravity SDK', 'web_url': 'https://antigravity.google/docs/sdk/personas/', 'raw_url': None, 'ext': 'md'},
    {'id': 'gemini-cli-system-prompt-override', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Gemini CLI 底层系统提示词覆写指南 (GEMINI_SYSTEM_MD)', 'title_en': 'System Prompt Override (GEMINI_SYSTEM_MD)', 'web_url': 'https://geminicli.com/docs/cli/system-prompt/', 'raw_url': 'https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/system-prompt.md', 'ext': 'md'},
    {'id': 'gemini-cli-model-steering', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Gemini CLI 模型行为引导指南 (Model Steering)', 'title_en': 'Model steering - Gemini CLI', 'web_url': 'https://geminicli.com/docs/cli/model-steering/', 'raw_url': 'https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/model-steering.md', 'ext': 'md'},
    {'id': 'gemini-cli-generation-settings', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Gemini CLI 高级模型采样与思考参数配置', 'title_en': 'Advanced Model Configuration - Gemini CLI', 'web_url': 'https://geminicli.com/docs/cli/generation-settings/', 'raw_url': 'https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/generation-settings.md', 'ext': 'md'},
    {'id': 'gemini-cli-custom-commands', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Gemini CLI 自定义复用提示词命令 (.toml)', 'title_en': 'Custom commands - Gemini CLI', 'web_url': 'https://geminicli.com/docs/cli/custom-commands/', 'raw_url': 'https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/custom-commands.md', 'ext': 'md'},
    {'id': 'gemini-cli-skills-best-practices', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Gemini CLI 编写高质量 Agent Skill 指令最佳实践', 'title_en': 'Agent Skill best practices - Gemini CLI', 'web_url': 'https://geminicli.com/docs/cli/skills-best-practices/', 'raw_url': 'https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/skills-best-practices.md', 'ext': 'md'},
    {'id': 'dialogflow-playbook-instructions', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Dialogflow CX Playbook 步骤化提示指令规范', 'title_en': 'Playbook instructions - Dialogflow CX', 'web_url': 'https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook/instruction', 'raw_url': 'https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook/instruction.md.txt', 'ext': 'md'},
    {'id': 'dialogflow-playbook-examples', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Dialogflow CX Playbook 少样本对话轨迹示例设计', 'title_en': 'Playbook examples - Dialogflow CX', 'web_url': 'https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook/example', 'raw_url': 'https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook/example.md.txt', 'ext': 'md'},
    {'id': 'dialogflow-playbook-goals', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Dialogflow CX Playbook 高层目标提示定义', 'title_en': 'Playbook goals - Dialogflow CX', 'web_url': 'https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook/goal', 'raw_url': 'https://docs.cloud.google.com/dialogflow/cx/docs/concept/playbook/goal.md.txt', 'ext': 'md'},
    {'id': 'alloydb-write-sql-gemini', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'AlloyDB 使用 Gemini 自然语言提示词编写与优化 SQL', 'title_en': 'Write SQL with Gemini assistance in AlloyDB', 'web_url': 'https://docs.cloud.google.com/alloydb/docs/write-sql-gemini', 'raw_url': 'https://docs.cloud.google.com/alloydb/docs/write-sql-gemini.md.txt', 'ext': 'md'},
    {'id': 'apigee-prompt-token-limit-policy', 'cat': '05-devtools-code-assist-cli-antigravity', 'title_zh': 'Apigee AI 网关提示词 Token 限流保护策略', 'title_en': 'Apigee PromptTokenLimit policy', 'web_url': 'https://docs.cloud.google.com/apigee/docs/api-platform/reference/policies/prompt-token-limit-policy', 'raw_url': 'https://docs.cloud.google.com/apigee/docs/api-platform/reference/policies/prompt-token-limit-policy.md.txt', 'ext': 'md'},
    {'id': 'firebase-server-templates-multiturn', 'cat': '06-firebase-genkit-and-on-device-nano', 'title_zh': 'Firebase 服务端提示词模板多轮对话集成', 'title_en': 'Multi-turn interactions with server prompt templates', 'web_url': 'https://firebase.google.com/docs/ai-logic/server-prompt-templates/multi-turn-interactions', 'raw_url': None, 'ext': 'md'},
    {'id': 'firebase-server-templates-advanced', 'cat': '06-firebase-genkit-and-on-device-nano', 'title_zh': 'Firebase 服务端提示词模板高阶工作流', 'title_en': 'Advanced workflows for server prompt templates', 'web_url': 'https://firebase.google.com/docs/ai-logic/server-prompt-templates/advanced-workflows', 'raw_url': None, 'ext': 'md'},
    {'id': 'nb-prompt-attacks-mitigation', 'cat': '08-notebooks/vertex-prompt-optimizer', 'title_zh': 'Gemini 提示词攻击与注入防御实战 Notebook', 'title_en': 'Gemini Prompt Attacks Mitigation Examples', 'web_url': 'https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/responsible-ai/gemini_prompt_attacks_mitigation_examples.ipynb', 'raw_url': 'https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/responsible-ai/gemini_prompt_attacks_mitigation_examples.ipynb', 'ext': 'ipynb'},
]

# Also include portal-only / interactive URLs in catalog (not static articles, or interactive web apps)
PORTAL_ONLY = [
    {"id": "aistudio-prompt-gallery", "cat": "04-aistudio-gemini-api-docs", "title_zh": "Google AI Studio 官方提示词示例画廊 (交互式 Web 应用)", "title_en": "Google AI Studio Prompt Gallery", "web_url": "https://aistudio.google.com/gallery"},
    {"id": "kaggle-prompt-eng-whitepaper", "cat": "07-workspace-consumer-and-guides", "title_zh": "Google × Kaggle 官方《Prompt Engineering》68页深度技术白皮书", "title_en": "Google Prompt Engineering Whitepaper (Kaggle)", "web_url": "https://www.kaggle.com/whitepaper-prompt-engineering"},
    {"id": "aistudio-llms-full-corpus", "cat": "04-aistudio-gemini-api-docs", "title_zh": "AI Studio 全站文档单文件完整语料库 (llms-full.txt, 供大模型上下文缓存使用)", "title_en": "Full documentation corpus (llms-full.txt)", "web_url": "https://aistudio.google.com/llms-full.txt"},
]

def download_one(item):
    out_dir = ROOT / "mirrors" / item["cat"]
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{item['id']}.{item['ext']}"
    result = dict(item)
    result["local_path"] = f"mirrors/{item['cat']}/{item['id']}.{item['ext']}"
    result["source_mode"] = None
    result["status"] = "failed"
    result["bytes"] = 0

    # Try raw_url first if provided
    if item.get("raw_url"):
        try:
            data, final_u, code, ctype = fetch_bytes(item["raw_url"], timeout=20)
            if code == 200 and len(data) > 80 and b"<!DOCTYPE html>" not in data[:300] and b"<html" not in data[:300].lower():
                if item["ext"] == "md":
                    header = (
                        f"---\n"
                        f"title_zh: \"{item['title_zh']}\"\n"
                        f"title_en: \"{item['title_en']}\"\n"
                        f"official_url: \"{item['web_url']}\"\n"
                        f"raw_source_url: \"{item['raw_url']}\"\n"
                        f"archived_at: \"2026-11-25\"\n"
                        f"source_type: \"official_markdown\"\n"
                        f"---\n\n"
                    ).encode("utf-8")
                    final_bytes = header + data
                else:
                    final_bytes = data
                out_path.write_bytes(final_bytes)
                result["source_mode"] = "raw_markdown_or_ipynb"
                result["status"] = "ok"
                result["bytes"] = len(final_bytes)
                return result
        except Exception as e:
            result["raw_err"] = str(e)

    # Fallback to web_url HTML extraction
    try:
        clean_web = item["web_url"].split("#")[0]
        data, final_u, code, ctype = fetch_bytes(clean_web, timeout=25)
        if code == 200 and len(data) > 100:
            if item["ext"] in ("ipynb", "txt"):
                out_path.write_bytes(data)
                result["source_mode"] = "direct_download"
                result["status"] = "ok"
                result["bytes"] = len(data)
                return result
            html_str = data.decode("utf-8", errors="replace")
            # Try extracting article/main if present
            main_match = re.search(r"<(?:article|main)[^>]*>(.*?)</(?:article|main)>", html_str, flags=re.DOTALL | re.IGNORECASE)
            target_html = main_match.group(1) if main_match else html_str
            parser = SimpleHTMLToText()
            parser.feed(target_html)
            md_body = parser.get_markdown()
            header = (
                f"---\n"
                f"title_zh: \"{item['title_zh']}\"\n"
                f"title_en: \"{item['title_en']}\"\n"
                f"official_url: \"{item['web_url']}\"\n"
                f"archived_at: \"2026-11-25\"\n"
                f"source_type: \"html_extracted_snapshot\"\n"
                f"---\n\n"
                f"> 原文官方链接：{item['web_url']}\n\n"
            )
            full_text = (header + md_body + "\n").encode("utf-8")
            out_path.write_bytes(full_text)
            result["source_mode"] = "html_extracted"
            result["status"] = "ok"
            result["bytes"] = len(full_text)
            return result
    except Exception as e:
        result["web_err"] = str(e)

    return result

def main():
    print(f"Archiving {len(RESOURCES)} downloadable official resources...")
    results = []
    with ThreadPoolExecutor(max_workers=10) as ex:
        fut_map = {ex.submit(download_one, item): item for item in RESOURCES}
        for fut in as_completed(fut_map):
            r = fut.result()
            results.append(r)
            print(f"[{r['status'].upper()}] {r['id']} ({r['source_mode']}, {r['bytes']} bytes)")

    # Sort results in original RESOURCES order
    order_map = {item["id"]: idx for idx, item in enumerate(RESOURCES)}
    results.sort(key=lambda x: order_map[x["id"]])

    data_dir = ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    catalog = {
        "generated_at": "2026-11-25",
        "total_mirrored_files": sum(1 for r in results if r["status"] == "ok"),
        "total_portal_links": len(PORTAL_ONLY),
        "total_entries": len(results) + len(PORTAL_ONLY),
        "resources": results,
        "portal_only_links": PORTAL_ONLY,
    }
    (data_dir / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    ok_cnt = sum(1 for r in results if r["status"] == "ok")
    fail_cnt = len(results) - ok_cnt
    print(f"\nSUMMARY: {ok_cnt} OK, {fail_cnt} FAILED out of {len(RESOURCES)}")
    if fail_cnt:
        for r in results:
            if r["status"] != "ok":
                print("FAILED ITEM:", r)

if __name__ == "__main__":
    main()
