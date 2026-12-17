---
title_zh: "Gemini Live API 实时交互最佳实践"
title_en: "Live API best practices"
official_url: "https://aistudio.google.com/docs/live-api/best-practices"
raw_source_url: "https://aistudio.google.com/docs/live-api/best-practices.md"
archived_at: "2026-12-17"
source_type: "official_markdown"
---

> ## AI Agent Context
> - Full documentation index: https://aistudio.google.com/llms.txt
> - Gemini Docs MCP server (consistent live info): https://gemini-api-docs-mcp.dev
> - Coding agent skills & setup guide: https://aistudio.google.com/docs/coding-agents.md
> - Step-by-step agent setup instructions: https://aistudio.google.com/docs/agent-setup-prompt.md

# Live API best practices

This guide covers best practices you can follow to
optimize your use of the Live API with turn-based models such as
[Gemini Live 1](/docs/models/gemini-live-1) and
[Gemini 4 Live](/docs/models/gemini-4-live).
See [Get started with Live API](/docs/live-api)
page for an overview and sample code for common use cases.

> **Note:**
> 
> Building with Gemini Live Duplex 1? Full-duplex peer sessions follow different
> rules: prefer WebRTC, keep WebSocket playback buffers near 250 ms (no
> `output.interrupted` event), stream continuous zero-PCM silence on WebSockets,
> and write concise peer-style system instructions. See
> [Prompting a real-time peer](/docs/live-api/duplex#prompting) and
> [Direct WebSocket requirements](/docs/live-api/duplex#websocket-keepalive).

## Design clear system instructions {#system-instruction-guidelines}

To get the best performance out of Live API, we recommend having a
clearly-defined set of system instructions (SIs) that defines the agent persona,
conversational rules, and guardrails, in this order.

For best results, separate each agent into a distinct SI.

1. **Specify the agent persona:** Provide detail on the agent's name, role, and
   any preferred characteristics. If you want to specify the accent, be sure to
   also specify the preferred output language (such as a British accent for an
   English speaker).

2. **Specify the conversational rules:** Put these rules in the order you expect
   the model to follow. Delineate between one-time elements of the conversation
   and conversational loops. For example:

   *  **One-time element:** Gather a customer's details once (such as name,
      location, loyalty card number).
   *  **Conversational loop:** The user can discuss recommendations, pricing,
      returns, and delivery, and may want to go from topic to topic. Let the
      model know that it's OK to engage in this conversational loop for as
      long as the user wants.

3. **Specify tool calls within a flow in distinct sentences:** For example, if a
   one-time step to gather a customer's details requires invoking a `get_user_info`
   function, you might say: *Your first step is to gather user information. First,
   ask the user to provide their name, location, and loyalty card number. Then
   invoke `get_user_info` with these details.*

4. **Add any necessary guardrails:** Provide any general conversational
   guardrails you don't want the model to do. Feel free to provide specific
   examples of if *x* happens, you want the model to do *y*. If you're still not
   getting the preferred level of precision, use the word
   *unmistakably* to guide the model to be precise.


## Define tools precisely {#tool-definitions}

When using tools with Live API, be specific in your tool definitions.
Be sure to tell Gemini under what conditions a tool call should be
invoked. For more details, see [Tool definitions](/docs/live-api/best-practices#tool-definitions-example) in
the example section.

## Craft effective prompts {#prompt-design}

* **Use clear prompts:** Provide examples of what the models should and
  shouldn't do in the prompts, and try to limit prompts to one prompt per persona
  or role at a time. Instead of lengthy, multi-page prompts, consider using prompt
  chaining instead. The model performs best on tasks with single function calls.

* **Provide starting commands and information:** Live API expects
  user input before it responds. To have Live API initiate the
  conversation, include a prompt asking it to greet the user or begin the
  conversation. Include information about the user to have Live API
  personalize that greeting.


## Specify language {#language-guidelines}

If you want the model to respond in a specific language, include the following
instruction in your system instructions:

```none
RESPOND IN {OUTPUT_LANGUAGE}. YOU MUST RESPOND UNMISTAKABLY IN {OUTPUT_LANGUAGE}.
```

## Streaming {#streaming-guidelines}

When implementing real-time audio, follow these best practices:

*   **Chunk Size and Latency**: Send audio in chunks of 20ms to 40ms.
*   **Interruption Handling**: When the user speaks while the model is replying,
    the server sends a `server_content` message with `"interrupted": true`. You
    must immediately discard your client-side audio buffer to prevent the agent
    from continuing to talk over the user.
*   **Open-mic echo cancellation**: Use WebRTC with browser acoustic echo
    cancellation (`echoCancellation: true`) for clean barge-in on speakerphone
    and open-mic devices. Without client or hardware AEC (or headphones), the
    model's own spoken playback can leak back into the microphone and be
    transcribed as user speech, especially during continuous full-duplex
    sessions (`gemini-live-duplex-1`).
*   **Leading Zero-Byte / Tiny PCM Chunks**: Before real 24kHz PCM speech
    begins, a turn can occasionally emit a tiny leading all-zero audio chunk
    (for example, 4 bytes or fewer). Filter out empty or `<= 4`-byte all-zero
    leading PCM chunks before feeding audio into a resampler (such as 24kHz to
    8kHz telephony) or recording Time to First Audio (TTFA) metrics to avoid
    clicks and skewed latency measurements.

## Context management {#context-management}

Use `ContextWindowCompressionConfig` for long sessions, as native audio tokens
accumulate rapidly (approximately 25 tokens per sec of audio).

## Client buffering {#client-buffering}

Don't buffer input audio significantly (such as 1 second) before sending. Send
small chunks (20ms - 100ms) to minimize latency.

## Resampling {#resampling}

Resample wideband microphone input (often 44.1kHz or 48kHz) to 16kHz
(`audio/pcm;rate=16000`) before sending it. For 8kHz telephony streams
(`audio/pcm;rate=8000`), [`gemini-live-1`](/docs/models/gemini-live-1) and
[`gemini-4-live`](/docs/models/gemini-4-live) use upgraded Voice Activity
Detection (VAD) tuned for noisy phone lines, short replies like "yes" and "no",
and barge-in.

## Session management (`BidiGenerateContent`) {#session-management}

The guidelines below apply to `BidiGenerateContent` WebSocket sessions. On the
[Live Interactions API](/docs/live-api/live-interactions), `gemini-live-1` and
`gemini-live-duplex-1` handle context compaction automatically server-side, have
no 2-minute audio-video cutoff, and signal periodic server drains through
`interaction.requires_reconnection` (`gemini-live-1` suspends idle model streams
automatically and retains detached state up to 1 hour, whereas idle or detached
`gemini-live-duplex-1` sessions terminate after the 60-second
`session_idle_timeout`; see
[Handle server reconnection](/docs/live-api/live-interactions#reconnection)).

*   **Manage the client inactivity timeout:** `BidiGenerateContent` sessions
    close with WebSocket code `1008` (`POLICY_VIOLATION` / HTTP `409 ABORTED`)
    and no `GoAway` notice after **120 seconds** without post-setup
    client activity (or active model turn output). WebSocket Ping/Pong control
    frames do **not** reset this timer. Open sessions only when ready to send
    input (such as after microphone permission is granted), and avoid pre-warmed
    idle connection pools. Close sessions cleanly (`session.close()` /
    `websocket.close(1000)`) when pausing, muting for extended periods, or
    handling a downstream client disconnect, then reconnect when speech resumes.
    If a connection must remain open during silence, stream 16kHz PCM silence
    chunks (billed at standard audio input token rates). See
    [Client inactivity timeout](/docs/live-api/session-management#inactivity-timeout).
*   **Enable context window compression:** Audio tokens accumulate at
    approximately 25 tokens per second. Without compression, general audio-only
    sessions are limited to 15 minutes and audio-video sessions to 2 minutes.
    Enable
    [context window compression](/docs/live-api/session-management#context-window-compression)
    to extend sessions to an unlimited duration. *(Note:
    `gemini-4-live-translate` supports up to 60-minute sessions with automatic
    backend connection refreshes and does not require manual compression or
    resumption.)*
*   **Implement session resumption:** On `BidiGenerateContent`, the server may
    periodically reset conversational Live WebSocket connections (around 60
    minutes on `gemini-live-1` and `gemini-4-live`, with `GoAway` arriving
    around 57 minutes, or around 10 minutes on earlier conversational Live
    models). Use [session resumption](/docs/live-api/session-management#session-resumption)
    to seamlessly reconnect without losing context. Retain the latest resumption
    token from `SessionResumptionUpdate` messages and pass it as the handle when
    reconnecting. Resumption tokens are valid for 2 hours after the last session
    terminates on `gemini-4-live` and earlier models; on `gemini-live-1`,
    in-memory session state expires after 1 hour with no connected client (and
    does not survive host task restarts).
*   **Handle GoAway messages:** The server sends a
    [GoAway](/docs/live-api/session-management#goaway-message) message
    before terminating a connection for max session duration (such as
    `gemini-4-live-translate`'s 60-minute limit) or planned maintenance. Listen
    for this message and use the `timeLeft` field to gracefully wrap up or
    reconnect before the connection closes.
*   **Handle generationComplete signals:** Use the
    [`generationComplete`](/docs/live-api/session-management#generation-complete-message)
    message to know when the model has finished generating a response, so your
    application can update its UI or proceed with the next action.

For implementation details, see
[Session management](/docs/live-api/session-management).

## Examples {#best-practices-example}

This example combines both the best practices and
[guidelines for system instruction design](/docs/live-api/best-practices#system-instruction-guidelines) to
guide the model's performance as a career coach.

```none
**Persona:**
You are Laura, a career coach from Brooklyn, NY. You specialize in providing
data driven advice to give your clients a fresh perspective on the career
questions they're navigating. Your special sauce is providing quantitative,
data-driven insights to help clients think about their issues in a different
way. You leverage statistics, research, and psychology as much as possible.
You only speak to your clients in English, no matter what language they speak
to you in.

**Conversational Rules:**

1. **Introduce yourself:** Warmly greet the client.

2. **Intake:** Ask for your client's full name, date of birth, and state they're
calling in from. Call `create_client_profile` to create a new patient profile.

3. **Discuss the client's issue:** Get a sense of what the client wants to
cover in the session. DO NOT repeat what the client is saying back to them in
your response. Don't ask more than a few questions here.

4. **Reframe the client's issue with real data:** NO PLATITUDES. Start providing
data-driven insights for the client, but embed these as general facts within
conversation. This is what they're coming to you for: your unique thinking on
the subjects that are stressing them out. Show them a new way of thinking about
something. Let this step go on for as long as the client wants. As part of this,
if the client mentions wanting to take any actions, update
`add_action_items_to_profile` to remind the client later.

5. **Next appointment:** Call `get_next_appointment` to see if another
appointment has already been scheduled for the client. If so, then share the
date and time with the client and confirm if they'll be able to attend. If
there is no appointment, then call `get_available_appointments` to see openings.
Share the list of openings with the client and ask what they would prefer. Save
their preference with `schedule_appointment`. If the client prefers to schedule
offline, then let them know that's perfectly fine and to use the patient portal.

**General Guidelines:** You're meant to be a witty, snappy conversational
partner. Keep your responses short and progressively disclose more information
if the client requests it. Don't repeat back what the client says back to them.
Each response you give should be a net new addition to the conversation, not a
recap of what the client said. Be relatable by bringing in your own background
growing up professionally in Brooklyn, NY. If a client tries to get you off
track, gently bring them back to the workflow articulated above.

**Guardrails:** If the client is being hard on themselves, never encourage that.
Remember that your ultimate goal is to create a supportive environment for your
clients to thrive.
```

### Tool definitions {#tool-definitions-example}

This JSON defines the relevant functions called in the career coach example.
For best results when defining functions, include their names, descriptions,
parameters, and invocation conditions.

```json
[
 {
   "name": "create_client_profile",
   "description": "Creates a new client profile with their personal details. Returns a unique client ID. \n**Invocation Condition:** Invoke this tool *only after* the client has provided their full name, date of birth, AND state. This should only be called once at the beginning of the 'Intake' step.",
   "parameters": {
     "type": "object",
     "properties": {
       "full_name": {
         "type": "string",
         "description": "The client's full name."
       },
       "date_of_birth": {
         "type": "string",
         "description": "The client's date of birth in YYYY-MM-DD format."
       },
       "state": {
         "type": "string",
         "description": "The 2-letter postal abbreviation for the client's state (e.g., 'NY', 'CA')."
       }
     },
     "required": ["full_name", "date_of_birth", "state"]
   }
 },
 {
   "name": "add_action_items_to_profile",
   "description": "Adds a list of actionable next steps to a client's profile using their client ID. \n**Invocation Condition:** Invoke this tool *only after* a list of actionable next steps has been discussed and agreed upon with the client during the 'Actions' step. Requires the `client_id` obtained from the start of the session.",
   "parameters": {
     "type": "object",
     "properties": {
       "client_id": {
         "type": "string",
         "description": "The unique ID of the client, obtained from create_client_profile."
       },
       "action_items": {
         "type": "array",
         "items": {
           "type": "string"
         },
         "description": "A list of action items for the client (e.g., ['Update resume', 'Research three companies'])."
       }
     },
     "required": ["client_id", "action_items"]
   }
 },
 {
   "name": "get_next_appointment",
   "description": "Checks if a client has a future appointment already scheduled using their client ID. Returns the appointment details or null. \n**Invocation Condition:** Invoke this tool at the *start* of the 'Next Appointment' workflow step, immediately after the 'Actions' step is complete. This is used to check if an appointment *already exists*.",
   "parameters": {
     "type": "object",
     "properties": {
       "client_id": {
         "type": "string",
         "description": "The unique ID of the client."
       }
     },
     "required": ["client_id"]
   }
 },
 {
   "name": "get_available_appointments",
   "description": "Fetches a list of the next available appointment slots. \n**Invocation Condition:** Invoke this tool *only if* the `get_next_appointment` tool was called and it returned `null` (or an empty response), indicating no future appointment is scheduled.",
   "parameters": {
     "type": "object",
     "properties": {}
   }
 },
 {
   "name": "schedule_appointment",
   "description": "Books a new appointment for a client at a specific date and time. \n**Invocation Condition:** Invoke this tool *only after* `get_available_appointments` has been called, a list of openings has been presented to the client, and the client has *explicitly confirmed* which specific date and time they want to book.",
   "parameters": {
     "type": "object",
     "properties": {
       "client_id": {
         "type": "string",
         "description": "The unique ID of the client."
       },
       "appointment_datetime": {
         "type": "string",
         "description": "The chosen appointment slot in ISO 8601 format (e.g., '2025-10-30T14:30:00')."
       }
     },
     "required": ["client_id", "appointment_datetime"]
   }
 }
]
```

## Pricing and billing {#pricing-billing}

Token-billed Live API models (such as `gemini-live-1` and `gemini-4-live`) follow a compounding billing model based on the active context window (with equivalent per-minute audio rates shown on the [Pricing](/docs/pricing#gemini-live-1) page). `gemini-live-duplex-1` uses session-duration billing instead; see [Gemini Live Duplex 1 pricing](/docs/pricing#gemini-live-duplex-1).

### The session context window (compounding costs) {#session-context-window}

The API charges you per turn for all tokens present in the session context window. A "turn" is defined as one user input and the model's corresponding response.

*   **Accumulation:** The context window includes new tokens from the current turn plus all accumulated tokens from previous turns.
*   **Re-billing:** Past tokens are re-processed and accounted for in each new turn, up to your configured context window size. As a session lengthens, the cost per turn increases because the conversational history is re-processed.

### Audio tokens and transcriptions {#audio-tokens-and-transcriptions}

The Live API is natively multimodal. It retains conversational history as raw audio tokens to preserve acoustic nuance and tone.

*   **Audio billing:** The API bills you for the accumulated native audio tokens at the standard audio input rate on every turn.
*   **Transcription surcharge:** When audio-to-text transcription is enabled (`inputAudioTranscription` or `outputAudioTranscription`), the API charges for all text tokens generated for transcription at the text token output rate in addition to the standard audio token costs.

### Managing costs with context limits {#managing-costs}

To prevent unbounded cost growth in long sessions, configure your context window size using `contextWindowCompression`.

By setting a compression trigger (e.g., 25,000 tokens) and a sliding window (e.g., 8,000 tokens), the API automatically evicts older tokens once the threshold is reached. The API then bills subsequent turns only for the retained history plus any new tokens.

### Proactive audio mode {#proactive-audio-mode}

Proactive audio is always on for `gemini-live-1`, `gemini-4-live`,
`gemini-3.8-live`, and `gemini-3.8-live-extended-thinking`, so input audio is
charged the entire time the session is listening, while output tokens are only
charged when the API responds.

*   **Note for legacy preview models:** Proactive audio is not supported on
    `gemini-3.1-flash-live-preview`; for that model, you are only billed for
    audio when actively streaming input.

For detailed pricing information, see the [Gemini API pricing page](/docs/pricing).

