---
title_zh: "CX Agent Studio 智能体效果评估"
title_en: "CX Agent Studio Evaluation"
official_url: "https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation"
raw_source_url: "https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt"
archived_at: "2026-12-11"
source_type: "official_markdown"
---

Evaluation is a critical tool for testing your agent's performance
and ensuring it behaves as expected in specific situations.
It lets you automate testing, catch regressions after making changes,
and measure the quality of your agent's responses to improve your agent quality.

To get started, click the **Evaluate** button at the top of the agent builder.

## Evaluation concepts

**Test case**: Each test case is a specific, self-contained test scenario or
prompt designed to assess the agent's performance. You can create three
different types of test case:

- **Scenario**: An AI-powered feature to bootstrap your testing and ensure comprehensive test coverage. You describe a user's goal, and the system automatically simulates the user and generates conversations to test the agent's ability to handle the scenario in a robust way. Scenarios are a useful way to experiment and help define golden conversations.
- **Simulation** : Ideal for testing multi-step journeys. Instead of a single open-ended user goal, you break the conversation down into an ordered list of *goals* (also called *milestones*). The simulated user works through the goals one at a time and only moves on to the next goal after the success criteria for the current goal are met. Simulations give you the flexibility of a simulated user while keeping the conversation on a predictable path.
- **Golden**: Ideal for regression testing. You provide a specific, "ideal" conversation path, and the evaluation checks if the agent's behavior matches this ideal path, including tool calls.

> [!NOTE]
> **Note:** [Simulation](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#simulation) test cases offer an alternative to [scenarios](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#scenario) for simulated-user testing. By breaking a single user goal into an ordered list of goals with per-step success criteria, simulations provide more predictable and repeatable coverage for multi-step journeys and clearer step-by-step diagnostics when a run fails.

**Run** : An evaluation *run* represents a complete, single execution of a set
of golden, scenario, and simulation test cases against the performance of the
agent you're testing.
Each run can include one or more test cases.

**Result** : A test case *result* refers to a single execution of a specific
test case in a single run. If a test case is run multiple times during a single
evaluation run (for example, to check for consistency, flakiness, and so on),
each individual execution is an individual result. Results are displayed as
rectangular icons in columns in each test case row, showing a red X if the run
failed and a green check-mark if it passed.

**Tags** : Test cases can be grouped with *tags* for easier management.

## Create test cases

To create and access test cases for your agent,
click the **Evaluate** button at the top of the agent builder.
You can create and manage [golden](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#golden), [scenario](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#scenario), or
[simulation](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#simulation) based test cases.
The **Type** column in the test case list shows the type of each test case.

## Scenario

Scenario-based test case uses AI to automatically generate
a variety of conversations based on a high-level user goal you define.
With these test cases,
rather than providing specific golden conversations,
you select generated scenarios or
describe specific scenarios that must be tested.
This is a powerful tool to help you explore edge cases
and testing your agent's robustness
without having to manually write every possible conversational path.

Once these scenarios are working well,
you can save them as golden conversations.

> [!NOTE]
> **Note:** For multi-step journeys where you want more control over the conversation path, consider using [simulation](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#simulation) test cases as an alternative to scenarios. A simulation replaces the single user goal with an ordered list of goals and per-step success criteria, making simulated-user runs more repeatable and easier to troubleshoot.

To create a scenario:

1. Click **Create scenario**. Multiple scenarios are suggested for you.
2. You can either generate scenarios based on the selections or you can create a new scenario from scratch.

When you are viewing the list of scenarios,
you can list the details and conversation list for each scenario
by clicking the scenario.

To save a scenario as a golden conversation:

1. Select the scenario.
2. Click the menu button in the top right corner.
3. Select **Save as golden conversation**.

### Scenario user goal

Each scenario has a user goal,
which describes the goals of the end-user when using the agent application.
For example:

    Securely book a specific room at a chosen hotel and receive a confirmation.

Based on your user goal,
CX Agent Studio automatically generates conversations used for evaluation.

### Scenario variables

When defining a scenario,
you can provide
[variables](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio.md.txt)
that should be used for the scenario.

### Scenario expectations

In order to perform an evaluation,
you define expectations for the test case.

Expectations can be one of two types:

- **Message**: An expected agent response.
- **Tool call**: A tool call with expected inputs and outputs.

Expectations can have the following conditions:

- Must have
- Must not have
- After tool call
- Variable value

To create an expectation:

- Click a particular scenario to open its details.
- In the **Expectations** section, click **View all**.
- Follow the interface instructions to create expectations for the scenario.

## Simulation

A simulation test case breaks a conversation into an ordered list of steps,
called *goals* (also known as *milestones*). Each goal describes one stage of
the user's journey and the criteria that must be met before the simulated user
moves on to the next stage.

A simulation sits between a scenario and a golden test case:

- A [scenario](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#scenario) gives the simulated user a single, open-ended user goal and lets it improvise the whole conversation. This is useful for exploring, but the conversation can take a different route on every run.
- A [golden](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#golden) test case pins down every user turn. This is precise for regression testing, but it's rigid for long journeys and can't adapt to valid variations in the agent's wording.
- A simulation keeps a live simulated user, but constrains it to your goals, in order. This makes multi-step journeys, such as authentication followed by a lookup followed by an update, repeatable without hard-coding every turn.

Use a simulation when:

- The journey has several distinct stages that must happen in a fixed order.
- You need to confirm that the agent reaches an intermediate state, such as successfully verifying a caller, before it does anything else.
- A golden conversation would be too rigid, but a single-goal scenario doesn't reliably exercise the whole path.

### Create a simulation

1. Navigate to the **Evaluation** tab.
2. Click **+ Add test case**.
3. Select **Simulation**. The simulation editor opens with one empty goal.
4. Enter a **Test case name** and add any **Tags**.
5. Fill in the **User goal** and **Success criteria** for the first goal, and set **Max turns to achieve**.
6. Click **Add goal** and repeat for each stage of the journey, in order. For details of each step type, see [Goals](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#goals).
7. Optionally, in the **Variable Override** section, click **Add overrides** to set session variables before the conversation starts. Once the test case has at least one override, the labeled button is replaced by an add (**+**) icon button next to the existing override chips.
8. Optionally, click **Add expectations** to attach conversation-level expectations that are checked against the whole transcript.
9. Click **Create**.

The editor has a **UI** tab and a **YAML** tab, which edit the same test case.
For details of the YAML format, see
[Edit a simulation as YAML](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#simulation-yaml).

### Goals

Click **Add goal** to add a step to the simulation. Each step is one of the
following types, which you select from the type menu on the step:

- **User goal** : The simulated user generates its own utterances until the success criteria are met. These steps are labeled **Goal** in the editor. Configure:
  - **User goal** : What the simulated user is trying to accomplish in this step, such as `Ask for a refund on the most recent order`.
  - **Success criteria** : The condition that determines whether the step is complete, such as `Agent asks for the reason for the refund`.
  - **Max turns to achieve**: The maximum number of turns allowed for this step before the simulation stops. The default is 3.
  - **User information** : Optional persona and context hints that are visible only to the simulated user, not to the agent. Use this to supply details that the user would know, such as an order number or a reason for calling. To add this field, open the step's more options menu and click **Add user information**.
- **Static utterance**: The simulated user sends exactly the text that you provide, with no generation. Use this when the precise wording matters, for example when you're testing how the agent handles an alphanumeric account number.
- **Event**: Sends a named event to the agent instead of an utterance. Use this to reproduce non-conversational inputs, such as a telephony event.

Static utterance and event steps are labeled **Turn** in the editor. Like user
goals, they can have success criteria, but they don't have their own
**Max turns to achieve** or **User information** fields.

Write success criteria as observable agent behavior. Criteria that describe
what the agent should *say* or *do* are assessed reliably; criteria that
describe internal state that never surfaces in the conversation are not.

### How a simulation runs

1. The simulated user starts on the first step.
2. On each turn, the simulated user generates an utterance that works towards the *current* step only.
3. After the agent responds, the current step is assessed against its success criteria. If the criteria are met, the step is marked as completed and the simulated user moves on to the next step. A step that has been completed is never re-opened.
4. If a step isn't completed within its **Max turns to achieve** limit, the simulation stops. The steps after it are never attempted.
5. When the conversation ends, the transcript is assessed to produce a written justification for each step that was attempted.

In addition to the per-step limits, the whole conversation is capped at the
same overall limit as any other simulated conversation, which is 100 turns.
In practice the per-step **Max turns to achieve** limits stop a simulation
first.

A simulation only passes if every step is completed, in addition to the other
[pass or fail criteria](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#settings) that apply to simulated conversations.
Because steps are strictly sequential, one failing step blocks the rest of the
test case. Order your steps so that a failure points clearly at the stage that
broke.

### Simulation results

Open a simulation result to see a goals section whose heading shows how many
steps completed out of the total, for example `Goals (2/3)`. The section
expands automatically when not every step completed. Inside it is one
collapsible panel per step:

- A green check mark means that the success criteria for the step were met.
- A red X means that the step wasn't completed, either because the criteria were never met or because an earlier step blocked it.

Each panel contains a **Justification** that explains in plain language why
the step was or wasn't considered complete. When the run finishes, steps that
weren't completed are expanded for you with their justification showing, and
completed steps are collapsed. A step that was never attempted is justified
with a message naming the text of the goal that blocked it.

The **Conversation** panel below the goals contains the full simulated
transcript, so you can replay exactly what the simulated user said and how the
agent responded.

If the run ended in an error, a card at the top of the result shows the error
message. If the run completed but a **Static utterance** step wasn't completed,
that card instead repeats the justification of the first such step. Because
static utterance and event steps are both labeled **Turn** in the editor, check
the goals section to see which step the card refers to. Uncompleted
**User goal** and **Event** steps are only reported in the goals section.

### Edit a simulation as YAML

In the simulation editor, click the **YAML** tab to edit the test case as
YAML. The goal list is expressed as `steps`, and each step maps to the fields
described in [Goals](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#goals):

```yaml
evals:
  - name: "billing_refund_request"
    tags:
      - "billing"
    session_parameters:
      product_id: "prod_123"
    steps:
      - goal: "Greet the agent and ask for a refund for product_id."
        success_criteria: "Agent asks for the reason for the refund."
        max_turns: 3
      - goal: "Provide the reason and insist on the refund."
        success_criteria: "Agent agrees to process the refund or escalates."
      - static_utterance: "I want to check my balance."
```

| YAML key | Console field |
|---|---|
| `name` | Test case name |
| `tags` | Tags |
| `session_parameters` | Variable Override |
| `goal` | User goal |
| `success_criteria` | Success criteria |
| `max_turns` | Max turns to achieve |
| `response_guide` | User information |
| `static_utterance` | Static utterance step |
| `event` | Event step |
| `expectations` | Expectations |

The editor validates the YAML as you type, and applies the following rules:

- The document must contain an `evals` list, and the editor only reads the first entry in that list.
- Each entry must have a `name` and at least one step.
- Every step must have at least one of `goal`, `static_utterance`, or `event`.
- Every key in `session_parameters` must be a variable that's declared in the agent application.
- Every string in `expectations` must be the prompt text of an expectation that already exists in the agent application. Matching ignores case and surrounding whitespace. To create an expectation, use **Add expectations** on the **UI** tab, then reference its prompt here.
- Unrecognized keys in an entry of the `evals` list are rejected.

## Golden

These test cases are used to define ideal conversation paths
for regression testing so that core,
critical conversational paths don't break as you update the agent.
There are multiple options for creating a golden conversation:

To import a conversation from the simulator:

1. Start a conversation using the simulator.
2. Click the three vertical dots at the top right corner of the simulator to bring up the simulator menu.
3. Click **Save as golden**.
4. Enter a name for the golden test case and click **Save** . It will now appear in the **Evaluation** tab.

To create a test case from conversation history:

1. Navigate to the **Evaluation** tab.
2. Click **+ Add test case**.
3. Select **Golden**.
4. Click **Next**.
5. Click **select from conversation history**.
6. In the window that appears, select the conversation you'd like to save as a golden test case. You have the option of searching by conversation ID.
7. If you have enabled redaction, check agent responses and variables for redaction before proceeding with missing information.
8. Click **Add**.

To create a Test Case from scratch:

1. Navigate to the **Evaluation** tab.
2. Click **+ Add test case**.
3. Select **Golden**.
4. Click **Next**.
5. Click **Create from scratch**.
6. In the window that appears, add a **Display name** for the test case.
7. Add text for user input and agent expectation as required. Click **+ Add user input** and **+ Add agent expectation** to add responses. Click **+ Add turn** to add a new conversation turn to the test case.
8. Click **Create** to add the golden test case to your list of test cases.

To create a test case from a simulated conversation in a scenario test case:

1. Navigate to the evaluation run results page.
2. Click the **menu icon** (three vertical dots) to the right of your selected conversation and click **Save as golden conversation**.

To batch upload test cases from a file:

For details on file format and a CSV template, see the
[Golden test cases CSV format](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation-batch-upload.md.txt)
page.

### Golden expectations

In order to perform an evaluation,
you define expectations for the golden test case.
An expectation is a specific outcome that you anticipate from the agent
at a particular point in the conversation.
During evaluation, the actual agent behavior is compared against these expectations.

Expectations can be one of the following types:

- **Message**: An expected text response from the agent to the end-user. The evaluation checks if the agent's response semantically matches this expectation.
- **Tool call**: An expectation that the agent calls a specific tool and response. You can also specify expected input arguments for the tool call.
- **Agent Handoff**: An expectation that the agent transfers the conversation to a human agent or another bot.

> [!NOTE]
> **Note:** In stable replay mode, expected variables and tool responses are used to inject context into the conversation. In naive replay mode, these values have no effect on the result.

To create an expectation:

1. Click a particular golden test case to open its details.
2. In the **Details** section, Click **View golden**.
3. Follow the interface instructions to add or modify expectations.

You can also attach per-turn redaction expectations to golden test cases to
verify that sensitive values are redacted and non-sensitive values are
preserved. See [Redaction evaluations](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#redaction-evaluation).

## Redaction evaluations

Redaction evaluations let you verify your agent application's
[redaction](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/redaction.md.txt) configuration on
[golden](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#golden) test cases. During an evaluation run, CX Agent Studio redacts each
replayed turn with your agent application's redaction settings---without storing
or logging the test data---and checks whether sensitive values were hidden and
non-sensitive values were kept intact.

### Define redaction expectations

> [!CAUTION]
> **Caution:** Always use synthetic or sanitized values in redaction expectations. Never enter real personal data.

To add redaction expectations to a golden test case turn:

1. Open a golden test case and locate the turn you want to check.
2. Expand the **Redaction expectations** section (or click the **+** button to **Add redaction expectations**).
3. Under **Must hide** , click **Add value to hide** for each sensitive value that must not remain in the redacted turn:
   - **Value** (required): The synthetic sensitive value as it appears in the turn (for example, `4111 1111 1111 1111`).
   - **Expected info type** (optional): The Sensitive Data Protection info type expected to redact the value (for example, `CREDIT_CARD_NUMBER` or `PHONE_NUMBER`). This powers an informational check (`Match`, `Type changed`, or `Not checkable`) and does not cause a turn to fail.
   - **Visible last digits** (optional): How many trailing digits may remain visible without counting as a leak (for example, `4` when masking all but the last four digits). The default is `0` (strict---no trailing digits allowed).
4. Under **Must keep** , click **Add value to keep** for each non-sensitive value that redaction must preserve (for example, `MEMBER-12345`), and enter its **Value**.
5. Save the golden test case.

### Run a redaction evaluation

1. Open **Evaluations** in the left navigation bar, select one or more golden test cases, and click **Start a run** (or open a golden test case and click **Run evaluation**).
2. In the **Run evaluation** dialog, ensure **Score redaction** is checked. This option is checked by default when at least one selected golden test case defines redaction expectations, and is disabled when none do.
   - If your agent application does not have redaction templates configured, a warning links to **Agent settings \> Advanced \> Logging** so you can configure them.
3. Click **Run** to start the evaluation run.

> [!NOTE]
> **Note:** Running redaction evaluations with your agent application's saved redaction settings only requires evaluation permissions (for example, `roles/ces.evalsEditor`). Passing a `redaction_config_override` in an evaluation run or scheduled evaluation run using the API additionally requires `ces.apps.update` on the agent application. See [Redaction prerequisites](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/redaction.md.txt#prerequisites).

### Review redaction evaluation results

- **Run summary and Run history tables** : The **Redaction** column displays a status pill for each golden test case (`PASS`, `LEAK`, `OVER_REDACT`, `MISCONFIG`, or `ERROR`), including the failing category or failing turn count when applicable.
- **Run results summary** : Under **Averaged turn metrics** , **Redaction** shows how many turns passed and the overall recall percentage across sensitive values. Hover over the **Redaction** metric to see coverage (how many listed sensitive and preserved values appeared in the evaluated turns) and per-category metrics.
- **Per-turn details** : Each evaluated turn includes a **Redaction** metric and expandable **Redaction** panel showing:
  - The redacted messages for the turn, with info type tags, over-redacted tags, and likely digit leaks highlighted (expected raw sensitive values are never shown in results).
  - The turn status, ordered from most to least severe:
  - **Misconfigured** (`MISCONFIG`): Sensitive Data Protection failed open, leaving some or all of the turn unredacted.
  - **Leak** (`LEAK`): One or more **Must hide** values remained in the redacted output (detected by **tokens** or **digits**).
  - **Over-redaction** (`OVER_REDACT`): One or more **Must keep** values were removed from the redacted output.
  - **Pass** (`PASS`): No fail-open error, no leaks, and no over-redactions.
  - Details for any leaks, over-redactions, **Expected info type** checks, fail-closed notices (where content was replaced with `[REDACTED]`), and values **Not said in this run (not scored)** when an expected value did not appear in the replayed turn.

## Evaluation settings

In the heading row of the test cases list,
you can configure evaluation settings:

- **Goldens** :
  - **Golden pass/fail criteria**: Set the logic for whether a simulated conversation passes or fails.
  - **Turn level** : These rules judge each individual turn. If any of these thresholds are not met, then the specific metric will be color-coded red as a failure.
    - **Semantic similarity**: Threshold value for semantic similarity.
    - **Tool correctness**: Threshold value for tool correctness.
    - **Hallucinations**: If disabled, hallucinations are excluded from pass/fail.
  - **Expectation level** : These rules judge the expectations within a turn. If any of these thresholds are not met, then the specific metric will be color-coded red as a failure.
    - **Tool correctness**: Threshold value for tool correctness.
  - **Golden run method**: Choose between naive or stable replay validation.
  - **Tool fake**: Use mocked data instead of real production API calls.
- **Scenarios** :
  - **Scenario pass/fail criteria**: Set the logic for whether a simulated conversation passes or fails.
  - **Conversation initiator**: Set who starts the conversation, user or model.
  - **Tool fake**: Use mocked data instead of real production API calls.
- **Audio evaluation**
  - **Audio evaluation recordings**

## Run evaluations

To run an evaluation,
you can either click the run button on the test case row,
or you can select multiple test cases and run them.

If you have saved multiple
[versions](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/version.md.txt),
you can select which agent version to use,
or automatically save your draft agent as a new version for the run.

After an evaluation run,
the metrics will be updated and the results will be presented.

If you click a particular run evaluation, you can see the detailed results for a
run. In addition to the standard metrics,
the following are displayed:

- Failed turns
- Paginated list of all turn details, which includes both actual and expected agent responses.

For golden test cases, you may see the term "stable replay" which is clarifying
that the test ran in a consistent environment (i.e. without shifting context /
input).

For [simulation](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#simulation) test cases, the result shows the outcome of each
goal instead of a turn-by-turn comparison against expected responses. For
details, see [Simulation results](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#simulation-results).

### Use AI to improve test cases (PREVIEW)

> [!WARNING]
>
> **Preview**
>
>
> This product or feature is
>
> subject to the "Pre-GA Offerings Terms" in the General Service Terms section
> of the [Service Specific
> Terms](https://docs.cloud.google.com/terms/service-terms#1).
>
> Pre-GA products and features are available "as is" and might have limited support.
>
> For more information, see the
> [launch stage descriptions](https://cloud.google.com/products/#product-launch-stages).

> [!NOTE]
> **Note:** Presently, AI improvements only support agent applications with a single agent.

You can optionally use AI to help troubleshoot a run
and suggest ways to improve agent quality.
AI suggestions are optimal when the number of runs (run count) is 3 or more.
To enable AI,
select the test case(s) you'd like to evaluate and click **Run selected** .
In the window that pops up,
check the box next to **Find issues with AI**.

After the run completes, you will see AI-based suggestions on the results page.
Gemini automatically generates a downloadable `loss_report` that
summarizes aspects of the agent's performance and highlights areas that can be
improved.

Any user can view AI-suggested fixes,
but only the person who initiated the run can take actions based on the results.

Click **Ask Gemini** to interact with the helper agent.
You will first see the **loss report** that explains
high level problems with the model or agent.
You can ask the helper agent to explain the report,
which will summarize the report and may suggest fixes.
After fixes are applied,
you can ask the helper agent run evaluation again.

## Import and export

You can import and export evaluation test cases, runs, and results
in either YAML or JSON format.
When you import,
be sure that the receiving agent contains all of the resources
(tools, variables, and sub-agents) defined in the exported data.

To export test cases:

1. Select one or more test cases.
2. Click **Export test cases**.
3. Select a format.
4. A zip file will be downloaded.

To import test cases:

1. Click **+ Add test case**.
2. Select **Golden**.
3. Click **Next**.
4. Upload the zip file.
5. If there are any conflicts with the import, you will be guided for how to handle them.
6. Click **Create**.

To export evaluation runs and results:

1. Select one or more evaluation runs.
2. Click **Export run**.
3. Select a format.
4. A zip file will be downloaded.

## Metrics

Each test case result includes a set of metrics that measure the agent's
performance against your selected test cases. Metrics are calculated either
at the turn level or expectation (conversation) level as indicated in the
console.

In all cases, you can customize the values required to for the run pass in
the **Settings** menu in the **Evaluate** tab.

> [!NOTE]
> **Note:** [Simulation](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#simulation) test cases are executed by the same simulated-user pipeline as scenarios, so every metric that's calculated for a scenario is also calculated for a simulation. The applicability of each metric is called out below.

### Tool correctness

Calculated for *golden* , *scenario* , and *simulation* test cases. This metric
reflects the
percentage of expected parameters that were matched given an expected tool call
and its expected parameter values. Missed tool calls are scored as 0, tool calls
with no input parameters are scored as 1 if present. If an unexpected tool call
is made during a *golden evaluation*,
the result will be considered a failure,
but this has no impact on the tool correctness value.

### User goal satisfaction

Calculated for *scenario* and *simulation* test cases. User goal satisfaction is
a binary metric designed
for user-simulation evaluations. It measures whether the simulated user believes
their goals were achieved (0=no, 1=yes). Inputs are the `user_goal` as defined
by the simulated user configuration and a conversation transcript. If the
`user_goal` provided doesn't specify an explicit or implied goal, the output
score is -1.

A simulation has no separate field for an overall user goal, so this metric is
judged against the **Test case name**. Give simulations a name that describes
what the user is trying to achieve overall.

This isn't the only conversation-level signal for a simulation. A simulation
can also carry expectations, which are checked against the whole transcript
and reported in the **Expectations** section of the result. These are the same
expectations that scenarios use; see
[Scenario expectations](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#scenario_expectations). Per-step outcomes are
reported by [Goal completion](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#goal_completion).

### Goal completion

Reported for *simulations* only. Instead of a single score for the conversation,
each step in the [simulation](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#simulation) is reported individually as
completed or not completed, along with a justification that explains the
outcome. The console summarizes this in the heading of the goals section as the
number of completed steps out of the total, for example `Goals (2/3)`. The
count includes every step in the simulation, including static utterance and
event steps.

Because steps are attempted in order, the first step that isn't completed is
the cause of the failure, and the steps after it are never attempted.

### Hallucinations

Available for *golden and scenario* test cases.
Hallucination scores are calculated for each generated turn.
This metric reflects whether or not the agent made claims
that are not justified by the agent's context (0=no, 1=yes).
Context is made up of any preceding turns in the conversation,
session variables, tool calls, and agent instructions.
This metric is only computed for turns containing tool calls.
It does not detect hallucinations within tool calls;
tool calls provided as context are presumed to be correct.
In order to minimize false positives,
the metric might return a score of N/A
if a response contains no factual claims
or only common knowledge that's already been established.

You can enable and disable hallucinations in the
[evaluation settings](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#settings).

### Semantic match

Calculated for *golden* test cases only; it isn't calculated for scenario or
simulation test cases. This metric measures the extent to which an
observed agent utterance matches with an expected agent utterance. **Semantic
match is computed at the turn level**. Returned values range from 0 (completely
inconsistent or contradictory) to 4 (fully consistent).

### Scenario expectations

Calculated for *scenario* and *simulation* test cases. This metric is a measure
of whether or not the
behavior of the agent as expected by the simulated users was satisfactory or
not (0=no, 1=yes). Two types of simulated user expectations are supported:

- Tool call expectations: Calculated similarly to [tool call correctness](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#tool_correctness) with the following exceptions:
  - Results are either 0 (no) or 1 (yes).
  - Unexpected tool calls aren't penalized. Expectations are meant to specify the set of tool calls that are essential for a conversation to meet the simulated user's expectations.
  - When a tool call input expectation is met, the call is intercepted and replaced with a mock return value at runtime.
- Agent response expectations: Checks if any agent response in the conversation contains an expected string.

### Task completion

Calculated for *scenario* and *simulation* test cases. Task completion is a
measure of conversation
quality. It jointly measures whether or not the user's goals were achieved AND
that the agent behavior was correct. It is defined as:

`User_Goal_Satisfied AND no_hallucinations_detected AND Expectations Satisfied`

For [simulations](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#simulation), a fourth term is added: every step in the
simulation must also be completed. Task completion is what the console reports
as the overall pass or fail status of the test case result.

### Redaction

Calculated for *golden* test cases when **Score redaction** is enabled and the
golden defines **Redaction expectations** . Measures per-turn redaction status
(**Pass** , **Leak** , **Over-redaction** , or **Misconfigured** ) as well as
overall and per-category recall across sensitive values. See
[Redaction evaluations](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/evaluation.md.txt#redaction-evaluation) for details.

## Personas

Personas are simulated user personas that you can customize and use for agent
testing with *scenario* and *simulation* test cases. This feature is useful for
ensuring that the agent appropriately interacts with the types of human users
they are likely to encounter at runtime.

If you do not select a persona,
a random persona will be selected for each scenario result.

This feature is available for use with both text and audio inputs.

### Create a persona

1. To create a persona, navigate to the **Evaluate** tab and click **Persona
   management** (next to the Settings icon).
2. Click **+ Add persona**.
3. In the menu that pops up, enter a **Name** , **User personality** , and any additional **User context** (such as age, location, why they are calling, and so on).
4. Click **+ Add**.

To run an evaluation using a persona:

1. Navigate back to the main **Evaluate** page and select one or more scenario or simulation test cases. Click **Run selected**.
2. In the window that pops up, select the persona you just created from the **Personas** drop-down menu and click **Run**.

## Evaluations and hillclimbing best practices

When building a new agent using
[modular components](https://docs.cloud.google.com/gemini-enterprise-cx/cx-agent-studio/modular-components.md.txt),
create dedicated test cases
for each agent variant you have, for example:

- Voice and chat
- SMS and chat SDK
- Brand A, B and C, and so on

Create additional cases to check for cross-variant instruction leakage.
For example,
chat-specific instructions should not show up for cases run in voice mode,
and vice versa.

Ensure that cases are run against the right agent:

- For modality (chat vs voice) or channels, running the case against the *right deployment* automatically ensures alignment.
- Each deployment encapsulates the modality, model used and channel.
- For builder-defined variable conditionals, inject the variable value when running the case. For example: `brand_name == "Cymbal Retail"` or `brand_name == "Acme Corp"`.

Ask your favorite coding agent to iteratively improve the CX Agent Studio agent
until all test cases meet their target metrics
or any other quality goal.

- Ask your coding agent to reconcile suggested changes from different test cases that impact the same agent instructions. Instruct it to flag tricky conflicts for human review, so that you can provide nuanced input if needed.
- Ask your coding agent to create side-by-side diffs of all agent variants for the changes made. This helps understand and validate the fixes it chose.
- Iterate as needed. The specific nature of these iterations will depend on your CX Agent Studio agent design, coding agent design, model used, and conversation framing.
- Make sure that the coding agent results are accurate by manually validating actual transcript and result samples.
- Instruct your coding agent to find missing scenarios from the hillclimbing exercise and suggest new cases if applicable. Continue iterations as needed.