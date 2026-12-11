---
title_zh: "上传动态 Few-Shot 示例"
title_en: "Upload examples to Example Store"
official_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/upload-examples"
raw_source_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/upload-examples.md.txt"
archived_at: "2026-12-11"
source_type: "official_markdown"
---

> Documentation index: https://docs.cloud.google.com/gemini-enterprise-agent-platform/llms.txt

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

After creating an Example Store instance, you can start authoring and uploading examples to
it. There's no limit to the number of examples that you can store in an example
store instance. Examples become available immediately after you upload them to the
Example Store instance.

A few scenarios where you'd need to upload examples include the
following:

- The queries are irrelevant to the existing examples.

- The model struggles with some reasoning.

- The available examples don't cover all the functions, outcomes, or
  reasoning that you expect.

By authoring relevant examples that are in the expected format, you can achieve
the following:

- Improve the ability of the LLM to pay attention to the examples and use them,
  avoiding unexpected changes to response patterns that result from small
  changes to the prompt.

- Reduce the potential negative impact of adding examples for irrelevant queries.

- The LLM performs as expected to similar queries.

If the LLM shows unexpected behavior or reasoning, you can upload a corrected
response to guide the model to follow the expected pattern or reasoning in
subsequent requests.

The samples on this page let you author examples based on LLM output. Authoring
examples based on the output from an LLM has the following advantages
over manually authoring examples:

- Authoring examples based on expected LLM output involves less manual effort.

- By authoring examples based on unexpected LLM behavior, you can directly
  correct failure cases.

- You can author examples based on responses from well-performing models to
  improve the behavior of other models.

## Use examples to improve function calling performance

You can use few-shot examples to improve function calling
performance by demonstrating the following:
\* When a particular function is invoked.

- How to extract the arguments to use in your function call.

- How the model responds based on the response returned by the
  function, or multiple functions in case of multi-step reasoning.

To learn more about function calling, see the [Function calling documentation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tools/function-calling#examples_of_function_calling).

## Prerequisites

Before you use the Python samples on this page, you must install and initialize the
Agent Platform SDK for Example Store in your local Python environment.

1. Run the following command to install the Agent Platform SDK for Example Store.

   ```bash
   pip install --upgrade google-cloud-aiplatform>=1.87.0
   ```
2. Use the following code sample to import and initialize the SDK for Example Store.

   ```python
   import vertexai
   from vertexai.preview import example_stores

   vertexai.init(
     project="PROJECT_ID",
     location="LOCATION"
   )
   ```

   Replace the following:
   - <var translate="no">PROJECT_ID</var>: Your project ID.

   - <var translate="no">LOCATION</var>: Your region. Only `us-central1` is supported.

## Upload examples

Use the following samples to upload examples to an Example Store instance. You can upload
a maximum of five examples per request.

### Python

The following samples let you improve LLM behavior and function calling performance by creating and uploading examples to an Example Store instance, using responses received from an LLM. Before using the following samples, ensure that you've done the following:

<br />

Follow the Python setup instructions in the
[Install the client libraries](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/client-libraries.md.txt) and set
up authentication by using Application Default Credentials.

For more information, see the [Gemini platform Python API reference documentation](https://docs.cloud.google.com/python/docs/reference/aiplatform/latest.md.txt).


### Upload an example based on an expected response

Use the following sample to author and upload a sample in a scenario where the
response from the LLM is in the expected format. This sample lets you send a
request, create an example based on the response, and then upload the example
to an Example Store instance.

```python
from vertexai.preview.example_stores import ContentsExample, StoredContentsExample

client = genai.Client(
    http_options=genai_types.HttpOptions(api_version="v1"),
    vertexai=True,
    project="PROJECT_ID",
    location="LOCATION")

user_content = genai_types.Content(
    role="user",
    parts=[genai_types.Part(text="EXAMPLE_QUERY")],
)

response = client.models.generate_content(
    model="MODEL_NAME",
    user_content,
    config=genai_types.GenerateContentConfig(
      tools=[FUNCTION_OR_FUNCTION_DECLARATION]
    )
  )

# Upload example.
example = {
  "contents_example": {
    "contents": [user_content.to_json_dict()],
    "expected_contents": [
      {"content": response.candidates[0].content.to_json_dict()},
      {"content": EXPECTED_FUNCTION_RESPONSE.to_json_dict()},
      {"content": EXPECTED_FINAL_MODEL_RESPONSE.to_json_dict()},
    ],
  },
  "search_key": user_content.parts[0].text,
}
example_store.upsert_examples(examples=[example])
```

Replace the following:

- <var translate="no">PROJECT_ID</var>: Your project ID.

- <var translate="no">LOCATION</var>: Your region. Only `us-central1` is supported.

- <var translate="no">EXAMPLE_QUERY</var>: The user request or query to the LLM or agent.

- <var translate="no">MODEL_NAME</var>: The model name. For example, `gemini-3.5-flash`.

- <var translate="no">FUNCTION_OR_FUNCTION_DECLARATION</var>: The function or function
  declaration to use in the request. See [the GenAI SDK documentation for Function Calling](https://googleapis.github.io/python-genai/#function-calling) for help in defining a function as a tool.

- <var translate="no">EXPECTED_FUNCTION_RESPONSE</var>: The expected function response (a [`FunctionResponse`object](https://googleapis.github.io/python-genai/genai.html#genai.types.FunctionResponse)) for the expected function call. See [the GenAI SDK documentation for Function Calling](https://googleapis.github.io/python-genai/#function-calling) for help in defining a function response.

- <var translate="no">EXPECTED_FINAL_MODEL_RESPONSE</var>: The expected final model response (a [`Content` object](https://googleapis.github.io/python-genai/genai.html#genai.types.Content)) for the expected function call and response.

### Upload an example to correct an unexpected response

If the LLM doesn't generate the response as expected, you can create an example
based on the corrected response. This helps the LLM follow the expected
reasoning for subsequent requests.

Use the following sample to upload an example with the corrected response to the
Example Store instance.

```python
user_content = genai_types.Content(
    role="user",
    parts=[genai_types.Part(text="EXAMPLE_QUERY")],
)

example = {
  "contents_example": {
    "contents": [user_content.to_json_dict()],
    "expected_contents": [
      {"content": EXPECTED_FUNCTION_CALL.to_json_dict()},
      {"content": EXPECTED_FUNCTION_RESPONSE.to_json_dict()},
      {"content": EXPECTED_FINAL_MODEL_RESPONSE.to_json_dict()},
    ],
  },
  "search_key": user_content.parts[0].text,
}

example_store.upsert_examples(examples=[example])
```

Replace the following:

- <var translate="no">EXAMPLE_QUERY</var>: The user request or query to the LLM or agent.

- <var translate="no">EXPECTED_FUNCTION_CALL</var>: The expected function call (a [`FunctionCall`object](https://googleapis.github.io/python-genai/genai.html#genai.types.FunctionCall)) for the provided user query. See [the GenAI SDK documentation for Function Calling](https://googleapis.github.io/python-genai/#function-calling) for help in defining a function call.

- <var translate="no">EXPECTED_FUNCTION_RESPONSE</var>: The expected function response (a [`FunctionResponse`object](https://googleapis.github.io/python-genai/genai.html#genai.types.FunctionResponse)) for the expected function call. See [the GenAI SDK documentation for Function Calling](https://googleapis.github.io/python-genai/#function-calling) for help in defining a function response.

- <var translate="no">EXPECTED_FINAL_MODEL_RESPONSE</var>: The expected final model response (a [`Content` object](https://googleapis.github.io/python-genai/genai.html#genai.types.Content)) for the expected function call and response.

### REST


To upload a sample to an Example Store instance, send a `POST` request by using the
[`exampleStores.upsertExamples`](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1beta1/projects.locations.exampleStores/upsertExamples.md.txt)
method.


Before using any of the request data,
make the following replacements:

- <var class="edit" scope="PROJECT_ID" translate="no">PROJECT_ID</var>: Your project ID.
- <var class="edit" scope="LOCATION" translate="no">LOCATION</var>: The region where you want to create the example store. The only region supported is `us-central1`.
- <var class="edit" scope="EXAMPLE_STORE_ID" translate="no">EXAMPLE_STORE_ID</var>: The ID of the Example Store instance where you want to upload the example.


HTTP method and URL:

```
POST https://LOCATION-aiplatform.googleapis.com/v1beta1/projects/PROJECT_ID/locations/LOCATION/exampleStores/EXAMPLE_STORE_ID:upsertExamples
```


Request JSON body:

```
{
  "examples": [
      {
          "stored_contents_example": {
              "contents_example": {
                  "contents": [
                      {
                          "role": "user",
                          "parts": [
                              {
                                  "text": "Is there a store in Mountain View, CA that I can visit to try the new Pixel 8 Pro?"
                              }
                          ]
                      }
                  ],
                  "expected_contents": [
                      {
                          "content": {
                              "role": "model",
                              "parts": [
                                  {
                                      "text": ""Yes, there is a store located at 2000 N Shoreline Blvd, Mountain View, CA 94043, US."
                                  }
                              ]
                          }
                      }
                  ]
              },
              "search_key_generation_method": {
                  "last_entry": {}
              }
          }
      }
  ]
}
```

To send your request, choose one of these options:

#### curl

> [!NOTE]
> **Note:** The following command assumes that you have logged in to the `gcloud` CLI with your user account by running [`gcloud init`](https://docs.cloud.google.com/sdk/gcloud/reference/init) or [`gcloud auth login`](https://docs.cloud.google.com/sdk/gcloud/reference/auth/login.md.txt) , or by using [Cloud Shell](https://docs.cloud.google.com/shell/docs.md.txt), which automatically logs you into the `gcloud` CLI . You can check the currently active account by running [`gcloud auth list`](https://docs.cloud.google.com/sdk/gcloud/reference/auth/list.md.txt).


Save the request body in a file named `request.json`,
and execute the following command:

```
curl -X POST \
     -H "Authorization: Bearer $(gcloud auth print-access-token)" \
     -H "Content-Type: application/json; charset=utf-8" \
     -d @request.json \
     "https://LOCATION-aiplatform.googleapis.com/v1beta1/projects/PROJECT_ID/locations/LOCATION/exampleStores/EXAMPLE_STORE_ID:upsertExamples"
```

#### PowerShell

> [!NOTE]
> **Note:** The following command assumes that you have logged in to the `gcloud` CLI with your user account by running [`gcloud init`](https://docs.cloud.google.com/sdk/gcloud/reference/init) or [`gcloud auth login`](https://docs.cloud.google.com/sdk/gcloud/reference/auth/login.md.txt) . You can check the currently active account by running [`gcloud auth list`](https://docs.cloud.google.com/sdk/gcloud/reference/auth/list.md.txt).


Save the request body in a file named `request.json`,
and execute the following command:

```
$cred = gcloud auth print-access-token
$headers = @{ "Authorization" = "Bearer $cred" }

Invoke-WebRequest `
    -Method POST `
    -Headers $headers `
    -ContentType: "application/json; charset=utf-8" `
    -InFile request.json `
    -Uri "https://LOCATION-aiplatform.googleapis.com/v1beta1/projects/PROJECT_ID/locations/LOCATION/exampleStores/EXAMPLE_STORE_ID:upsertExamples" | Select-Object -Expand Content
```

You should receive a JSON response similar to the following, where <var translate="no">EXAMPLE_ID</var>
represents the numerical ID generated for the example.

#### Response

```
{
  "results": [
    {
      "example": {
        "exampleId": "exampleTypes/stored_contents_example/examples/EXAMPLE_ID",
        "storedContentsExample": {
          "searchKey": "Is there a store in Mountain View, CA that I can visit to try the new Pixel 8 Pro?",
          "contentsExample": {
            "contents": [
              {
                "role": "user",
                "parts": [
                  {
                    "text": "Is there a store in Mountain View, CA that I can visit to try the new Pixel 8 Pro?"
                  }
                ]
              }
            ],
            "expectedContents": [
              {
                "content": {
                  "role": "model",
                  "parts": [
                    {
                      "text": ""Yes, there is a store located at 2000 N Shoreline Blvd, Mountain View, CA 94043, US."
                    }
                  ]
                }
              }
            ]
          },
          "searchKeyGenerationMethod": {
            "lastEntry": {}
          }
        }
      }
    }
  ]
}
```

<br />

## What's next

- Learn how to [retrieve examples](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/retrieve-examples.md.txt).