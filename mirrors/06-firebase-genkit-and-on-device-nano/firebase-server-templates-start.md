---
title_zh: "Firebase 服务端提示词模板快速入门"
title_en: "Get started with server prompt templates"
official_url: "https://firebase.google.com/docs/ai-logic/server-prompt-templates/get-started"
archived_at: "2026-11-25"
source_type: "html_extracted_snapshot"
---

> 原文官方链接：https://firebase.google.com/docs/ai-logic/server-prompt-templates/get-started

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
      Get started with server prompt templates

      Stay organized with collections

      Save and categorize content based on your preferences.

Preview: Using server prompt templates is a
  feature that's in Preview, which means that it isn't subject to any SLA or
  deprecation policy and could change in backwards-incompatible ways.

In each request to a model, you send a prompt and optionally schema and
configurations to control the model's response. When using
Firebase AI Logic, you can send all this information directly from your
client code, or you can specify this information server-side using
server prompt templates.

When using server prompt templates, you store your prompt, schema, and
configurations server-side, and your app's codebase passes from the client to
the server only a key (the template ID) referencing a specific template as well
as the required inputs for that template. Here are some benefits of this
approach:

-
Protect against exposing your prompt client-side

-
Update your prompt and configuration without releasing a new app version

This guide describes how to get started using server prompt templates.

arrow_downward Jump to high-level overview
arrow_downward Jump to detailed instructions

#### Supported models and capabilities

-
Use server prompt templates with any of the
Gemini models that Firebase AI Logic
supports, with the exception of Gemini Live API models.

-
Review the
list of not-yet-supported features.

Note: To use server prompt templates with multi-turn interactions (like chat
and function calling), go through this get started guide so that you're
familiar with how server prompt templates work in a "Hello World" scenario.
Then, learn the
specific guidance for multi-turn interactions.

## High-level overview

Here's the basic workflow for using server prompt templates:

-
Create the template using the guided UI in the
Firebase console.

-
Test the template in a real request using the testing experience in the
Firebase console.

-
Access the template from your app's code using `templateGenerativeModel`.

### Basic format of a server prompt template

For Firebase AI Logic, the
Firebase console
provides a guided UI for you to specify the template's frontmatter and contents.

Server prompt templates use a Dotprompt-based syntax and format.
For more details, see
Template format, syntax, and examples.

The example template below shows the most important components of a template for
an example request to a Gemini model:

```---
model: 'gemini-4-hydrogen'
---

{{role "system"}}
All output must be a clearly structured invoice document.
Use a tabular or clearly delineated list format for line items.

{{role "user"}}
Create an example customer invoice for a customer named {{customerName}}.
```

-
The top section within the triple-dashes contains the model name as well as
optionally any model configuration, input validation, or schema you want to
send in the request. It's written as key-value pairs and is commonly called
YAML frontmatter.

-
The body of the template contains the prompt. It can also optionally include
system instructions and input values (using
Handlebars syntax).

### Use your template in code

Click your Gemini API provider to view provider-specific content
        and code on this page.

        Gemini Developer API
        Agent Platform Gemini API

The example client code below shows how to use the template in your code:

###  Swift

```
// ...

// Initialize the Gemini Developer API backend service.
// Create a `TemplateGenerativeModel` instance.
let model = FirebaseAI.firebaseAI(backend: .googleAI()).templateGenerativeModel()

let customerName = "Jane"

do {
    let response = try await model.generateContent(
        // Specify your template ID
        templateID: "my-first-template-v1-0-0",
        // Provide the values for any input variables required by your template.
        inputs: [
            "customerName": customerName
        ]
    )
    if let text = response.text {
        print("Response Text: \(text)")
    }
} catch {
    print("An error occurred: \(error)")
}
print("\n")

```

###  Kotlin

```
// ...

// Initialize the Gemini Developer API backend service.
// Create a `TemplateGenerativeModel` instance.
val model = Firebase.ai(backend = GenerativeBackend.googleAI()).templateGenerativeModel()

val customerName = "Jane"

val response = model.generateContent(
    // Specify your template ID.
    "my-first-template-v1-0-0",
    // Provide the values for any input variables required by your template.
    mapOf(
        "customerName" to customerName
    )
)

val text = response.text
println(text)

```

###  Java

```
// ...

// Initialize the Gemini Developer API backend service.
// Create a `TemplateGenerativeModel` instance.
TemplateGenerativeModel generativeModel = FirebaseAI.getInstance().templateGenerativeModel();

TemplateGenerativeModelFutures model = TemplateGenerativeModelFutures.from(generativeModel);

String customerName = "Jane";

Future response = model.generateContent(
    // Specify your template ID
    "my-first-template-v1-0-0",
    // Provide the values for any input variables required by your template.
    mapOf("customerName", customerName)
);
addCallback(response,
       new FutureCallback() {
           public void onSuccess(GenerateContentResponse result) {
             System.out.println(result.getText());
           }
           public void onFailure(Throwable t) {
             reportError(t);
           }
    }
executor);

```

###  Web

```
// ...

// Initialize the Gemini Developer API backend service.
const ai = getAI(app, { backend: new GoogleAIBackend() });

// Create a `TemplateGenerativeModel` instance.
const model = getTemplateGenerativeModel(ai);

const customerName = 'Jane';

const result = await model.generateContent({
  // Specify your template ID.
  templateId: 'my-first-template-v1-0-0',
  // Provide the values for any input variables required by your template.
  templateVariables: {
    customerName: customerName,
  },
});

const response = result.response;
const text = response.text();

```

###  Dart

```
// ...

// Initialize the Gemini Developer API backend service.
// Create a `TemplateGenerativeModel` instance.
var _model = FirebaseAI.googleAI().templateGenerativeModel();

var customerName = 'Jane';

var response = await _model.generateContent(
        // Specify your template ID
        'my-first-template-v1-0-0',
        // Provide the values for any input variables required by your template.
        inputs: {
           'customerName': customerName,
        },
      );

var text = response?.text;
print(text);

```

###  Unity

```
// ...

// Initialize the Gemini Developer API backend service.
var firebaseAI = FirebaseAI.GetInstance(FirebaseAI.Backend.GoogleAI());

// Create a `TemplateGenerativeModel` instance.
var model = firebaseAI.GetTemplateGenerativeModel();

var customerName = "Jane";

try
{
   var response = await model.GenerateContentAsync(
      // Specify your template ID.
      "my-first-template-v1-0-0",
      // Provide the values for any input variables required by your template.
      new Dictionary<string, object> {
         { "customerName", customerName },
      }
   );
   Debug.Log($"Response Text: {response.Text}");
}
catch (Exception e) {
  Debug.LogError($"An error occurred: {e.Message}");
}

```

Important: We strongly recommend
using Firebase Remote Config with server prompt templates
so that you can more easily change the template ID and other values in your
request.

## Detailed instructions

This section provides detailed instructions for creating, testing, and using
server prompt templates.

### Before you begin

-
If you haven't already,
complete the getting started guide, which
describes how to set up your Firebase project, connect your app to Firebase,
add the SDK, initialize the backend service for your chosen
Gemini API provider, and create a `GenerativeModel` instance.

-
Make sure you have the required permissions to create and manage
server prompt templates. By default, all these permissions are included in the
Owner role.

View required permissions

- `firebasevertexai.googleapis.com/promptTemplates.create`

- `firebasevertexai.googleapis.com/promptTemplates.get`

- `firebasevertexai.googleapis.com/promptTemplates.update`

- `firebasevertexai.googleapis.com/promptTemplates.delete`

- `firebasevertexai.googleapis.com/promptTemplates.list`

- `firebasevertexai.googleapis.com/promptTemplates.updateLock`

-
If you use the Agent Platform Gemini API (formerly Vertex AI) and if your use case requires
location-based restrictions, we support
advanced workflows for templates.

### Step 1: Create a server prompt template

For most use cases, you create and manage server prompt templates in the
Firebase console.

-
In the Firebase console, go to the AI Services > AI Logic >
Prompt templates tab.

-
Click Create new template, and select a starter template option.

-
These starter templates provide the format and syntax for some common use
cases. No matter which option you select, though, you can completely
change the template to meet your needs.

-
This getting started guide assumes you've selected the
`Input + System Instructions` option.

-
Enter the template's identifiers:

-
Template name: This is a display name for the template (for example,
`My First Template`). It's only visible within Firebase interfaces, like
the Firebase console.

-
Template ID: This must be a unique ID for the template within your
Firebase project (for example,
`my-first-template-v1-0-0`). You'll reference this
ID in the request from your app.

-
We recommend
using a versioning system
for your template IDs.

-
Template IDs can be max 63 characters and can contain lowercase letters,
numbers, and hyphens.

-
Modify the Configuration (frontmatter) section of the template, as
needed.

-
This section must include at minimum a model name, like this:

```---
model: 'gemini-4-hydrogen'
---
```

-
You can also optionally specify the model's configuration and any input &
output controls, etc. For more details and options, see
Template format, syntax, and examples.

-
Modify the Prompt and (as applicable) system instructions section of the
template, as needed.

-
This section must include at minimum the text prompt to send to the model.

```Write a story about a magic backpack.
```

-
You can also create more complex prompts, like the following options.
For more details and options, see
Template format, syntax, and examples.

-
(Optional and as applicable) Specify system instructions using the
`{{role "system"}}` syntax, and the text
prompt using the `{{role "user"}}`
syntax.

-
(Optional) Specify input variables using
Handlebars syntax (like
`{{customerName}}`). You can provide a
default value in the template, but the value of this input variable is
usually passed in the request.

```{{role "system"}}
All output must be a clearly structured invoice document.
Use a tabular or clearly delineated list format for line items.

{{role "user"}}
Create an example customer invoice for a customer named {{customerName}}.
```

### Step 2: Test your template in the Firebase console

The Firebase console provides a testing experience for your template. This
experience lets you see what will happen when your template is used – both the
format of the request as well as the output of an actual request.

-
Click Save template so that you can test your template.

You can always edit or even delete the template later. The only value you
can't change later is the template ID.

-
If your prompt uses input variables, include test values in the Test
input field. For this example:

```  {
    "customerName": "Jane"
  }
```

-
If you have multiple Gemini API providers enabled in your Firebase
project, you can choose which one to use for the test request. If this
option is displayed in the console, select either `Gemini Developer API` or
`Agent Platform Gemini API` (formerly Vertex AI).

Note that this selection only applies to requests submitted through the
Firebase console testing experience. In the actual request from your app,
you specify your chosen Gemini API provider just like you would for any
request.

-
Click the Create formatted test request button.

Review the resulting Formatted test request in the right-side of the
screen, and iterate on any of your template's fields.

Expand to view example formatted test request

```{
  "model": "projects/YOUR_PROJECT_ID/models/gemini-4-hydrogen",
  "contents": [{
    "parts": [{
      "text": "Create an example customer invoice for a customer named Jane"
    }],
    "role": "user"
  }],
  "systemInstruction": {
    "parts": [{
      "text": "All output must be a clearly structured invoice document.\nUse a tabular or clearly delineated list format for line items."
    }]
  }
}
```

-
When you're satisfied with the formatted test request, click the Run
prompt test button.

Review the resulting Test response in the right-side of the screen, and
iterate on any of your template's fields.
Important: Each time you click Run prompt test, it might incur costs
depending on your chosen Gemini API provider and pricing plan.

Expand to view example test response

```{
  "candidates": [{
    "content": {
      "parts": [{
        "text": "```\n--------------------------------------------------------------------------------\n                         **INVOICE**\n--------------------------------------------------------------------------------\n\n**Creative Solutions Inc.**\n123 Business Lane, Suite 100\nAnytown, USA 12345\nPhone: (555) 123-4567\nEmail: info@creativesolutions.com\n\n**INVOICE NO:** INV-2023-001\n**INVOICE DATE:** October 26, 2023\n**DUE DATE:** November 25, 2023\n\n**BILL TO:**\nJane\n456 Client Street, Apt 2B\nAnytown, USA 12346\nPhone: (555) 987-6543\nEmail: jane@example.com\n\n--------------------------------------------------------------------------------\n**ITEM DESCRIPTION**               **QTY**   **UNIT PRICE**   **AMOUNT**\n--------------------------------------------------------------------------------\nWebsite Design Services            1         $800.00          $800.00\nContent Creation (Blog Posts)      4         $120.00          $480.00\nMonthly Hosting \u0026 Maintenance      1         $50.00           $50.00\nConsultation Fee                   2         $75.00           $150.00\n--------------------------------------------------------------------------------\n\n**SUMMARY:**\nSubtotal:                                                     $1,480.00\nSales Tax (8%):                                               $118.40\n--------------------------------------------------------------------------------\n**TOTAL DUE:**                                                **$1,598.40**\n--------------------------------------------------------------------------------\n\n**PAYMENT TERMS:**\nPayment is due within 30 days of the invoice date. Please make checks payable to Creative Solutions Inc. For electronic payments, please contact us for details.\n\nThank you for your business!\n```"
      }],
      "role": "model"
    },
    "finishReason": "STOP",
    "index": 0
  }],
  "usageMetadata": {
    "promptTokenCount": 34,
    "candidatesTokenCount": 418,
    "totalTokenCount": 890,
    "promptTokensDetails": [{
      "modality": "TEXT",
      "tokenCount": 34
    }],
    "thoughtsTokenCount": 438
  },
  "modelVersion": "gemini-4-hydrogen",
  "responseId": "3w4Vad6yF-y1vdIP_q_zgAw",
  "turnToken": "v1:ChczdzRWYWQ2eUYteTF2ZElQX3FfemdBdxIXM3c0VmFkNnlGLXkxdmRJUF9xX3pnQXc"
}
```

-
If you're ready to access the template from your app's code,
lock the template
by clicking the
lock lock icon in the
top-right corner of the template.

-
Click Close to exit the editing experience.

### Step 3: Access your template from your code

Click your Gemini API provider to view provider-specific content
        and code on this page.

        Gemini Developer API
        Agent Platform Gemini API

A request using a server prompt template looks similar to other requests, with
the following adjustments:

- Use a `templateGenerativeModel`.

- Provide the template ID.

- Provide the values of any variable inputs required by your template.

Note that after creating or updating your template, you may need to wait a
couple minutes for the template to propagate across Firebase servers before
accessing it from your code.

###  Swift
Create a `templateGenerativeModel` instance to use a template in your request.

```
// ...

// Initialize the Gemini Developer API backend service.
// Create a `TemplateGenerativeModel` instance.
let model = FirebaseAI.firebaseAI(backend: .googleAI()).templateGenerativeModel()

let customerName = "Jane"

do {
    let response = try await model.generateContent(
        // Specify your template ID
        templateID: "my-first-template-v1-0-0",
        // Provide the values for any input variables required by your template.
        inputs: [
            "customerName": customerName
        ]
    )
    if let text = response.text {
        print("Response Text: \(text)")
    }
} catch {
    print("An error occurred: \(error)")
}
print("\n")

```

###  Kotlin
Create a `templateGenerativeModel` instance to use a template in your request.

```
// ...

// Initialize the Gemini Developer API backend service.
// Create a `TemplateGenerativeModel` instance.
val model = Firebase.ai(backend = GenerativeBackend.googleAI()).templateGenerativeModel()

val customerName = "Jane"

val response = model.generateContent(
    // Specify your template ID.
    "my-first-template-v1-0-0",
    // Provide the values for any input variables required by your template.
    mapOf(
        "customerName" to customerName
    )
)

val text = response.text
println(text)

```

###  Java
Create a `templateGenerativeModel` instance to use a template in your request.

```
// ...

// Initialize the Gemini Developer API backend service.
// Create a `TemplateGenerativeModel` instance.
TemplateGenerativeModel generativeModel = FirebaseAI.getInstance().templateGenerativeModel();

TemplateGenerativeModelFutures model = TemplateGenerativeModelFutures.from(generativeModel);

String customerName = "Jane";

Future response = model.generateContent(
    // Specify your template ID
    "my-first-template-v1-0-0",
    // Provide the values for any input variables required by your template.
    mapOf("customerName", customerName)
);
addCallback(response,
       new FutureCallback() {
           public void onSuccess(GenerateContentResponse result) {
             System.out.println(result.getText());
           }
           public void onFailure(Throwable t) {
             reportError(t);
           }
    }
executor);

```

###  Web
Create a `templateGenerativeModel` instance to use a template in your request.

```
// ...

// Initialize the Gemini Developer API backend service.
const ai = getAI(app, { backend: new GoogleAIBackend() });

// Create a `TemplateGenerativeModel` instance.
const model = getTemplateGenerativeModel(ai);

const customerName = 'Jane';

const result = await model.generateContent({
  // Specify your template ID.
  templateId: 'my-first-template-v1-0-0',
  // Provide the values for any input variables required by your template.
  templateVariables: {
    customerName: customerName,
  },
});

const response = result.response;
const text = response.text();

```

###  Dart
Create a `templateGenerativeModel` instance to use a template in your request.

```
// ...

// Initialize the Gemini Developer API backend service.
// Create a `TemplateGenerativeModel` instance.
var _model = FirebaseAI.googleAI().templateGenerativeModel();

var customerName = 'Jane';

var response = await _model.generateContent(
        // Specify your template ID
        'my-first-template-v1-0-0',
        // Provide the values for any input variables required by your template.
        inputs: {
           'customerName': customerName,
        },
      );

var text = response?.text;
print(text);

```

###  Unity
Create a `templateGenerativeModel` instance to use a template in your request.

```
// ...

// Initialize the Gemini Developer API backend service.
var firebaseAI = FirebaseAI.GetInstance(FirebaseAI.Backend.GoogleAI());

// Create a `TemplateGenerativeModel` instance.
var model = firebaseAI.GetTemplateGenerativeModel();

var customerName = "Jane";

try
{
   var response = await model.GenerateContentAsync(
      // Specify your template ID.
      "my-first-template-v1-0-0",
      // Provide the values for any input variables required by your template.
      new Dictionary<string, object> {
         { "customerName", customerName },
      }
   );
   Debug.Log($"Response Text: {response.Text}");
}
catch (Exception e) {
  Debug.LogError($"An error occurred: {e.Message}");
}

```

Important: We strongly recommend
using Firebase Remote Config with server prompt templates
so that you can more easily change the template and other values in your
request.

## What's next?

-
Learn about
best practices and considerations
for using server prompt templates.

-
Learn details about the
template format and syntax, along with examples.

-
Learn about managing templates,
including editing, locking, and version control.

-
Learn about
advanced workflows,
like working with templates programmatically using our REST API or deploying
your templates to specific locations.

    Send feedback
