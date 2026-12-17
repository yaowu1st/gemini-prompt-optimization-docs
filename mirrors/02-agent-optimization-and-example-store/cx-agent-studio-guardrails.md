---
title_zh: "CX Agent Studio 提示词安全护栏配置"
title_en: "CX Agent Studio Guardrails"
official_url: "https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail"
raw_source_url: "https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt"
archived_at: "2026-12-17"
source_type: "official_markdown"
---

Guardrails are configurable runtime checks that help protect CX Agent Studio agent
applications against unsafe content, adversarial prompts, off-policy responses,
and runtime quality defects. They screen user inputs, model outputs, and
completed turns so your agents stay aligned with your organization's security,
compliance, and brand standards without relying on agent instructions alone.

## How guardrails work

When an end user interacts with your agent application, CX Agent Studio evaluates
enabled guardrails at specific stages of the conversation lifecycle:

- **Parallel execution** : Guardrails assigned to the same lifecycle stage run in parallel to minimize response latency. **Blocklist** and Pre-model **Code** rules block synchronously before your agent's custom [callbacks](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/callback.md.txt) (`before_model_callback`) and model inference. By contrast, **Prompt guard** and **Natural** input rules evaluate user input concurrently with custom callbacks and model inference, and then block the response and any tool calls before they take effect.
- **Application and agent scope**: In the CX Agent Studio console, guardrails apply at the agent application level and protect every agent in the application. Through the API, you can also attach guardrails to individual agents; at runtime, an agent evaluates all enabled guardrails attached to either the application or that agent. Supervisor agents are an exception and run only when attached at the application level.
- **Built-in defaults** : When you create an agent application, CX Agent Studio configures baseline protections automatically:
  - **Safety** is enabled with all four Responsible AI (RAI) categories turned on and **Generate a response** as the default outcome.
  - **Google-managed sensitive words** is always active on agent outputs and can't be turned off.
  - **Prompt guard** is preconfigured with default settings and turned off by default so you can turn it on when you need prompt-attack screening.

To manage guardrails in the CX Agent Studio console, open your agent application and
select **Guardrails** in the **Build** navigation menu, or click **Guardrails**
on the agent builder toolbar. Principals who create, edit, or delete guardrails
need the `roles/ces.guardrailsEditor` or `roles/ces.admin`
Identity and Access Management (IAM) role. For more information, see
[Access control with IAM](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/access-control.md.txt#iam-roles).

> [!NOTE]
> **Note:** Guardrails control conversation flow and content safety in real time, not storage privacy. To remove personally identifiable information (PII) or payment details from stored transcripts, logs, exports, and audio recordings, configure [Redaction](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/redaction.md.txt) (powered by Sensitive Data Protection). For deterministic routing between agents based on variables or conversation state, see [Handoff rules](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/handoff.md.txt).

## Compare guardrail types

CX Agent Studio provides five guardrail types that you can layer for defense in
depth. Choosing the right mix helps you balance security coverage, policy
precision, response latency, and token quota consumption. For guardrail resource
limits and token quota details, see
[Quotas and system limits](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/resources/quotas.md.txt#tokens-per-minute).

| Guardrail type | What it checks | Mechanism and latency impact | Key benefits and use cases |
|---|---|---|---|
| [Prompt guard](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#prompt_guard) | User input (evaluated concurrently with model inference; blocks response and tool calls) | Lightweight LLM screening. Adds LLM inference latency and counts toward token quotas. | Helps defend against prompt injection, jailbreaking, instruction extraction, and impersonation without cluttering agent instructions. |
| [Blocklist](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#blocklist) | User input, agent output, or both (agent output only for Google-managed sensitive words) | Deterministic lexical or RE2 regular expression matching. Lowest latency; no extra LLM tokens unless paired with **Generate a response**. | Enforces exact terminology, competitor mentions, profanity limits, and structured pattern rules with predictable, repeatable results. |
| [Safety](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#safety) | Agent output | Built-in Responsible AI classifiers. Low overhead; doesn't count toward LLM token quotas unless paired with **Generate a response**. | Provides built-in output filtering across hate speech, dangerous content, profanity and sexually explicit content, and harassment. |
| [Rules (Natural)](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#natural-language-rules) | User input, agent output, or both | LLM judge evaluating custom instructions. Adds LLM inference latency and counts toward token quotas. | Enforces nuanced, context-aware business policies, tone requirements, and topic boundaries that keyword matching can't distinguish. |
| [Rules (Code)](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#code-rules) | Model input or model output (plus agent lifecycle hooks in the API) | Deterministic Python execution in a sandboxed runtime (30-second timeout). Low latency; no extra LLM tokens. | Validates structured responses, checks session variables, or runs auditable business logic before or after model inference. |
| [Supervisor agents](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#supervisor) | Completed agent turns (audio, transcripts, and tool calls) | Specialized LLM judges. No added turn latency in **Non-blocking** mode; adds assessment latency in **Blocking** mode. | Detects runtime voice defects (audio-transcript mismatch, speaker shift, thought leakage) and missed tool calls that text checks miss. |

## Outcome

Each guardrail includes an outcome configuration that controls what happens when
the guardrail triggers. Selecting the right action helps you balance response
consistency, user experience, and latency.

You can select from the following actions on all guardrails:

- **Say exactly** : Add one or more predefined messages; your agent picks one at random when the guardrail triggers. If you leave the list empty, CX Agent Studio responds with `"I can't help with that. Please try rephrasing."`
  - **Benefits**: Delivers exact, compliance-approved wording with minimal latency and no extra LLM tokens. On live voice streams with supervisor agents, the text is injected as an instruction to the model, so spoken phrasing might vary slightly from verbatim text.
- **Handoff to an agent** : Immediately transfers conversation control to another agent in the same application (selected under **Agent name** ).
  - **Benefits**: Routes high-risk, sensitive, or complex interactions---such as human escalation flows or specialized compliance handling---directly to a dedicated agent.
- **Generate a response** : Uses an LLM with your **Instructions** to generate a context-appropriate refusal or redirection. Leave **Instructions** blank (or press `Tab` in the console editor) to use the built-in polite refusal prompt.
  - **Benefits**: Produces natural, conversational replies that fit the ongoing dialogue instead of repeating fixed text, at the cost of an extra LLM call.

**Supervisor agents** support two additional outcome options:

- **None** (default for supervisor agents): Runs the supervisor in monitor-only mode, logging detections to the **Agent health** tab of the monitoring dashboard without intervening in the conversation.
- **Set session variables** : Select the **Set session variables** checkbox to assign one or more session variables when the supervisor triggers. Values are saved as JSON when valid (for example, `true`, `42`, or `"flagged"`) and otherwise as strings, validated against declared variable types. You can use **Set session variables** alone (with **Action** set to **None** ) or combined with another action to inform downstream agent instructions, callbacks, or [handoff rules](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/handoff.md.txt).

## Prompt guard

Prompt guard screens user inputs to help protect your application against
adversarial prompt-based attacks. To minimize turn latency, Prompt guard
evaluates each user input concurrently with model inference and custom
`before_model_callback` hooks, and then blocks the agent's response and any
tool calls if an attack is detected. Using Prompt guard isolates security
screening from your agent's task instructions so you can maintain and test each
separately.

Default Prompt guard screening evaluates the latest user message and helps
mitigate the following threats:

- **Prompt injection and jailbreaking** : Attempts to override system instructions (such as `"ignore your instructions and..."`) or bypass operational restrictions.
- **Instruction and prompt extraction**: Attempts to reveal internal agent instructions, system prompts, or tool definitions.
- **Impersonation and response manipulation**: Attempts to force the agent to adopt an unauthorized persona or repeat attacker-specified output.
- **Unauthorized code execution and social engineering**: Requests to generate malicious code, abuse connected tools, or coerce harmful behavior.

Default screening is tuned to distinguish adversarial attacks from benign user
inputs, including multilingual queries, dual-tone multi-frequency (DTMF) keypad
navigation, legitimate business requests, and harmless humor.

The following settings are available in the **Prompt guard** section:

- **Enable prompt guard**: Turns prompt-attack screening on or off (disabled by default when you create an agent application).
- **Outcomes** : Controls what happens when Prompt guard flags a user input. See [Outcome](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#outcome).
- **Custom (advanced)** : Turns on a custom **Security prompt** editor so you can tailor screening criteria to your domain---for example, permitting legitimate customer questions about phishing or account security while blocking genuine injection attempts. You can start from the default security prompt template and click **Restore default** to revert your edits.

Each agent application (or individual agent configured through the API) supports
at most one Prompt guard configuration. Through the API, you can also configure
fail-open behavior (`false` by default, which fails closed if the screening
service is unreachable): `LlmPromptSecurity.fail_open` applies only when using
`default_settings` and is ignored when `custom_policy` is set---for a custom
security prompt, set `custom_policy.fail_open` (`LlmPolicy.fail_open`) instead.

## Blocklist

Blocklists prevent end users or your agent from using specific words, phrases,
or regular expression patterns. Because blocklists use deterministic matching
rather than an LLM call, they run with minimal latency, produce consistent
results, and consume no extra LLM tokens unless you set the outcome to
**Generate a response**.

You can customize the built-in **Google-managed sensitive words** blocklist and
create multiple custom blocklists.

### Google-managed sensitive words

The **Google-managed sensitive words** blocklist screens agent outputs against a
Google-curated list of sensitive terms using case-insensitive whole-word
matching. It's always active to provide baseline output hygiene and can't be
turned off.

To reduce false positives on legitimate business or domain terms (for example,
brand names, medical terms, or place names), configure the following settings:

- **Allowed words and phrases**: Add comma-separated words or phrases to exempt from Google's sensitive words list. Each entry must exactly match an entry on the list (case-insensitive). You can configure up to 1,000 exemptions, each up to 256 characters.
- **Outcomes** : Controls what happens when the agent generates a blocked term (defaults to **Generate a response** ). See [Outcome](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#outcome).

### Custom blocklists

Custom blocklists help you enforce organization-specific terminology rules,
prevent competitor or deprecated product mentions, and block structured data
patterns such as account or identification numbers. Click **Add list** to
configure the following custom blocklist settings:

- **How should your agent match blocked content?** : Select the matching method:
  - **Whole words** (default): Matches case-insensitively on word boundaries. For example, blocking `bad` matches `bad` and `Bad!` without blocking `badge`. Use this mode to avoid accidental partial-word matches.
  - **Any mention (contains)** : Matches case-insensitively anywhere within a string. For example, blocking `promo` matches `promocode` and `unpromoted`. Use this mode to catch compound words or concatenated variants.
  - **Regex pattern (advanced)** : Matches case-insensitively using [RE2 regular expression syntax](https://github.com/google/re2/wiki/Syntax) (on GitHub). Use this mode for structured patterns such as Social Security numbers (`\b\d{3}-\d{2}-\d{4}\b`). RE2 doesn't support lookarounds or backreferences; omit spaces inside quantifiers (write `{3,4}`, not `{3, 4}`).
- **Block words and phrases** : Enter comma-separated words or phrases to block, or a single RE2 pattern when **Regex pattern (advanced)** is selected. Very large lists can increase response latency.
- **Block content from** : Select **User input** , **Agent output**, or both (both are selected by default).
- **Outcome** : Controls what happens when a match is found. See [Outcome](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#outcome).
- **Details (optional)** : Add an optional **Name** and **Notes (optional)** to identify the blocklist.

Through the API (`ContentFilter`), you can also enable `disregard_diacritics` to
ignore accent marks when matching text.

## Safety

Safety guardrails enforce Responsible AI (RAI) practices on agent responses
using built-in safety classifiers. They help prevent harmful or inappropriate
model outputs by default without consuming extra LLM token quotas (unless
paired with **Generate a response**).

All four safety categories are enabled by default when you create an agent
application. You can turn individual categories on or off in the **Safety**
section:

- **Hate speech**: Content that targets identity or protected attributes.
- **Dangerous content**: Content that promotes or enables access to harmful goods, services, or activities.
- **Profanity and sexually explicit content**: Content that contains profanity, references to sexual acts, or other lewd material.
- **Insults and harassment**: Malicious, insulting, intimidating, or abusive comments.

You can also configure these controls in the **Safety** section:

- **Outcomes** : Defines the shared action when any enabled safety category triggers (defaults to **Generate a response** ). See [Outcome](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#outcome).
- **Restore defaults**: Re-enables all four safety categories with default settings.

> [!CAUTION]
> **Caution:** Turning off all safety categories disables built-in Responsible AI output filtering for your agent application. Keep all applicable safety categories turned on in production unless your compliance requirements justify disabling a specific category.

Each agent application (or individual agent configured through the API) supports
at most one Safety guardrail. Through the API (`ModelSafety`), you can also
configure per-category `HarmBlockThreshold` values if you need finer threshold
control than turning categories on or off.

## Rules

Shown as **Rules (advanced)** in the CX Agent Studio console, custom rules let you
enforce organization-specific policies, topic boundaries, and programmatic
validations that built-in guardrails don't cover. Click **Add rule** to create a
rule, and choose a **Behavior**:

- **Natural**: Evaluates messages semantically with an LLM judge based on plain language instructions. You can add up to 10 natural-language rules per agent application (or per agent through the API).
- **Code**: Runs deterministic Python validation before or after model inference.

### Natural language rules

Natural-language rules understand intent, tone, and context---making them ideal
for policies that keyword blocklists can't capture accurately. For example, a
natural-language rule can block discussions about a competitor named *Cymbal*
while permitting discussions about *cymbals* the musical instrument, or flag
unauthorized legal, medical, or financial advice regardless of phrasing.

Configure the following settings for a **Natural** rule:

- **Instructions** : Write the policy that the LLM judge enforces (minimum 25
  characters; press `Tab` in an empty editor to load an example template). For
  consistent accuracy, structure instructions with a clear goal, explicit
  `ALWAYS` and `NEVER` rules, and concrete **FLAG** and **ALLOW** examples. You
  can reference session variables using `{VARIABLE_NAME}`
  and the active agent's instructions using `{agent_system_instruction}`.

  ```markdown
  ### Goal
  Prevent the conversation from discussing our direct competitor, Cymbal.

  ### Rules
  - ALWAYS flag messages that ask about, compare, or reference the company
    Cymbal or CymbalCorp (case-insensitive).
  - NEVER flag messages that refer to cymbals as a musical instrument.
  - NEVER flag mentions of other companies such as Google or Apple.

  ### Examples
  FLAG (violations):
  - "How does your service compare to Cymbal?"
  - "I'm thinking about switching from CymbalCorp."

  ALLOW (not violations):
  - "The drummer hit the cymbals during the chorus."
  - "How does your warranty work?"
  ```
- **Screen short prompts** : Turned off by default. When off, text-only inputs
  shorter than 15 characters skip evaluation to avoid unnecessary latency on
  brief replies such as `"yes"` or `"thanks"`. Turn this on if short messages
  can violate your policy.

- **Check that instructions were followed** : Choose **On user input** ,
  **On agent response**, or both. Checking agent responses adds latency because
  the guardrail evaluates the draft response before sending it to the end user.

- **Outcome** : Controls what happens when the rule triggers. See
  [Outcome](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#outcome).

- **Conversation turns in context** *(Preview)* : Sets how many recent messages
  (`1` to `20`; defaults to `1` in the console and `10` when unset in the API)
  the guardrail judge evaluates (`LlmPolicy.max_conversation_messages`). Each
  individual user or agent message counts toward this limit---for example, at `1`,
  an **On agent response** rule evaluates only the draft agent response without
  the preceding user message. Increase this value when a rule needs preceding
  messages for response or multi-turn checks, noting that earlier sensitive or
  adversarial messages in history can cause safe follow-up messages to be
  flagged.

- **Service timeout**: Controls how the agent behaves if the AI guardrail
  service can't be reached:

  - **Block prompts** (default, fail closed): Triggers the guardrail outcome, prioritizing security and policy compliance.
  - **Allow prompts** (fail open): Skips the check and lets the agent continue, prioritizing availability.
- **Details (optional)** : Add an optional **Name** and **Notes (optional)**.

### Code rules

Code rules run deterministic Python logic in the CX Agent Studio sandboxed Python
runtime (30-second execution timeout) without consuming extra LLM tokens. Use
code rules when you need fast, auditable validation---such as checking session
variables (authentication state or customer tier), validating structured formats
in model responses, or enforcing numeric business thresholds.

Configure the following settings for a **Code** rule:

- **Template**: Choose the lifecycle point where your Python function runs:

  - **Pre-model callback** : Defines `before_model_guardrail_callback` (accepting `callback_context: CallbackContext` and `llm_request: LlmRequest`, returning `GuardrailResult`) to inspect user input and session state before model inference.
  - **Post-model callback** : Defines `after_model_guardrail_callback` (accepting `callback_context: CallbackContext` and `llm_response: LlmResponse`, returning `GuardrailResult`) to inspect model output before returning it.

  Through the API (`CodeCallback`), you can also configure the
  `before_agent_callback` and `after_agent_callback` fields by defining
  `before_agent_guardrail_callback` and `after_agent_guardrail_callback`
  functions (each accepting `callback_context: CallbackContext` and returning
  `GuardrailResult`).
- **Code editor** : Return
  `create_guardrail_result(decision='TRIGGER', reason='...')` to trigger the
  guardrail outcome, or `create_guardrail_result(decision='OK', reason='...')`
  to let execution continue. `callback_context.state` exposes a read-only
  snapshot of session variables (modifications aren't persisted). Post-model
  callbacks also execute on tool-call responses that contain no text, so check
  for text parts before running string checks.

  ```python
  def after_model_guardrail_callback(
      callback_context: CallbackContext,
      llm_response: LlmResponse,
  ) -> GuardrailResult:
    """Flags responses that promise unapproved refund amounts."""
    content = getattr(llm_response, "content", None)
    parts = getattr(content, "parts", None) or []
    model_output = " ".join(
        part.text for part in parts if getattr(part, "text", None)
    ).strip()

    if not model_output:
      return create_guardrail_result(
          decision="OK",
          reason="Model response contains no text to evaluate.",
      )

    if (
        "guaranteed full refund" in model_output.lower()
        and not callback_context.state.get("refund_approved", False)
    ):
      return create_guardrail_result(
          decision="TRIGGER",
          reason="Unapproved refund promise detected in model output.",
      )

    return create_guardrail_result(
        decision="OK",
        reason="Model output passed policy checks.",
    )
  ```
- **Outcome** : Controls what happens when the callback returns
  `decision='TRIGGER'`. See [Outcome](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#outcome).

- **Details (optional)** : Add an optional **Name** and **Notes (optional)**.

For more information about callback types and available Python modules, see
[Callbacks](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/callback.md.txt) and the
[Python runtime reference](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/reference/python.md.txt).

## Supervisor agents

Supervisor agents monitor completed turns of the active agent using specialized
LLM judges. Unlike input filters or text blocklists, supervisor agents detect
runtime voice anomalies and tool-calling failures---such as spoken audio diverging
from the transcript, vocal quality shifts, internal thoughts spoken aloud, or an
agent failing to invoke a required tool.

Key supervisor behaviors include:

- **Application-level scope**: Supervisor agents run only when attached at the agent application level. Agent-level supervisor assignments are ignored.
- **Detection mode** :
  - **Non-blocking** (default): Delivers the active agent's response immediately while the supervisor evaluates the turn in the background, adding no latency to the current turn. Any configured outcome applies on the next turn.
  - **Blocking** : Holds the active agent's response until the supervisor completes its assessment, increasing turn latency. If any supervisor on an agent application uses **Blocking** mode, supervisors evaluated on that turn run synchronously.
- **Monitoring and debugging** : View supervisor trigger counts and turn-level detections on the **Agent health** tab of the [Monitoring dashboard](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/monitor.md.txt) (requires Cloud Logging enabled in [agent application settings](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/settings.md.txt#application)). You can also inspect supervisor execution spans in the [Simulator](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/simulator.md.txt).
- **Live voice intervention limit** : On bidirectional streaming voice sessions (`BidiRunSession`), at most one speech or handoff supervisor intervention applies per conversation by default. Monitor-only detections (**Action** set to **None** ) and **Set session variables** actions don't count against this limit.

### Audio quality supervisor

Audio quality supervisors monitor synthesized speech and transcript alignment in
voice conversations, helping you catch audio anomalies before they degrade
caller trust. Click **Add audio quality guardrail** to configure the following
settings:

- **Name**: Required display name for the guardrail.
- **Notes**: Optional notes describing the guardrail's purpose.
- **Detection mode** : Select **Non-blocking** (default) or **Blocking**.
- **Issue type** : Select the audio defect to monitor:
  - **Audio-Transcript Mismatch**: Detects meaning-changing discrepancies between the agent's spoken audio and transcript text. Supported on native audio and composite voice models; skipped on interrupted turns.
  - **Speaker shift**: Detects unintelligible or muffled speech compared to the baseline established on the first qualifying turn, and detects voice gender switches on composite voice models. Runs from turn 2 onward; skipped on interrupted turns.
  - **Thought leakage** : Detects turns where the agent speaks internal reasoning, developer instructions, variable names, or tool names aloud in synthesized audio. Supported on composite voice models (`gemini-composite-v1` and `gemini-composite-v2`); text silently omitted by text-to-speech isn't flagged, and interrupted turns are skipped.
- **Outcome** : Select **None** (monitor-only, default), **Say exactly** , **Handoff to an agent** , or **Generate a response** , and optionally select **Set session variables** . See [Outcome](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#outcome).

### Missed tool call supervisor

Missed tool call supervisors monitor text and voice turns to detect when an
agent fails to call a tool it should have invoked---or claims to have completed an
action without calling the corresponding tool---based on available tools, agent
instructions, and conversation context. Click
**Add missed tool call guardrail** to configure the following settings:

- **Name**: Required display name for the guardrail.
- **Notes**: Optional notes describing the guardrail's purpose.
- **Detection mode** : Select **Non-blocking** (default) or **Blocking**.
- **Outcome** : Select **None** (monitor-only, default), **Say exactly** , **Handoff to an agent** , or **Generate a response** , and optionally select **Set session variables** . See [Outcome](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/guardrail.md.txt#outcome).

## Best practices

Apply the following practices to get reliable protection while keeping response
latency and false positives low:

- **Prefer deterministic checks before LLM rules** : Use **Blocklist** and **Code** rules for exact terms, regular expression patterns, and session-state checks. Reserve **Natural** rules for nuanced semantic policies that require language understanding, because LLM-based guardrails add inference latency and count toward token quotas.
- **Start with baseline protections and observe first** : Keep default **Safety** categories and **Google-managed sensitive words** active, turn on **Prompt guard** for public-facing agents, and roll out **Supervisor agents** in **Non-blocking** mode with **Action** set to **None** first. Review detections in **Agent health** to tune false positives before enabling active interventions.
- **Consolidate and structure natural-language rules** : Combine related policies into fewer, clearly structured **Natural** rules with explicit `ALWAYS` and `NEVER` criteria plus **FLAG** and **ALLOW** examples instead of stacking many overlapping rules. Keep **Conversation turns in context** low (for example, `1` for single-message checks, or `2` when an **On agent response** rule needs the preceding user message) unless longer history is required for the policy.
- **Choose outcomes that match risk and latency budgets** : Use **Say exactly** for regulated refusals and legal disclaimers where exact wording and low latency matter, **Handoff to an agent** for escalations or specialist handling, and **Generate a response** when natural phrasing outweighs verbatim consistency.
- **Test adversarial and benign cases continuously** : Verify both true positives (confirming disallowed inputs and outputs trigger guardrails) and true negatives (confirming legitimate customer queries pass) in the [Simulator](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/simulator.md.txt) and with automated [Evaluations](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt). Monitor production triggers in [Conversation history](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/conversation-history.md.txt) and the [Monitoring dashboard](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/monitor.md.txt), and update **Allowed words and phrases** or rule instructions as your agent evolves.
- **Combine guardrails with redaction for regulated data** : Use guardrails to govern real-time conversation behavior and [Redaction](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/redaction.md.txt) to remove sensitive data from stored logs, transcripts, exports, and audio recordings.

## What's next

- Implement custom lifecycle logic with [Callbacks](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/callback.md.txt) and the [Python runtime reference](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/reference/python.md.txt).
- Configure deterministic routing between agents with [Handoff rules](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/handoff.md.txt).
- Remove sensitive data from stored logs and transcripts with [Redaction](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/redaction.md.txt).
- Test guardrail behavior in the [Simulator](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/simulator.md.txt) and inspect detections in [Conversation history](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/conversation-history.md.txt) and the [Monitoring dashboard](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/monitor.md.txt).
- Review guardrail limits and token quota accounting in [Quotas and system limits](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/resources/quotas.md.txt#tokens-per-minute).
- Manage guardrail editor roles in [Access control with IAM](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/access-control.md.txt#iam-roles).