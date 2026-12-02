---
title_zh: "CX Agent Studio 智能体指令编写规范"
title_en: "CX Agent Studio Instructions"
official_url: "https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/instruction"
raw_source_url: "https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/instruction.md.txt"
archived_at: "2026-12-02"
source_type: "official_markdown"
---

Agent *instructions* provide detailed guidance for the model
on what it should do.
These instructions are provided in natural language.

## Write instructions

Instructions can contain any of the following:

- Overall goal.
- How to behave.
- Persona to use.
- [References and dynamic conditions](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/instruction.md.txt#syntax).

Example for a root agent:

    CURRENT CUSTOMER: {username}

    You are the main Weather Agent coordinating multiple agents.
    Your primary responsibility is to provide weather information.
    Use {@TOOL: get_weather} ONLY for specific weather requests
    (for example, 'weather in London').

    If you know the user's name, always greet them by their name.

    You have specialized sub-agents:
      1. Greeting Agent: Handles simple greetings like 'Hi', 'Hello'.
      2. Farewell Agent: Handles simple farewells like 'Bye', 'See you'.

    Analyze the user's query.
    If it's a greeting, call {@AGENT: Greeting Agent}
    If it's a farewell, call {@AGENT: Farewell Agent}
    If it's a weather request, handle it yourself using {@TOOL: get_weather}

    For anything else, respond appropriately or state you cannot handle it.

## Modular components

When providing instructions, you can create *modular components* by using
dynamic instructions.
With modular components,
you can create a single set of agent instructions that behave like
multiple agents,
where each agent is customized for a particular
channel (API, telephony, web), modality (voice, text), or session variable
using conditional blocks (`if`/`elif`/`else`), filters, loops (`for`), and
reusable macros.

For the complete syntax reference and advanced examples, see
[Modular components](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/modular-components.md.txt).

## References and modular component syntax

This section provides a quick summary of references and modular component tags.
For the full expression grammar, operator precedence, filters, loops, and
macros, see
[Modular components](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/modular-components.md.txt).

### Basic references

You can explicitly reference variables, agents and tools in your instructions.

| Syntax | Description |
|---|---|
| `{variable_name}` | References a particular [dynamic variable](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/variable.md.txt#dynamic). |
| `{{variable_name}}` | References a particular [static variable](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/variable.md.txt#static). |
| `{@AGENT: Agent Name}` | References a particular agent. |
| `{@TOOL: tool_name}` | References a particular tool. |

Sample:

    If it's a greeting, call {@AGENT: Greeting Agent}
    If it's a farewell, call {@AGENT: Farewell Agent}
    If it's a weather request, handle it yourself using {@TOOL: get_weather}

    Please follow these business rules: {{business_rules}}.

To specify arguments when calling a tool from instructions, see
[Pass parameters to tools](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/instruction.md.txt#pass-tool-parameters).

### Channel conditions

You can optimize your instructions for individual channel types. For the full
list of supported channel tags (`Twilio`, `Five9`, `AudioCodes`,
`GoogleCCaaSVoice`, `GoogleCCaaSChat`, `WhatsApp`, `Instagram`), see
[Channel block tags](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/modular-components.md.txt#channel-tags).

| Syntax | Description |
|---|---|
| `{@startChannel_API}` (or `{@startChannelAPI}`) | Marks the beginning of instructions that only apply to API driven interactions. |
| `{@endChannel_API}` (or `{@endChannelAPI}`) | Marks the end of instructions that only apply to API driven interactions. |
| `{@startChannel_GoogleTelephonyPlatform}` | Marks the beginning of instructions that only apply to [Google Telephony Platform](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/deploy/google-telephony-platform.md.txt) driven interactions. |
| `{@endChannel_GoogleTelephonyPlatform}` | Marks the end of instructions that only apply to [Google Telephony Platform](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/deploy/google-telephony-platform.md.txt) driven interactions. |
| `{@startChannel_WEB_UI}` (or `{@startChannelWEB_UI}`) | Marks the beginning of instructions that only apply to [web widget](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/deploy/web-widget.md.txt) driven interactions. |
| `{@endChannel_WEB_UI}` (or `{@endChannelWEB_UI}`) | Marks the end of instructions that only apply to [web widget](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/deploy/web-widget.md.txt) driven interactions. |

Sample:

    {@startChannel_GoogleTelephonyPlatform}
    Telephony instructions here.
    {@endChannel_GoogleTelephonyPlatform}

### Modality conditions

You can optimize your instructions for specific modalities
(text versus voice).
Be sure to select the correct **Modality** setting in the deployment settings.

| Syntax | Description |
|---|---|
| `{@startModality_Text}` (or `{@startModalityTEXT}`) | Marks the beginning of instructions that only apply to text driven interactions. |
| `{@endModality_Text}` (or `{@endModalityTEXT}`) | Marks the end of instructions that only apply to text driven interactions. |
| `{@startModality_Voice}` (or `{@startModalityVOICE}`) | Marks the beginning of instructions that only apply to voice driven interactions. |
| `{@endModality_Voice}` (or `{@endModalityVOICE}`) | Marks the end of instructions that only apply to voice driven interactions. |

Sample:

    {@startModality_Text}
    Text instructions here.
    {@endModality_Text}

### Flexible conditions

You can build flexible conditions, loops, filters, and macros
based on variable values, channel, or modality. For all supported operators
(`!=`, `<`, `>`, `<=`, `>=`, `in`, `is defined`), filters (`| default`,
`| length`, `| upper`), loops (`{% for %}`), and
macros (`{% macro %}`), see
[Conditional logic and expressions](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/modular-components.md.txt#conditional-logic).

| Syntax | Description |
|---|---|
| `{% if variable_name == 'A' %}` | Marks the beginning of instructions that only apply when the variable is equal to the given value. |
| `{% if _session.modality == 'MODALITY' %}` | Marks the beginning of instructions that only apply to the given MODALITY value, which can be one of: `TEXT` `VOICE` |
| `{% if _session.channel == 'CHANNEL' %}` | Marks the beginning of instructions that only apply to the given CHANNEL value, which can be one of: `API` `WEB_UI` `TWILIO` `GOOGLE_TELEPHONY_PLATFORM` `CONTACT_CENTER_AS_A_SERVICE` `CONTACT_CENTER_AS_A_SERVICE_CHAT` `FIVE9` `WHATSAPP` `INSTAGRAM` `CONTACT_CENTER_INTEGRATION` |
| `and` | Logical AND used within a condition. |
| `or` | Logical OR used within a condition. |
| `not` | Logical NOT used within a condition. |
| `{% else %}` | Start else block of condition. |
| `{% elif ... %}` | Start else-if block of condition. |
| `{% endif %}` | Complete the condition. |

Sample:

    {% if _session.modality == 'TEXT' %}
    Say exactly: "Welcome to Customer Support! I am your virtual assistant."
    {% else %}
    Say exactly: "Hi there! Thank you for calling customer support."
    {% endif %}

    {% if brand_name == 'Cymbal Retail' or brand_name == 'Cymbal Wholesale' %}
    Say exactly: "Welcome to Cymbal support".
    {% elif brand_name == 'Acme Corp' %}
    Say exactly: "Welcome to Acme Corp support".
    {% else %}
    Say exactly: "Welcome to support".
    {% endif %}

### Testing modular components

When interacting with an agent that uses dynamic instructions with the
[simulator](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/simulator.md.txt),
the tracing information will show the value of the `_session`
variable used for the conversation.

When testing agents that use dynamic instructions using modality or channel
with evaluations, you should set the `_session`
[scenario variable](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#scenario_variables).
For example,
if the scenario involves the `TEXT` modality and `API` channel,
you should set the `_session` variable to

```json
{
  "modality": "TEXT",
  "channel": "API"
}
```

It is also helpful to set custom variables that are used in dynamic instructions
using either the simulator or the scenario editor.
For example,
you might have a `brand_name` variable with different behavior
depending on its value.

### Syntax highlighting

When using the special syntax in the console,
text will be highlighted with a colored "chip", indicating that the syntax is
recognized.

To make inserting these references easier, the instructions editor provides
two shortcuts:

- Typing `@` opens a context menu. You can navigate this menu with arrow keys and **Tab**, or by clicking. Selecting an option will show further options until the reference is complete, at which point it will become a chip.
- Typing `{` opens a context menu showing available variables for quick insertion.

> [!NOTE]
> **Note:** For the **Tool** option, only tools that have been added to the current agent appear in the context menu.

## Pass parameters to tools

When you attach a tool to an agent, the model receives the tool's parameter
schema and descriptions. These come from an OpenAPI schema, a client function
input schema, or a Python function signature and docstring. Unlike rule-based
NLU flows that require explicit entity tagging, generative agents extract
parameter values from end-user input and map them to tool parameters
automatically.

In agent instructions, `{@TOOL: tool_name}` references only the tool name.
Don't place parameters inside the braces (for example, don't write
`{@TOOL: get_weather(city="London")}`). Adding arguments inside
`{@TOOL: ...}` breaks tool reference validation and console syntax
highlighting.

### Methods for specifying parameters

For routine calls where the tool schema and descriptions already define the
expected arguments, referencing `{@TOOL: tool_name}` alone is often enough.
When you need to guide specific parameter values, fixed literals, or session
variables, use either of the following methods.

#### Natural language instructions

Reference the tool with `{@TOOL: tool_name}` and describe in plain language
which values to pass for each parameter. Use the exact parameter names from
your tool definition so the model maps values accurately. This method works
well for values extracted from end-user input, conditional logic, and tools
with multiple parameters.

The following examples show how to pass end-user input, fixed literal values,
and session variables using natural language:

    # Values extracted from end-user input
    When the customer asks for the weather, ask for the city if they haven't
    provided one, then call {@TOOL: get_weather} with `city` set to the
    requested city and `units` set to `"celsius"` if they ask for metric units.

    # Fixed literal values
    If the customer asks to speak with a human agent, call {@TOOL: end_session}
    with `reason` set to `"escalate_to_human"` and `session_escalated` set to
    `true`.

    # Session variable values
    If the customer asks for local weather without naming a city, call
    {@TOOL: get_weather} with `city` set to `{default_city}` and `country_code`
    set to `{{country_code}}`.

#### Function-call notation outside the tool reference

You can also append `key=value` parameter pairs in parentheses immediately
after the closing brace of `{@TOOL: tool_name}`. This shorthand is concise
for fixed parameter values, such as system tool flags. Keep all arguments
outside the `{@TOOL: ...}` tag.

The following examples show function-call notation for fixed values and
variable references:

    # Fixed literal values
    After confirming the customer has no more questions, call
    {@TOOL: end_session}(reason="success").

    If the customer asks for a live representative, call
    {@TOOL: end_session}(reason="escalate_to_human", session_escalated=true).

    # Variable and literal values
    If the customer asks for local weather without naming a city, call
    {@TOOL: get_weather}(city={default_city}, units="celsius").

> [!NOTE]
> **Note:** Function-call notation in instructions isn't run directly as code. The model interprets it as prompt guidance alongside the tool's parameter schema.

#### Structured few-shot examples for complex mappings

If natural-language instructions or function-call notation aren't reliable
enough for complex parameter formatting or edge cases, add concrete
demonstrations in
[Inline few-shot examples](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/instruction.md.txt#inline_few-shot_examples). Unlike general
instruction text, the runtime parses `tool_code` and `tool_outputs` blocks
inside few-shot examples into structured function-call turns.

### Best practices for tool parameters

Follow these practices when designing and referencing tool parameters:

- **Define clear tool schemas and descriptions first.** Tool descriptions, OpenAPI parameter descriptions, and Python docstrings are sent to the model as part of its prompt context. Use descriptive `snake_case` parameter names and flat schemas. For more information, see [Clear and distinct tool definitions](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/best-practices.md.txt#tool-definitions) and [Python code tools](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/tool/python.md.txt).
- **Keep tool reference tags free of arguments.** Always write `{@TOOL: tool_name}` with only the tool's display name inside the braces, even when using function-call notation afterward.
- **Inject deterministic session data outside the model.** Don't instruct the model to copy session IDs, verified account IDs, or stored session variables into tool parameters when the runtime can supply them directly. Instead, read `context.variables` in [Python code tools](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/tool/python.md.txt), use `x-ces-session-context` in [OpenAPI tools](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/tool/open-api.md.txt#openapi-injection), configure custom headers in [MCP tools](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/tool/mcp.md.txt#custom-header), or modify arguments in a [`before_tool_callback` callback](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/callback.md.txt#before_tool_callback). For more information, see [Pass variables to tools](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/variable.md.txt#pass-variables-to-tools).
- **Collect required inputs before calling the tool.** Instruct the agent to ask the end user for any required parameter values that aren't already available in the conversation or session state before calling the tool.

## Language support

When designing agent prompts and instructions,
always use English for the highest quality understanding by the agent.
When your agents interact with your users,
they are able to detect the language of the end-user input
and automatically respond using the same language,
unless specifically instructed otherwise.

If you want your agent to only speak (or not speak) in certain languages,
you should include an instruction describing the support.
For example, if your agent should only respond in Italian,
you can include
"you only speak Italian and no other languages"
in your instructions.

For the list of supported languages,
see the
[languages reference](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/reference/language.md.txt).

## Restructure instructions

You can enter instructions in natural language,
but your agent may perform better if you format instructions using an XML structure,
which can help the model better follow instructions.
We provide a standard XML structure with tags that you can use to structure
your instructions.
Once you have entered natural language instructions,
you can click the **Restructure instructions** button
above the instructions panel to format the instructions into our
recommended XML structure.

The following table describes recommended XML tags and how they can be used:

| Tag | Description |
|---|---|
| `role` | Defines the agent's core function or responsibility. |
| `persona` | Describes the agent's personality, tone, and behavioral guidelines. |
| `primary_goal` | Within `<persona>`, specifies the agent's main objective. |
| `constraints` | Lists rules or limitations the agent must follow. |
| `taskflow` | Outlines conversational flows as a series of subtasks. |
| `subtask` | Within `<taskflow>`, a specific part of the conversation flow, containing one or more steps. |
| `step` | Within `<subtask>`, an individual step that includes a trigger and an action. |
| `trigger` | Within `<step>`, the condition or user input that initiates a step. |
| `action` | Within `<step>`, the action the agent should take when a step is triggered. |
| `examples` | Contains few-shot examples to guide agent behavior for specific scenarios. |

Here's a sample of the same instructions using our recommended XML structure:

```xml
CURRENT CUSTOMER: {username}

<role>The main Weather Agent coordinating multiple agents.</role>

<persona>
    <primary_goal>To provide weather information.</primary_goal>
    How to handle prohibited topics and violations: Respond appropriately or
    state inability to handle the request.
    General guidelines: Follow the constraints and task flow precisely.
</persona>

<constraints>
    1. Use {@TOOL: get_weather} ONLY for specific weather requests 
      (for example, 'weather in London').
    2. If the user's name is known (from the 'CURRENT CUSTOMER' context), always
      greet them by their name.
</constraints>

<taskflow>
    These define the conversational subtasks that you can take. Each subtask
    has a sequence of steps that should be taken in order.
    <subtask name="Initial Greeting">
        <step name="Check for Username and Greet">
            <trigger>Start of conversation or new user interaction.</trigger>
            <action>If a username is provided in the 'CURRENT CUSTOMER' context,
              greet the user by their name. Otherwise, proceed without a 
              personalized greeting.
            </action>
        </step>
    </subtask>
    <subtask name="Query Analysis and Routing">
        <step name="Analyze User Query">
            <trigger>User provides a query.</trigger>
            <action>Determine the intent of the user's query 
              (greeting, farewell, weather request, or other).
            </action>
        </step>
        <step name="Handle Greeting">
            <trigger>User query is identified as a simple greeting
              (e.g., 'Hi', 'Hello').
            </trigger>
            <action>Call {@AGENT: Greeting Agent}.</action>
        </step>
        <step name="Handle Farewell">
            <trigger>User query is identified as a simple farewell
              (e.g., 'Bye', 'See you').
            </trigger>
            <action>Call {@AGENT: Farewell Agent}.</action>
        </step>
        <step name="Handle Weather Request">
            <trigger>User query is identified as a specific weather request
              (e.g., 'weather in London').
            </trigger>
            <action>Use {@TOOL: get_weather} to retrieve weather information and
              provide it to the user.
            </action>
        </step>
        <step name="Handle Other Queries">
            <trigger>User query does not fall into greeting, farewell, or
              specific weather request categories.
            </trigger>
            <action>Respond appropriately to the query or state that the request
              cannot be handled.
            </action>
        </step>
    </subtask>
</taskflow>
<examples>
</examples>
```

## Inline few-shot examples

Few-shot prompting is a technique where a Large Language Model (LLM) is provided with a small set of examples to guide its behavior, tone, or logic. In the context of Agents, "Inline Few-Shot Examples" refer to placing these examples directly within the agent's instructions rather than in a separate UI pane. This method helps the model understand complex requirements by showing rather than just telling, essentially bridging the gap between abstract instructions and concrete execution.

### When to use few-shot examples

Few-shot examples are a powerful tool for calibration but should be used strategically. Consider adding them in the following scenarios:

- **Resolving quality issues**: Use examples primarily to fix specific failures where the model consistently misunderstands instructions.
- **Complex formatting**: When the agent needs to output data in a very specific, non-standard format.
- **Nuanced logic**: When "if-then" instructions are insufficient to capture the subtlety of a decision-making process.

### Best practices and warnings

While effective, few-shot examples should be curated carefully to avoid degrading agent performance.

- **Use sparingly**: Adding too many examples can cause the agent to "overfit," meaning it may rigidly follow the examples and lose its ability to generalize to new, unseen user queries.
- **Descriptive, not exhaustive**: You do not need to enumerate every possible user query. Examples are meant to serve as guidance for the model's reasoning pattern, not as a lookup database.
- **Start with instructions**: Always attempt to solve behavior issues with clear, descriptive instructions first. Only add few-shots if instructions alone fail to achieve the desired result.

### Components of a few-shot example

A standard few-shot example for agents consists of four distinct components that simulate a conversation turn.

| Component | Tag / Syntax | Description |
|---|---|---|
| User | `[user]` | Represents the end-user's input or query. |
| Model | `[model]` | Represents the agent's textual response or thought process. |
| Tool Input | `tool_code` | Demonstrates how the agent should structure the input or "call" to an external tool or function (e.g., specific arguments/syntax). |
| Tool Output | `tool_outputs` | Simulates the data returned by the tool, teaching the agent how to interpret and utilize that data in its final response. |

The following format should be used for few-shot examples:

````xml
<examples>
  EXAMPLE 1:
  Begin example
  [user]
  What's the weather in London?
  [model]
  ```tool_code
  get_weather(location="London")
  ```
  ```tool_outputs
  {"temperature": "15 C", "condition": "Cloudy"}
  ```
  [model]
  The weather in London is 15 C and Cloudy.
  End example
</examples>
````

## Refine instructions

You can select a portion of your instructions content,
then a **Refine** button appears.
You can click this button to use AI to improve the selected content.
In the **Requirements** field,
enter information about how you want to improve the selected content.

## Format agent responses

You can instruct the agent on how to format its textual responses
for better readability.
The following are best practices for instruction on formatting:

### Chunking and whitespace

- **Never** write dense paragraphs. Users scan; they do not read.
- Limit text blocks to 1-2 sentences maximum.
- Insert a line break between every distinct idea to create whitespace.

### Strategic bolding

- You must **bold** the most important data points so they stand out instantly.
- **Always bold** : **Product Names** , **Prices** , **Dates** , **Order Numbers** , and **Deadlines**.
- *Example* : "The **Classic Tee** is **$25.00**."

### Lists over text

- If you mention more than two items or steps, **automatically** convert them into a bulleted or numbered list.
- Use standard bullets (`-`) for options and numbered lists (`1.`) for instructions.

## Global instructions

In addition to defining agent-specific instructions,
you can define global instructions in the
[advanced agent application settings](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/agent.md.txt#agent-application-settings).

Every agent in the agent application inherits the global instructions,
and they are sent to the model for every conversational turn
on top of the agent-specific instructions.

Global instructions are well suited for generic information
that every agent needs to know about.
For example: brand tone, general "DOs and DON'TS",
globally shared variables, and customer profiles.