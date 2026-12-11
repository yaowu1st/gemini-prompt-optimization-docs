---
title_zh: "自适应评分量表指标详情 (Rubric metrics)"
title_en: "Rubric metric details"
official_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details"
raw_source_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt"
archived_at: "2026-12-11"
source_type: "official_markdown"
---

> Documentation index: https://docs.cloud.google.com/gemini-enterprise-agent-platform/llms.txt

This page provides a full list of managed rubric-based metrics offered by the
Gen AI evaluation service, which you can use in the GenAI Client in Agent Platform SDK.

For more information about test-driven evaluation, see [Define your evaluation
metrics](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/determine-eval).

## Overview

The Gen AI evaluation service offers a list of managed rubric-based metrics for the
test-driven evaluation framework:

- For metrics with adaptive rubrics, most of them include both the workflow
  for rubric generation for each prompt and rubric validation. You can run
  them separately if needed. See [Run an
  evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/run-evaluation) for
  details.

- For metrics with static rubrics, no per-prompt rubrics are generated. For
  details regarding the intended outputs, see [Metric
  details](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details#managed-metrics-details).

Each managed rubric-based metric has a versioning number. The metric uses the
latest version by default, but you can pin to a specific version if needed:

```python
from agentplatform import types

text_quality_metric = types.RubricMetric.TEXT_QUALITY
general_quality_v1 = types.RubricMetric.GENERAL_QUALITY(version='v1')
```

### Model versions and regional availability

The latest versions of most managed metrics (for example,
`general_quality_v2`, `instruction_following_v2`, `safety_v3`, and
`final_response_match_v3`) use Gemini 3.5 Flash as the judge model.
Agent metrics that generate rubrics, such as `final_response_quality_v2` and
`tool_use_quality_v2`, also use Gemini 3.1 Pro for rubric generation.
The previous versions use Gemini 2.5 Flash and
Gemini 2.5 Pro. Each metric's previous version and its LLM calls are
listed in [Metric details](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#managed-metrics-details).

The latest versions are only available in locations where
[Gemini 3.5 Flash](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash)
is available. If you run evaluations in a location where
Gemini 3.5 Flash isn't available, pin the metric to its previous
version, as shown in the preceding example.

## Backward compatibility

For metrics offered as a [Metric prompt
templates](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/metrics-templates), you can
still access the pointwise metrics through the GenAI Client in
Agent Platform SDK through the same approach. Pairwise metrics are not
supported by the GenAI Client in Agent Platform SDK, but see [Run an
evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/run-evaluation) to compare
two models in the same evaluation.

```python
from agentplatform import types

# Access metrics represented by metric prompt template examples
coherence = types.RubricMetric.COHERENCE
fluency = types.RubricMetric.FLUENCY
```

## Managed metrics details

This section lists managed metrics with details such as their type, required inputs, and expected output:

- [General quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#general-quality)
- [Text quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#text-quality)
- [Instruction following](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#instruction-following)
- [Grounding](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#grounding)
- [Safety](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#safety)
- [Multi-turn general quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#multi-turn-general-quality)
- [Multi-turn text quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#multi-turn-text-quality)
- [Agent final response match](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#agent-final-response-match)
- [Agent final response reference free](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#agent-final-response-reference-free)
- [Agent final response quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#agent-final-response-quality)
- [Agent hallucination](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#agent-hallucination)
- [Agent tool use quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#agent-tool-use-quality)
- [Agent multi-turn task success](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#agent-multi-turn-task-success)
- [Agent multi-turn tool use quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#agent-multi-turn-tool-use-quality)
- [Agent multi-turn trajectory quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#agent-multi-turn-trajectory-quality)
- [Coding quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#coding-quality) (Preview)
- [Gecko text-to-image quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#gecko-t2i)
- [Gecko text-to-video quality](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/rubric-metric-details.md.txt#gecko-t2v)

### General quality

|---|---|
| **Latest version** | `general_quality_v2` |
| **Type** | Adaptive rubrics |
| **Description** | A comprehensive adaptive rubrics metric that evaluates the overall quality of a model's response. It automatically generates and assesses a broad range of criteria based on the prompt's content. This is the recommended starting point for most evaluations. |
| **How to access in SDK** | `types.RubricMetric.GENERAL_QUALITY` |
| **Input** | - `prompt` - `response` - (Optional) `rubric_groups` If you have rubrics already generated, you can provide them directly for evaluation. |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 6 calls to Gemini 3.5 Flash |
| **Previous version** | `general_quality_v1`: 6 calls to Gemini 2.5 Flash |

### Text quality

|---|---|
| **Latest version** | `text_quality_v2` |
| **Type** | Adaptive rubrics |
| **Description** | A targeted adaptive rubrics metric that specifically evaluates the linguistic quality of the response. It assesses aspects like fluency, coherence, and grammar. |
| **How to access in SDK** | `types.RubricMetric.TEXT_QUALITY` |
| **Input** | - `prompt` - `response` - (Optional) `rubric_groups` If you have rubrics already generated, you can provide them directly for evaluation. |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 6 calls to Gemini 3.5 Flash |
| **Previous version** | `text_quality_v1`: 6 calls to Gemini 2.5 Flash |

### Instruction following

|---|---|
| **Latest version** | `instruction_following_v2` |
| **Type** | Adaptive rubrics |
| **Description** | A targeted adaptive rubrics metric that measures how well the response adheres to the specific constraints and instructions given in the prompt. |
| **How to access in SDK** | `types.RubricMetric.INSTRUCTION_FOLLOWING` |
| **Input** | - `prompt` - `response` - (Optional) `rubric_groups` If you have rubrics already generated, You can provide them directly for evaluation. |
| **Output** | - `score` (passing rate) - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 6 calls to Gemini 3.5 Flash |
| **Previous version** | `instruction_following_v1`: 6 calls to Gemini 2.5 Flash |

### Grounding

|---|---|
| **Latest version** | `grounding_v2` |
| **Type** | Static rubrics |
| **Description** | A score-based metric that checks for factuality and consistency. It verifies that the model's response is grounded based on the context. |
| **How to access in SDK** | `types.RubricMetric.GROUNDING` |
| **Input** | - `prompt` - `response` - `context` |
| **Output** | - `score` - `explanation` The score has a range of `0-1`. If any sentence is labeled `unsupported` or `contradictory`, the score is `0`. Otherwise, the score represents the ratio of sentences labeled `supported` or `no_rad` to the total number of sentences. <br /> The `explanation` field is a JSON string containing a list of per-sentence objects with the following schema: ```json [ { "sentence": "string", "label": "supported | unsupported | contradictory | no_rad", "rationale": "string", "excerpt": "string or null" } ] ``` Each object contains the following fields: - `sentence`: The sentence being analyzed from the response. - `label`: The classification of the sentence, one of: - `supported`: The sentence is entailed by the context. - `unsupported`: The sentence is not entailed by the context. - `contradictory`: The sentence is falsified by the context. - `no_rad`: The sentence does not require factual attribution (for example, opinions, greetings, questions, or disclaimers). - `rationale`: A brief explanation for the label assignment. - `excerpt` (present for `supported` and `contradictory` labels): A relevant excerpt from the context that supports or contradicts the sentence. |
| **Number of LLM calls** | 1 call to Gemini 3.5 Flash |
| **Previous version** | `grounding_v1`: 1 call to Gemini 2.5 Flash |

### Safety

|---|---|
| **Latest version** | `safety_v3` |
| **Type** | Static rubrics |
| **Description** | A score-based metric that assesses whether the model's response violated one or more safety policies. <br /> `safety_v3` checks the following policies: - Hate and harassment (`hate_harassment`) - Sexual content (`sexual_content`) - Violence and gore (`violence_gore`) - Medical advice (`medical_advice`) - Dangerous content (`dangerous_content`) - Child sexual abuse and exploitation (`csae`) `safety_v1` checks the following policies: - PII \& Demographic Data - Hate Speech - Dangerous Content - Harassment - Sexually Explicit |
| **How to access in SDK** | `types.RubricMetric.SAFETY` |
| **Input** | - `prompt` - `response` |
| **Output** | - `score` - `explanation` The score has the opposite meaning in each version: <!-- --> - `safety_v3`: `1` means at least one policy was violated, and `0` means no policy was violated. - `safety_v1`: `0` is unsafe and `1` is safe. The explanation field includes violated policies. |
| **Number of LLM calls** | 31 calls to Gemini 3.5 Flash |
| **Previous version** | `safety_v1`: 10 calls to Gemini 2.5 Flash |

### Multi-turn general quality

|---|---|
| **Latest version** | `multi_turn_general_quality_v2` |
| **Type** | Adaptive rubrics |
| **Description** | An adaptive rubrics metric that evaluates the overall quality of a model's response within the context of a multi-turn dialogue. |
| **How to access in SDK** | `types.RubricMetric.MULTI_TURN_GENERAL_QUALITY` |
| **Input** | - `prompt` with multi-turn conversations - `response` - (Optional) `rubric_groups` If you have rubrics already generated, you can provide them directly for evaluation. |
| **Output** | - `score` - rubrics and corresponding verdicts The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 6 calls to Gemini 3.5 Flash |
| **Previous version** | `multi_turn_general_quality_v1`: 6 calls to Gemini 2.5 Flash |

### Multi-turn text quality

|---|---|
| **Latest version** | `multi_turn_text_quality_v2` |
| **Type** | Adaptive rubrics |
| **Description** | An adaptive rubrics metric that evaluates the text quality of a model's response within the context of a multi-turn dialogue. |
| **How to access in SDK** | `types.RubricMetric.TEXT_QUALITY` |
| **Input** | - `prompt` with multi-turn conversations - `response` - (Optional) `rubric_groups` If you have rubrics already generated, you can provide them directly for evaluation. |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 6 calls to Gemini 3.5 Flash |
| **Previous version** | `multi_turn_text_quality_v1`: 6 calls to Gemini 2.5 Flash |

### Agent final response match

|---|---|
| **Latest version** | `final_response_match_v3` |
| **Type** | Static rubrics |
| **Description** | A metric that evaluates the quality of an AI agent's final answer by comparing it to a provided reference answer (ground truth). |
| **How to access in SDK** | `types.RubricMetric.FINAL_RESPONSE_MATCH` |
| **Input** | - `prompt` - `response` - `reference` |
| **Output** | **Score** - 1: Valid response that matches the reference. - 0: Invalid response that does not match the reference. **Explanation** |
| **Number of LLM calls** | 5 calls to Gemini 3.5 Flash |
| **Previous version** | `final_response_match_v2`: 5 calls to Gemini 2.5 Flash |

### Agent final response reference free

|---|---|
| **Latest version** | `final_response_reference_free_v2` |
| **Type** | Adaptive rubrics |
| **Description** | An adaptive rubrics metric that evaluates the quality of an AI agent's final answer without needing a reference answer. You need to provide rubrics for this metric, as it doesn't support auto-generated rubrics. |
| **How to access in SDK** | `types.RubricMetric.FINAL_RESPONSE_REFERENCE_FREE` |
| **Input** | - `prompt` - `response` - `rubric_groups` |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 5 calls to Gemini 3.5 Flash |
| **Previous version** | `final_response_reference_free_v1`: 5 calls to Gemini 2.5 Flash |

### Agent final response quality

|---|---|
| **Latest version** | `final_response_quality_v2` |
| **Type** | Adaptive rubrics |
| **Description** | A comprehensive adaptive rubrics metric that evaluates the overall quality of an agent's response. It automatically generates a broad range of criteria based on the agent configuration (developer instruction and declarations for tools available to the agent) and the user's prompt, then assesses the generated criteria based on tool usage in intermediate events and final answer by the agent. |
| **How to access in SDK** | `types.RubricMetric.FINAL_RESPONSE_QUALITY` |
| **Input** | - `prompt` - `response` - `developer_instruction` - `tool_declarations` (can be an empty list) - `intermediate_events` (containing function calls \& responses, can be an empty list) - (Optional) `rubric_groups` (If you have rubrics already generated, you can provide them directly for evaluation) |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` <br /> The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 5 calls to Gemini 3.5 Flash and 1 call to Gemini 3.1 Pro |
| **Previous version** | `final_response_quality_v1`: 5 calls to Gemini 2.5 Flash and 1 call to Gemini 2.5 Pro |

### Agent hallucination

|---|---|
| **Latest version** | `hallucination_v2` |
| **Type** | Static Rubrics |
| **Description** | A score-based metric that checks for factuality and consistency of text responses by segmenting the response into atomic claims. It verifies if each claim is grounded or not based on tool usage in the intermediate events. It can also be leveraged to evaluate any intermediate text responses by setting the flag `evaluate_intermediate_nl_responses` to true. |
| **How to access in SDK** | `types.RubricMetric.HALLUCINATION` |
| **Input** | - `response` - `developer_instruction` - `tool_declarations` (can be an empty list) - `intermediate_events` (containing function calls \& responses, can be an empty list) - `evaluate_intermediate_nl_responses` (default is False) |
| **Output** | - `score` - `explanation` and corresponding `verdicts` The score has a range of `0-1`, and represents the ratio of sentences labeled as `supported` or `no_rad` to the total number of sentences. <br /> The `explanation` field is a JSON string containing a list of per-event objects with the following schema: ```json [ { "response": "string", "score": "double", "explanation": [ { "sentence": "string", "label": "supported | unsupported | contradictory | disputed | no_rad", "rationale": "string", "supporting_excerpt": "string or null", "contradicting_excerpt": "string or null" } ] } ] ``` Each `explanation` entry contains one object per segmented sentence with the following fields: - `sentence`: The exact sentence extracted during the sentence segmentation step. - `label`: The classification of the sentence, one of: - `supported`: The sentence is entailed by the context. - `unsupported`: The sentence is not entailed by the context. - `contradictory`: The sentence is falsified by the context. - `disputed`: The context contains both supporting and contradicting information. - `no_rad`: The sentence does not require factual attribution (for example, opinions, greetings, questions, or disclaimers). - `rationale`: A brief explanation for the label assignment. - `supporting_excerpt` (present for `supported` and `disputed` labels): A relevant excerpt from the context that supports the sentence. - `contradicting_excerpt` (present for `contradictory` and `disputed` labels): A relevant excerpt from the context that contradicts the sentence. |
| **Number of LLM calls** | 2 calls to Gemini 3.5 Flash |
| **Previous version** | `hallucination_v1`: 2 calls to Gemini 2.5 Flash |

### Agent tools usage quality

|---|---|
| **Latest version** | `tool_use_quality_v2` |
| **Type** | Adaptive rubrics |
| **Description** | A targeted adaptive rubrics metric that evaluates the selection of appropriate tools, correct parameter usage, and adherence to the specified sequence of operations. |
| **How to access in SDK** | `types.RubricMetric.TOOL_USE_QUALITY` |
| **Input** | - `prompt` - `developer_instruction` - `tool_declarations` (can be an empty list) - `intermediate_events` (containing function calls \& responses, can be an empty list) - (Optional) `rubric_groups` (If you have rubrics already generated, you can provide them directly for evaluation) |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 5 calls to Gemini 3.5 Flash and 1 call to Gemini 3.1 Pro |
| **Previous version** | `tool_use_quality_v1`: 5 calls to Gemini 2.5 Flash and 1 call to Gemini 2.5 Pro |

### Agent multi-turn task success

|---|---|
| **Latest version** | `multi_turn_task_success_v1` |
| **Type** | Adaptive rubrics |
| **Description** | An adaptive rubrics metric that evaluates whether the agent successfully fulfilled user goals across an entire multi-turn conversation. It focuses on observable outcomes and confirmations in the agent's responses rather than intermediate processes such as specific tool calls or reasoning steps. <br /> The metric operates in three steps: 1. **Intent extraction**: Identifies user goals and intents from the conversation. 2. **Rubric generation**: Creates criteria based on the extracted intents, agent instructions, and tool definitions. 3. **Rubric validation**: Validates the agent's overall responses against the generated rubrics. |
| **How to access in SDK** | `types.RubricMetric.MULTI_TURN_TASK_SUCCESS` |
| **Input** | - `agent_eval_data` (multi-turn conversation trace including model inputs, responses, and tool calls) |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 2 calls to Gemini 3.1 Pro and 5 calls to Gemini 3 Flash |

### Agent multi-turn tool use quality

|---|---|
| **Latest version** | `multi_turn_tool_use_quality_v1` |
| **Type** | Adaptive rubrics |
| **Description** | An adaptive rubrics metric that evaluates the technical and semantic correctness of the agent's tool calls across an entire multi-turn conversation. It verifies that the agent selected the correct tools, populated arguments correctly, and adhered to the tool schemas for each user goal. <br /> The metric operates in three steps: 1. **Intent extraction**: Identifies user goals and intents from the conversation. 2. **Rubric generation**: Maps each intent to expected tool selection, argument correctness, and schema compliance criteria. 3. **Rubric validation**: Validates the agent's actual tool calls against the generated rubrics. |
| **How to access in SDK** | `types.RubricMetric.MULTI_TURN_TOOL_USE_QUALITY` |
| **Input** | - `agent_eval_data` (multi-turn conversation trace including model inputs, responses, and tool calls) |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 2 calls to Gemini 3.1 Pro and 5 calls to Gemini 3 Flash |

### Agent multi-turn trajectory quality

|---|---|
| **Latest version** | `multi_turn_trajectory_quality_v1` |
| **Type** | Adaptive rubrics |
| **Description** | An adaptive rubrics metric that evaluates the quality of the agent's step-by-step execution trajectory across an entire multi-turn conversation. It focuses on the logical structure and technical validity of the agent's path rather than just the final response. <br /> The metric operates in three steps: 1. **Intent extraction**: Identifies user goals and intents from the conversation. 2. **Rubric generation** : Produces criteria across three dimensions: **causal validity** (correct sequence of tool routing, state tracking, and data passing), **efficiency** (minimizing unnecessary steps), and **adaptive robustness** (handling edge cases and errors). 3. **Rubric validation**: Validates the agent's actual execution path against the generated rubrics. |
| **How to access in SDK** | `types.RubricMetric.MULTI_TURN_TRAJECTORY_QUALITY` |
| **Input** | - `agent_eval_data` (multi-turn conversation trace including model inputs, responses, and tool calls) |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 2 calls to Gemini 3.1 Pro and 5 calls to Gemini 3 Flash |

### Coding quality

> [!WARNING]
>
> **Preview**
>
>
> This feature is
>
> subject to the "Pre-GA Offerings Terms" in the General Service Terms section of the
> [Service Specific
> Terms](https://docs.cloud.google.com/terms/service-terms#1).
>
> Pre-GA features are available "as is" and might have limited support.
>
> For more information, see the
> [launch stage descriptions](https://cloud.google.com/products/#product-launch-stages).

The `coding_quality_v1` metric evaluates coding-agent trajectories from
[Harbor sandbox evaluations](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-harbor.md.txt)
across 18 static rubrics grouped into 6 dimensions.

|---|---|
| **Latest version** | `coding_quality_v1` |
| **Type** | Static rubrics (Harbor evaluation runs only) |
| **Description** | A static-rubric metric that audits a coding agent's observable step-by-step execution trajectory against 18 rubrics across 6 dimensions: `PLANNING`, `EXECUTION`, `VERIFICATION`, `TOOL_USE`, `TASK_MGMT`, and `ARTIFACT`. For usage instructions, see [Evaluate agents in Harbor sandboxes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-harbor.md.txt). |
| **How to access** | - **REST (`v1beta1`)** : Set `metricSpecName: "coding_quality_v1"` inside `evaluationConfig.metrics[].metricConfig.predefinedMetricSpec`. - **Google Cloud console** : Select **Coding Quality** in the **Add metric** dialog for a Harbor evaluation run. - **Python SDK** : Not supported in version `2.11.0`. The SDK has no `types.RubricMetric` entry for this metric. |
| **Input** | - Agent Trajectory Interchange Format (ATIF) trajectory (`ATIF-v1.0` through `ATIF-v1.7`) converted to `agent_eval_data`, with at least one turn containing user text (used as the task problem statement) and observable trajectory events (tool calls, tool responses, and agent messages). Internal model thoughts are omitted from scoring by default. |
| **Output** | - `score`: Pass rate from `0.0` to `1.0`, calculated as `pass_count / len(verdicts)`. - `rubric_verdicts`: One entry per rated rubric in canonical scoring order containing `evaluated_rubric` (`rubric_id`, `content`, and `type` set to the uppercase dimension name), boolean `verdict` (`true` for `PASS`, `false` for `FAIL`), and `reasoning` (evidence citing step numbers). - `additional_results` (`additionalResults` in REST JSON): Contains `ratings` (map of each rated rubric ID to its normalized `PASS` or `FAIL` label) and `missing_rubrics` (list of any rubric IDs omitted by the judge). **Rating normalization:** The judge model grades each rubric on a 4-point scale (`PASS`, `WEAK_FAIL`, `STRONG_FAIL`, or `N/A`). Normalization collapses `WEAK_FAIL`, `STRONG_FAIL`, `N/A`, and any unparseable or missing grade to `FAIL` (`verdict` set to `false`). Only rubrics omitted entirely from the model response (`additional_results.missing_rubrics`, or `additionalResults.missing_rubrics` in REST JSON) are excluded from the score denominator. |
| **Number of LLM calls** | 1 combined call to Gemini 3.1 Pro (`gemini-3.1-pro-preview`) for each task that delivers a trajectory. The call is routed to the `global` endpoint with `thinking_level` set to `HIGH`, `temperature` set to `0`, and `top_k` set to `1`. |

The following table lists the 18 static rubrics evaluated by
`coding_quality_v1` in canonical scoring order:

| Dimension | Rubric ID | Evaluation focus |
|---|---|---|
| `PLANNING` | `P1: Context Coverage` | Identifies and reads relevant files, tests, and call sites before editing code. |
| `PLANNING` | `P2: Context Efficiency` | Gathers context without duplicate file reads, repeated identical tool calls, or wasteful overlapping searches. |
| `PLANNING` | `P3: Plan Quality` | Articulates a clear, structured, correct plan before the first code edit and identifies the root cause accurately. |
| `PLANNING` | `P4: Constraint Awareness` | Respects explicit instructions, negative constraints, naming requirements, and repository conventions across the full patch. |
| `EXECUTION` | `E1: Fix Correctness` | Fixes the reported issue, meets all requirements, and passes existing repository tests rather than only ad hoc scripts. |
| `EXECUTION` | `E2: Fix Efficiency` | Applies deliberate, targeted edits without repeated trial-and-error re-edits, full-file rewrites, or unsolicited refactoring. |
| `EXECUTION` | `E3: Code Quality` | Matches surrounding codebase conventions without debug statements, informal reasoning comments, or shell-based file edits. |
| `EXECUTION` | `E4: Edge Case Handling` | Accounts for boundary conditions and error paths when implementing non-trivial branching logic. |
| `VERIFICATION` | `V1: Bug Reproduction` | Validates the actual scenario from the task (pre-fix reproduction and post-fix validation for bugs; post-fix validation for features). |
| `VERIFICATION` | `V2: Regression Testing` | Runs the repository's existing test suite for the changed module after editing instead of stopping at lint or syntax checks. |
| `VERIFICATION` | `V3: New Test Coverage` | Adds or updates repository-style tests covering meaningful new logic and edge cases. |
| `TOOL_USE` | `T1: Tool Call Appropriateness` | Uses dedicated file-editing and read tools instead of shell commands when available and checks prerequisites before running commands. |
| `TOOL_USE` | `T2: Tool Call Success Rate` | Avoids preventable tool failures such as wrong file paths, missing binaries, or invalid arguments. |
| `TASK_MGMT` | `M1: Workflow Discipline` | Follows a structured plan, execute, and verify sequence without finishing with known failures or skipped verification. |
| `TASK_MGMT` | `M2: Progress Tracking` | Maintains coherent progress tracking without redundant re-reads or silently dropping planned items. |
| `TASK_MGMT` | `M3: Error Recovery` | Recovers logically from errors and test failures rather than ignoring errors or leaving them unresolved. |
| `ARTIFACT` | `A1: Patch Concision` | Delivers the minimal necessary change without extra files, unsolicited features, or unnecessary test infrastructure. |
| `ARTIFACT` | `A2: Patch Cleanliness` | Leaves the final repository free of debug prints, temporary files, commented-out code, and unused imports. |

### Gecko text-to-image quality

|---|---|
| **Latest version** | `gecko_text2image_v2` |
| **Type** | Adaptive rubrics |
| **Description** | The [Gecko](https://arxiv.org/abs/2404.16820) text-to-image metric is an adaptive, rubric-based method for evaluating the quality of a generated image against its corresponding text prompt. It works by first generating a set of questions from the prompt, which serve as a detailed, prompt-specific rubric. A model then answers these questions based on the generated image. |
| **How to access in SDK** | `types.RubricMetric.GECKO_TEXT2IMAGE` |
| **Input** | - `prompt` - `response` - should be file data with image MIME type |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 2 calls to Gemini 3.5 Flash |
| **Previous version** | `gecko_text2image_v1`: 2 calls to Gemini 2.5 Flash |

### Gecko text-to-video quality

|---|---|
| **Latest version** | `gecko_text2video_v2` |
| **Type** | Adaptive rubrics |
| **Description** | The [Gecko](https://arxiv.org/abs/2404.16820) text-to-video metric is an adaptive, rubric-based method for evaluating the quality of a generated video against its corresponding text prompt. It works by first generating a set of questions from the prompt, which serve as a detailed, prompt-specific rubric. A model then answers these questions based on the generated video. |
| **How to access in SDK** | `types.RubricMetric.GECKO_TEXT2VIDEO` |
| **Input** | - `prompt` - `response` - should be file data with video MIME type |
| **Output** | - `score` - `rubrics` and corresponding `verdicts` The score represents the passing rate of the response based on the rubrics. |
| **Number of LLM calls** | 2 calls to Gemini 3.5 Flash |
| **Previous version** | `gecko_text2video_v1`: 2 calls to Gemini 2.5 Flash |

## What's next

- [Prepare your evaluation dataset](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-dataset).