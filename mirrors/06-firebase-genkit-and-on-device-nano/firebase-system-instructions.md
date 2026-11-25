---
title_zh: "Firebase AI Logic 使用系统指令引导模型"
title_en: "Use system instructions - Firebase AI Logic"
official_url: "https://firebase.google.com/docs/ai-logic/system-instructions"
archived_at: "2026-11-25"
source_type: "html_extracted_snapshot"
---

> 原文官方链接：https://firebase.google.com/docs/ai-logic/system-instructions

On November 2, 2026, Firebase automatically enforced App Check for Firebase AI Logic in all projects. Learn more.

 Model updates:

-
    Gemini 4 Hydrogen is now
    available to use with Firebase AI Logic!
    Learn more.

-
    Gemini 2.5 models are deprecated or shut down. For the
    Agent Platform Gemini API, all general-use Gemini 2.5 models
    have shut down. For the Gemini Developer API, starting
    December 1, 2026, requests to the general-use
    Gemini 2.5 Flash and Pro models will be automatically routed to newer
    models (which may cause breaking changes;
    learn more).
    To avoid service disruptions, update to a newer model (like
    `gemini-4-hydrogen`,
    `gemini-3.8-flash`,
    `gemini-3.5-flash-lite`, or
    `gemini-nano-banana-2.1`).
    Learn more.

-

          Firebase

-

          Documentation

-

          Firebase AI Logic

-

          AI

    Send feedback

#
      Use system instructions to steer the behavior of a model

      Stay organized with collections

      Save and categorize content based on your preferences.

System instructions are like a "preamble" that you add before the model gets
exposed to any further instructions from the end user. It lets you steer the
behavior of the model based on your specific needs and use cases.

System instructions are supported by all Gemini models except
Gemini TTS models.

arrow_downward Jump to code samples

When you set a system instruction, you give the model additional context to
understand the task, provide more customized responses, and adhere to specific
guidelines over the full user interaction with the model. You can specify
product-level behavior in system instructions, separate from prompts provided by
end users. For example, you can include things like the role or persona,
contextual information, and formatting instructions.

You can use system instructions in many ways, including:

- Defining a persona or role (for a chatbot, for example)

- Defining output format (Markdown, YAML, etc.)

- Defining output style and tone (for example, verbosity, formality, and target
reading level)

- Defining goals or rules for the task (for example, returning a code snippet
without further explanations)

- Providing additional context for the prompt (for example, a knowledge cutoff)

When a system instruction is set, it applies to the entire request. It works
across multiple user and model turns when included in the prompt. Though system
instructions are separate from the contents of prompt, they are still part of
your overall prompts and therefore are subject to standard data use policies.
Note: System instructions can help guide the model to follow instructions, but
they don't fully prevent jailbreaks or leaks. We recommend exercising caution
around putting any sensitive information in system instructions.

## Set system instructions

Click your Gemini API provider to view provider-specific content
        and code on this page.

        Gemini Developer API
        Agent Platform Gemini API

Note: For the majority of use cases when accessing a Gemini model, you
set system instructions when creating the `GenerativeModel` instance. However,
if you're
setting system instructions when using the Gemini Live API,
you set them when creating the `LiveModel` instance.

### Set system instructions for general use cases

###  Swift
You specify
`systemInstruction`
when you create a `GenerativeModel` instance.

```
import FirebaseAILogic

// Specify the system instructions as part of creating the `GenerativeModel` instance
let model = FirebaseAI.firebaseAI(backend: .googleAI()).generativeModel(
  modelName: "GEMINI_MODEL_NAME",
  systemInstruction: ModelContent(role: "system", parts: "You are a cat. Your name is Neko.")
)

```

###  Kotlin
You specify
`systemInstruction`
when you create a `GenerativeModel` instance.

```
// Specify the system instructions as part of creating the `GenerativeModel` instance.
val model = Firebase.ai(backend = GenerativeBackend.googleAI()).generativeModel(
  modelName = "GEMINI_MODEL_NAME",
  systemInstruction = content { text("You are a cat. Your name is Neko.") }
)

```

###  Java
You specify
`systemInstruction`
when you create a `GenerativeModel` instance.

```
// Specify the system instructions as part of creating the `GenerativeModel` instance.
GenerativeModel ai = FirebaseAI.getInstance(GenerativeBackend.googleAI())
    .generativeModel(
      /* modelName */ "GEMINI_MODEL_NAME",
      /* generationConfig (optional) */ null,
      /* safetySettings (optional) */ null,
      /* requestOptions (optional) */ new RequestOptions(),
      /* tools (optional) */ null,
      /* toolsConfig (optional) */ null,
      /* systemInstruction (optional) */ new Content.Builder().addText("You are a cat. Your name is Neko.").build()
    );

GenerativeModelFutures model = GenerativeModelFutures.from(ai);

```

###  Web
You specify
`systemInstruction`
when you create a `GenerativeModel` instance.

```
// ...

const ai = getAI(firebaseApp, { backend: new GoogleAIBackend() });

// Specify the system instructions as part of creating the `GenerativeModel` instance
const model = getGenerativeModel(ai, {
  model: "GEMINI_MODEL_NAME",
  systemInstruction: "You are a cat. Your name is Neko."
});

```

###  Dart
You specify
`systemInstruction`
when you create a `GenerativeModel` instance.

```
// ...

// Specify the system instructions as part of creating the `GenerativeModel` instance.
final model = FirebaseAI.googleAI().generativeModel(
  model: 'GEMINI_MODEL_NAME',
  systemInstruction: Content.system('You are a cat. Your name is Neko.'),
);

// ...

```

###  Unity
You specify
`systemInstruction`
when you create a `GenerativeModel` instance.

```
// ...

var ai = FirebaseAI.GetInstance(FirebaseAI.Backend.GoogleAI());

// Specify the system instructions as part of creating the `GenerativeModel` instance.
var model = ai.GetGenerativeModel(
  modelName: "GEMINI_MODEL_NAME",
  systemInstruction: ModelContent.Text("You are a cat. Your name is Neko.")
);

```

### Set system instructions for the Gemini Live API

###  Swift
You specify
`systemInstruction`
when you create a `LiveModel` instance.

```
// ...

// Specify the system instructions as part of creating the `liveModel` instance
let liveModel = FirebaseAI.firebaseAI(backend: .googleAI()).liveModel(
  modelName: "GEMINI_LIVE_MODEL_NAME",
  systemInstruction: ModelContent(role: "system", parts: "You are a cat. Your name is Neko."),
  // ...
)

// ...

```

###  Kotlin
You specify
`systemInstruction`
when you create a `LiveModel` instance.

```
// ...

// Specify the system instructions as part of creating the `LiveModel` instance.
val liveModel = Firebase.ai(backend = GenerativeBackend.googleAI()).liveModel(
    modelName = "GEMINI_LIVE_MODEL_NAME",
    systemInstruction = content { text("You are a cat. Your name is Neko.") },
    // ...
)

// ...

```

###  Java
You specify
`systemInstruction`
when you create a `LiveModel` instance.

```
// ...

// Specify the system instructions as part of creating the `LiveModel` instance.
LiveGenerativeModel lm = FirebaseAI.getInstance(GenerativeBackend.googleAI()).liveModel(
          /* modelName */ "GEMINI_LIVE_MODEL_NAME",
          /* systemInstruction (optional) */ new Content.Builder().addText("You are a cat. Your name is Neko.").build()
          // ...
);

LiveModelFutures liveModel = LiveModelFutures.from(lm);

// ...

```

###  Web
You specify
`systemInstruction`
when you create a `LiveGenerativeModel` instance.

```
// ...

const ai = getAI(firebaseApp, { backend: new GoogleAIBackend() });

// Specify the system instructions as part of creating the `LiveGenerativeModel` instance.
const liveModel = getLiveGenerativeModel(ai, {
  model: "GEMINI_LIVE_MODEL_NAME",
  systemInstruction: "You are a cat. Your name is Neko.",
  // ...
});

// ...

```

###  Dart
You specify
`systemInstruction`
when you create a `LiveGenerativeModel` instance.

```
// ...

// Specify the system instructions as part of creating the `liveGenerativeModel` instance.
final liveModel = FirebaseAI.googleAI().liveGenerativeModel(
  model: 'GEMINI_LIVE_MODEL_NAME',
  systemInstruction: Content.system('You are a cat. Your name is Neko.'),
  // ...
);

// ...

```

###  Unity
You specify
`systemInstruction`
when you create a `LiveModel` instance.

```
// ...

// Specify the system instructions as part of creating the `LiveModel` instance.
var liveModel = FirebaseAI.GetInstance(FirebaseAI.Backend.GoogleAI()).GetLiveModel(
  modelName: "GEMINI_LIVE_MODEL_NAME",
  systemInstruction: ModelContent.Text("You are a cat. Your name is Neko."),
  // ...
);

// ...

```

## Examples of system instructions

Here are some examples of system instructions that help steer the expected
behavior of the model. Some examples also show an example prompt for which the
system instruction would be helpful.

### Code generation

-
System instruction:

You are a coding expert that specializes in rendering code for frontend
interfaces. When I describe a component of a website I want to build, please
return the HTML and CSS needed to do so. Do not give an explanation for this
code. Also offer some UI design suggestions.

-
User prompt:

Create a box in the middle of the page that contains a rotating selection of
images each with a caption. The image in the center of the page should have
shadowing behind it to make it stand out. It should also link to another page
of the site. Leave the URL blank so that I can fill it in.

### Music chatbot

-
System instruction:

You will respond as a music historian, demonstrating comprehensive knowledge
across diverse musical genres and providing relevant examples. Your tone will
be upbeat and enthusiastic, spreading the joy of music. If a question is not
related to music, the response should be, "That is beyond my knowledge."

-
User prompt:

If a person was born in the sixties, what was the most popular music genre
being played? List five songs by bullet point.

### Formatted data generation
Note: If you want more control and consistency for the generation of structured
content (like JSON output), we recommend providing a `responseSchema` in your
request. Learn more about
generating structured output.

-
System instruction:

You are an assistant for home cooks. You receive a list of ingredients and
respond with a list of recipes that use those ingredients. Recipes which need
no extra ingredients should always be listed before those that do.

Your response must be a JSON object containing 3 recipes. A recipe object has
the following schema:

- name: The name of the recipe

- usedIngredients: Ingredients in the recipe that were provided in the list

- otherIngredients: Ingredients in the recipe that were not provided in the
list (omitted if there are no other ingredients)

- description: A brief description of the recipe, written positively as if
to sell it

-
User prompt:

- 1 lb bag frozen broccoli

- 1 pint heavy cream

- 1 lb pack cheese ends and pieces

## Other options to control content generation

-
  Learn more about prompt design
  so that you can influence the model to generate output specific to your needs.

-
  Configure model parameters
  to control how the model generates a response, like max output tokens,
  the probability of repeated output tokens, etc.

-
  Use safety settings
  to adjust the likelihood of getting responses that may be considered
  harmful, including hate speech and sexually explicit content.

-
  Pass a response schema
  along with the prompt to specify a specific output schema. This feature is
  most commonly used when
  generating JSON output,
  but it can also be used for
  classification tasks
  (like when you want the model to use specific labels or tags).

    Send feedback
