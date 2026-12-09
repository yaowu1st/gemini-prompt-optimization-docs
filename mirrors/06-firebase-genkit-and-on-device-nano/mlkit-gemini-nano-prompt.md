---
title_zh: "ML Kit Android 端侧 Gemini Nano 自定义提示词指南"
title_en: "ML Kit GenAI Prompt API (Gemini Nano)"
official_url: "https://developers.google.com/ml-kit/genai/prompt/android"
raw_source_url: "https://developers.google.com/ml-kit/genai/prompt/android.md.txt"
archived_at: "2026-12-09"
source_type: "official_markdown"
---

[Video](https://www.youtube.com/watch?v=PoqJh_60Wrw)

![](https://developers.google.com/static/ml-kit/images/genai/card-prompt-description.svg)

With ML Kit's direct model access (`com.google.mlkit:genai-prompt`), you can
send custom natural language requests on-device to the [Gemini Nano](https://deepmind.google/models/gemini/)
foundation model through the `GenerativeModel` class. Direct model access
accepts text or multimodal (image and text) inputs, supports client-managed
multi-turn conversations (`List<Content>` with `USER` and `MODEL` roles), and
emits text output or typed structured output.

> [!NOTE]
> **GA and Experimental capabilities:** Core direct model access in `com.google.mlkit:genai-prompt` is Generally Available (GA), including text and multimodal prompts, streaming, [system instructions](https://developers.google.com/ml-kit/genai/prompt/android/system-instructions.md.txt), [thinking mode](https://developers.google.com/ml-kit/genai/prompt/android/thinking-mode.md.txt), token counting, and [model selection](https://developers.google.com/ml-kit/genai/prompt/android/select-model.md.txt). [Prefix and session caching](https://developers.google.com/ml-kit/genai/prompt/android/prefix-caching.md.txt) (including `sessionId`), [structured output](https://developers.google.com/ml-kit/genai/prompt/android/structured-output.md.txt), and [function calling](https://developers.google.com/ml-kit/genai/prompt/android/function-calling.md.txt) remain Experimental and require opting in with `@OptIn(ExperimentalGenAiApi::class)`.

You can use direct model access for a variety of use cases, including the
following:

|---|---|
| **Use case** | **Example** |
| Image understanding | Analyzing photos for classification, such as "pets", "food", or "travel". |
| Short translations | Translating short messages between a delivery driver and customer. |
| Guided summarization | Summarizing reviews of a restaurant based on a user's specific interest. |
| Entity extraction | Extracting important details about an upcoming event from an email thread. |
| Content generation inspiration | Suggesting prompts for a journal entry. |
| Intelligent document scanning | Extracting and categorizing items from a receipt image. > [!NOTE] > **Note:** For best results, consider using the [ML Kit Text Recognition API](https://developers.google.com/ml-kit/vision/text-recognition/v2.md.txt) to first extract text from an image. Then, use direct model access to further process the text with the context from the original image. |
| Text classification | Classifying customer reviews into a positive, neutral, or negative category. |

> [!NOTE]
> **Managed sessions and automated tool loops:** The `GenerateContentRequest` class supports client-managed multi-turn conversations using a `List<Content>` object (`USER` and `MODEL` roles), with optional experimental `sessionId` caching (`@OptIn(ExperimentalGenAiApi::class)`). If you want ML Kit to automate in-memory multi-turn session history and multi-step tool execution on top of the `GenerativeModel` class, see [Agentic workflows](https://developers.google.com/ml-kit/genai/agent/android.md.txt) (using the `AgentRunner` class).

## Direct model access versus task-specific APIs

Alongside direct access to the Gemini Nano foundation model for custom prompts,
ML Kit provides pre-configured APIs for dedicated speech, image, and text tasks:
[Speech Recognition](https://developers.google.com/ml-kit/genai/speech-recognition/android.md.txt), [Image Description](https://developers.google.com/ml-kit/genai/image-description/android.md.txt), [Summarization](https://developers.google.com/ml-kit/genai/summarization/android.md.txt),
[Proofreading](https://developers.google.com/ml-kit/genai/proofreading/android.md.txt), [Rewriting](https://developers.google.com/ml-kit/genai/rewriting/android.md.txt), and more. The text and image task APIs use
task-specific feature types and fine-tuned LoRA adapters on top of the shared
base model. The following table outlines the benefits of each approach:

|---|---|---|
| **Consideration** | **Direct model access (`GenerativeModel`)** | **Text and image task APIs** |
| Integration effort | High. Requires more effort to implement, due to prompt engineering and quality assurance. | Low. Requires less effort, as these APIs use task-specific feature types and fine-tuned LoRA adapters on top of the base model. No need to work directly with the LLM. |
| Flexibility | More flexibility, as you can custom engineer prompts, manage multi-turn context, enforce typed structured schemas, or build higher-level [agentic workflows](https://developers.google.com/ml-kit/genai/agent/android.md.txt) (`AgentRunner`) on top of `GenerativeModel`. | Less flexibility. Each task-specific API has fixed LoRA fine-tuning and a built-in prompt that has the following characteristics: - Image description is generic and short. - Summarizations can only be in 1-3 bullet points. - Rewriting supports only predefined styles. |

As a general rule, use direct model access when you need more customization and
flexibility, and use the task-specific APIs for standard tasks that don't
require custom logic.

<br />

## Sample code

- [ML Kit GenAI Samples](https://github.com/googlesamples/mlkit/tree/master/android/genai)