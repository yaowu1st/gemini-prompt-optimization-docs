---
title_zh: "Cloud 平台级智能体轨迹与响应评估"
title_en: "Agent evaluation"
official_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation"
raw_source_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation.md.txt"
archived_at: "2026-12-11"
source_type: "official_markdown"
---

> Documentation index: https://docs.cloud.google.com/gemini-enterprise-agent-platform/llms.txt

> [!NOTE]
> To see an example of End-to-end agent evaluation,
> run the "Multi-Turn Agent Evaluation with User Simulation, Metric Registration, and Auto Loss Analysis" notebook in one of the following
> environments:
>
> [![](https://docs.cloud.google.com/static/vertex-ai/images/colab-logo-32px.png)Open in Colab](https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/multi_turn_agent_evaluation_with_user_simulation_metric_registration_auto_loss_analysis.ipynb)
>
>
> \|
>
> [![](https://docs.cloud.google.com/static/vertex-ai/images/colab-enterprise-logo-32px.png)Open in Colab Enterprise](https://console.cloud.google.com/agent-platform/colab/import/https%3A%2F%2Fraw.githubusercontent.com%2FGoogleCloudPlatform%2Fgenerative-ai%2Fmain%2Fgemini%2Fevaluation%2Fmulti_turn_agent_evaluation_with_user_simulation_metric_registration_auto_loss_analysis.ipynb)
>
>
> \|
>
> [![](https://docs.cloud.google.com/static/vertex-ai/images/vertex-ai-workbench-logo-32px.png)Open
> in Agent Platform Workbench](https://console.cloud.google.com/agent-platform/workbench/deploy-notebook?download_url=https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/evaluation/multi_turn_agent_evaluation_with_user_simulation_metric_registration_auto_loss_analysis.ipynb)
>
>
> \|
>
> [![](https://docs.cloud.google.com/static/vertex-ai/images/github-logo-32px.png)View on GitHub](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/multi_turn_agent_evaluation_with_user_simulation_metric_registration_auto_loss_analysis.ipynb)

<br />

This document describes how to use agent evaluation to measure and improve the
performance, safety, and quality of your agents.

To learn more about model evaluation, see [Gen AI evaluation service
overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview).

## Procedure summary

| Phase | Activity | Goal |
|---|---|---|
| **Design** | Define eval cases | Specify agent tasks and expected outcomes. |
| **Execution** | Run inferences | Generate real-world or simulated conversation traces. |
| **Scoring** | Compute metrics | Grade traces using automated raters (Task Success, Safety). |
| **Refinement** | Optimize agent | Propose and verify improvements to instructions or tools. |

## Evaluation process

Evaluation follows a structured, iterative workflow:

1. **Define eval cases** : An *eval case* is a specification that defines an agent's task. An eval case can include one or multiple conversation steps, the conversation context (the agent's state), and a specification for simulating user responses during inference.
2. **Run inferences** : *Inference* is the execution of an eval case. If an eval case contains a conversation plan, user responses are simulated during inference.
3. **Generate traces** : Each inference run captures the agent's behavior in a trace. A *trace* is a factual, immutable record of the agent's behavior, including model inputs, responses, and tool calls.
4. **Compute metrics** : *Metrics* are scores computed for each trace using prebuilt or custom raters. Some metrics, like **Exact Match** , are *reference-based* and require an eval case with a reference answer. Others, like **Helpfulness** , are *reference-free* and evaluate the trace on its own. This automated evaluation lets you score traces captured from production traffic or external logs, independent of a managed test environment.
5. **Conduct analysis**: Analyze metrics, rubrics, and verdicts to identify key agent issues, link the agent issues back to test cases, and generate insights for improvement.
6. **Optimize the agent**: Use optimization to manage the entire evaluation cycle. This automated process analyzes results, proposes improvements to the agent, and iteratively reruns the process to verify performance gains.

### Evaluation workflow

You can integrate evaluation into two main stages of your workflow:

- **Local development iteration**: Evaluate an Agent Development Kit (ADK)-based agent locally to rapidly iterate on prompt engineering and tool configurations.
- **Deployed agent assessment**: Measure the quality of deployed agents by analyzing historical traces or running synthetic benchmarks against agent endpoints.

## Core capabilities

Agent evaluation helps you build an initial evaluation suite, even
without existing test data. The following features help automate the process of
generating test cases and refining your agentic systems:

- **Scenario generation and user simulation**: Automatically generate
  diverse, multi-turn synthetic test scenarios based on your agent's
  instructions and tool definitions. This automation allows you to start
  testing immediately by eliminating the need to manually author
  initial test cases.

- **Environment simulation**: Intercept specific tool calls to inject
  custom behaviors, mocked data, or simulated errors (such as HTTP 503
  errors or latency spikes). This simulation lets you validate
  agent resilience without impacting production backends.

- **Multi-turn evaluation**: Automatically evaluate entire conversation
  histories using multi-turn autoraters. These raters analyze intent
  extraction, dynamically generate rubrics, and provide objective
  validation verdicts to help ensure instruction adherence.

- **Prompt optimization**: Programmatically generate and validate refined
  system instructions by using prompt optimization. The optimization
  framework identifies points of failure and iteratively proposes
  targeted updates.

- **Environment-based evaluation
  ([Preview](https://cloud.google.com/products#product-launch-stages))** :
  Evaluate agents on multi-step stateful tasks (such as shell, file, skill,
  and coding tasks) inside isolated Harbor execution sandboxes in your project
  using deterministic verifier scripts and built-in or custom trajectory
  autoraters, including the `coding_quality_v1` metric for coding tasks. This
  approach lets you compare models and instruction changes with reproducible
  scores. Preview includes the `antigravity-cli` harness. For setup and usage
  steps, see [Evaluate agents in Harbor
  sandboxes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-harbor).

## Evaluate with AI coding assistants

If you use Gemini CLI or another AI coding assistant, you can install Agent
[skills](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/skill-registry.md.txt) that teach your
assistant the agent evaluation methodology described on this page. Each skill
provides the eval workflow, dataset schema, metric selection guidance, and
failure analysis steps directly in your coding session, so your assistant can
build, grade, and improve evaluations without leaving your editor.

Installation instructions follow each skill.

### Agents CLI eval skill

A CLI-driven workflow to evaluate and optimize ADK
agents using the `agents-cli eval` commands. This skill covers:

- Preparing eval datasets and synthesizing multi-turn scenarios with user simulation
- Running inference, grading traces, and analyzing failure clusters
- Iterating on prompts and tools with the eval-fix loop

To install, run the following command:

```bash
npx skills add https://github.com/google/agents-cli --skill google-agents-cli-eval
```

### Gemini platform Gen AI evaluation service flywheel skill

An SDK-driven playbook to evaluate and improve models and agents through the
Gemini platform Gen AI evaluation service, using the Gemini platform GenAI Evaluation SDK
(`client.evals.evaluate()`). This skill covers:

- Building eval datasets from session traces, DataFrames, or synthetic generation
- Selecting, configuring, and writing custom metrics with LLM-as-judge scoring
- Analyzing rubric verdicts and loss patterns to drive concrete improvements

To install, run the following command:

```bash
npx skills add https://github.com/google/skills --skill agent-platform-eval-flywheel
```

## What's next

- [Simulate agent behavior](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-simulated.md.txt)
- [Run evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-agents.md.txt)
- [Evaluate agents in Harbor sandboxes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-harbor.md.txt)
- [Manage evaluation metrics](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/manage-metrics.md.txt)
- [View evaluation results](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/view-results.md.txt)