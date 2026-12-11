---
title_zh: "创建 Example Store 实例"
title_en: "Create an Example Store"
official_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/create-examplestore"
raw_source_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/create-examplestore.md.txt"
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

This page shows you how to create a new Example Store instance or reuse an
existing Example Store instance. You can store your examples in an Example Store
when developing your LLM application and dynamically retrieve them to use in
your LLM prompts.

To teach an LLM or an agent using few-shot examples, you must
first create or reuse an Example Store instance for your project and location,
and then upload examples to it.

For each project and location, you can have a
maximum of 50 Example Store instances. After you create an Example Store instance, you
can share it across multiple LLM applications and agents.

There are two ways to provision an Example Store instance:

- **Create a new Example Store instance**: When you create a new Example Store
  instance, you need to specify the embedding model, which Example Store uses to
  determine which examples are relevant to users' queries. Example Store
  supports the following embedding models:

  - `text-embedding-005`

  - `text-multilingual-embedding-002`

  You can't change an embedding model after you create the Example Store
  instance. If you want to use a different embedding model, you must create
  another example store. For more information about text embeddings, see
  [Get text embeddings](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/embeddings/get-text-embeddings).

  <br />

- **Reuse an existing Example Store instance**: Example Store instances are designed to be used by
  multiple agents, so you can access the stored examples across LLM applications.
  You can't change the embedding model when you reuse an existing Example Store
  instance.

## Prerequisites

Before you use the Python samples on this page, install and initialize the
Agent Platform SDK in your local Python environment.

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

## Create an Example Store instance

Use the following samples to create an Example Store instance for a specified project
and location. Note that creating an Example Store instance takes a few minutes.

### Python


Before trying this sample, follow the Python setup instructions in the
[Gemini platform quickstart using
client libraries](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/start/client-libraries).


To authenticate to Gemini platform, set up Application Default Credentials.
For more information, see

[Set up authentication for a local development environment](https://docs.cloud.google.com/docs/authentication/set-up-adc-local-dev-environment.md.txt).

```python
import vertexai
from vertexai.preview import example_stores

vertexai.init(
    project="PROJECT_ID",
    location="LOCATION"
)

my_example_store = example_stores.ExampleStore.create(
    example_store_config=example_stores.ExampleStoreConfig(
        vertex_embedding_model="EMBEDDING_MODEL"
    )
)
```

Replace the following:

- <var class="edit" scope="PROJECT_ID" translate="no">PROJECT_ID</var>: Your project ID.
- <var class="edit" scope="LOCATION" translate="no">LOCATION</var>: The region where you want to create the example store. The only region supported is `us-central1`.
- <var class="edit" scope="EMBEDDING_MODEL" translate="no">EMBEDDING_MODEL</var>: Embedding model that the Example Store instance uses to determine which examples are relevant to users' queries. Example Store supports the following embedding models:
  - `text-embedding-005`
  - `text-multilingual-embedding-002`

### REST


To create an [`ExampleStore`](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1beta1/projects.locations.exampleStores.md.txt)
resource, send a `POST` request by using the
[`exampleStores.create`](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1beta1/projects.locations.exampleStores/create.md.txt)
method.


Before using any of the request data,
make the following replacements:

- <var class="edit" scope="PROJECT_ID" translate="no">PROJECT_ID</var>: Your project ID.
- <var class="edit" scope="LOCATION" translate="no">LOCATION</var>: The region where you want to create the Example Store instance. The only region supported is `us-central1`.
- <var class="edit" scope="DISPLAY_NAME" translate="no">DISPLAY_NAME</var>: The name of the Example Store instance.
- <var class="edit" scope="EMBEDDING_MODEL" translate="no">EMBEDDING_MODEL</var>: Embedding model that the Example Store instance uses to determine which examples are relevant to users' queries. Example Store supports the following embedding models:
  - `textembedding-gecko@003`
  - `text-embedding-004`
  - `text-multilingual-embedding-002`


HTTP method and URL:

```
POST https://LOCATION-aiplatform.googleapis.com/v1beta1/projects/PROJECT_ID/locations/LOCATION/exampleStores
```


Request JSON body:

```
{
  "display_name": "DISPLAY_NAME",
  "example_store_config": {"vertex_embedding_model": EMBEDDING_MODEL}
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
     "https://LOCATION-aiplatform.googleapis.com/v1beta1/projects/PROJECT_ID/locations/LOCATION/exampleStores"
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
    -Uri "https://LOCATION-aiplatform.googleapis.com/v1beta1/projects/PROJECT_ID/locations/LOCATION/exampleStores" | Select-Object -Expand Content
```

You should receive a JSON response similar to the following, where <var translate="no">EXAMPLE_STORE_ID</var>
represents the ID of the Example Store instance.

#### Response

```
{
  "name": "projects/PROJECT_ID/locations/LOCATION/exampleStores/EXAMPLE_STORE_ID/operations/",
  "metadata": {
    "@type": "type.googleapis.com/google.cloud.aiplatform.v1beta1.CreateExampleStoreOperationMetadata",
    "genericMetadata": {
      "createTime": "2024-10-10T02:06:10.417111Z",
      "updateTime": "2024-10-10T02:06:10.417111Z"
    }
  }
}
```

<br />

## Reuse an existing Example Store instance

Use the following sample to reuse an existing Example Store instance for a specified
project and location.

### Python


Before trying this sample, follow the Python setup instructions in the
[Gemini platform quickstart using
client libraries](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/start/client-libraries).


To authenticate to Gemini platform, set up Application Default Credentials.
For more information, see

[Set up authentication for a local development environment](https://docs.cloud.google.com/docs/authentication/set-up-adc-local-dev-environment.md.txt).

```python
import vertexai
from vertexai.preview import example_stores

vertexai.init(
    project="PROJECT_ID",
    location="LOCATION"
)

example_store = example_stores.ExampleStore(
    "EXAMPLE_STORE_NAME")
```

Replace the following:

- <var class="edit" scope="PROJECT_ID" translate="no">PROJECT_ID</var>: Your project ID.
- <var class="edit" scope="LOCATION" translate="no">LOCATION</var>: The region where you want to create the example store. The only region supported is `us-central1`.
- <var class="edit" scope="EXAMPLE_STORE_NAME" translate="no">EXAMPLE_STORE_NAME</var>: Name of the Example Store instance you want to reuse.

<br />

## What's next

- [Upload examples to the Example Store instance.](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/example-store/upload-examples.md.txt)