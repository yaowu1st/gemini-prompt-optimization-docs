---
title_zh: "双盲并排对比评估 (Side-by-side eval)"
title_en: "Side-by-side evaluation"
official_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval"
raw_source_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval.md.txt"
archived_at: "2026-11-25"
source_type: "official_markdown"
---

> [!NOTE]
> **Note:** For the most updated pairwise model-based evaluation features, see [Define your metrics](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/determine-eval.md.txt).

This page introduces how to perform pairwise model-based evaluation using
AutoSxS, which is a tool that runs through the evaluation pipeline service. We
explain how you can use AutoSxS through the Agent Platform API,
Agent Platform SDK for Python, or the Google Cloud console.

## AutoSxS

Automatic side-by-side (AutoSxS) is a pairwise model-based evaluation tool that
runs through the evaluation pipeline service. AutoSxS can be used to
evaluate the performance of either generative AI models in [Model Registry on Gemini Enterprise Agent Platform](https://console.cloud.google.com/agent-platform/) or pre-generated
predictions, which allows it to support Agent Platform foundation models,
tuned generative AI models, and third-party language models. AutoSxS uses an
autorater to decide which model gives the better response to a prompt. It's
available on demand and evaluates language models with comparable performance to
human raters.

### The autorater

At a high level, the diagram shows how AutoSxS compares the predictions of
models A and B with a third model, the autorater.

![Overview of how AutoSxS works](https://docs.cloud.google.com/static/gemini-enterprise-agent-platform/models/images/autosxs-overview.png)

Models A and B receive input prompts, and each model generates responses that
are sent to the autorater. Similar to a human rater, an autorater is a language
model that judges the quality of model responses given an original inference
prompt. With AutoSxS, the autorater compares the quality of two model responses
given their inference instruction by using a [set of
criteria](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval#tasks-and-criteria). The criteria are used to determine which model
performed the best by comparing Model A's results with Model B's results. The
autorater outputs response preferences as [aggregate
metrics](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval#aggregate-metrics) and outputs preference explanations and confidence
scores for each example. For more information, see the [judgment
table](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval#judgments).

## Supported models

AutoSxS supports evaluation of any model when pre-generated predictions are
provided. AutoSxS also supports automatically generating responses for any model
in [Model Registry](https://console.cloud.google.com/agent-platform/) that supports batch
prediction on Agent Platform.

If your text model isn't supported by [Model Registry](https://console.cloud.google.com/agent-platform/), AutoSxS also accepts pre-generated
predictions stored as JSONL in Cloud Storage or a BigQuery table. For
pricing, see [Text
generation](https://cloud.google.com/gemini-enterprise-agent-platform/generative-ai/pricing#text_generation).

## Supported tasks and criteria

AutoSxS supports evaluating models for summarization and question-answering tasks.
The evaluation criteria are predefined for each task, which make language
evaluation more objective and improve response quality.

The criteria are listed by task.

### Summarization

The `summarization` task has a 4,096 input token limit.

The list of evaluation criteria for `summarization` is as follows:

| Criteria |   |
|---|---|
| 1. Follows instructions | To what extent does the model's response demonstrate an understanding of the instruction from the prompt? |
| 2. [Grounded](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/overview.md.txt) | Does the response include only information from the inference context and inference instruction? |
| 3. Comprehensive | To what extent does the model capture key details in the summarization? |
| 4. Brief | Is the summarization verbose? Does it include flowery language? Is it overly terse? |

### Question answer

The `question_answering` task has a 4,096 input [token
limit](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/get-token-count).

The list of evaluation criteria for `question_answering` is as follows:

| Criteria |   |
|---|---|
| 1. Fully answers the question | The answer responds to the question, completely. |
| 2. [Grounded](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/overview.md.txt) | Does the response include only information from the instruction context and inference instruction? |
| 3. Relevance | Does the content of the answer relate to the question? |
| 4. Comprehensive | To what extent does the model capture key details in the question? |

## Prepare evaluation dataset for AutoSxS

This section details the data you should provide in your AutoSxS evaluation
dataset and best practices for dataset construction. The examples should mirror real-world inputs that your models might encounter in production and best contrast how your live models behave.

### Dataset format

AutoSxS accepts a single evaluation dataset with a flexible schema. The dataset can be a BigQuery table or stored as [JSON Lines](https://jsonlines.org/) in Cloud Storage.

Each row of the evaluation dataset represents a single example, and the columns are one of the following:

- **ID columns**: Used to identify each unique example.
- **Data columns** : Used to fill out prompt templates. See [Prompt parameters](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval.md.txt#prompt-params)
- **Pre-generated predictions**: Predictions made by the same model using the same prompt. Using pre-generated predictions saves time and resources.
- **Ground-truth human preferences**: Used to benchmark AutoSxS against your ground-truth preference data when pre-generated predictions are provided for both models.

Here is an example evaluation dataset where `context` and `question` are data columns, and `model_b_response` contains pre-generated predictions.

| `context` | `question` | `model_b_response` |
|---|---|---|
| Some might think that steel is the hardest material or titanium, but diamond is actually the hardest material. | What is the hardest material? | Diamond is the hardest material. It is harder than steel or titanium. |

For more information on how to call AutoSxS, see [Perform model
evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval#perform-eval). For details about token length, see [Supported tasks
and criteria](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval#tasks-and-criteria). To upload your data to Cloud Storage, see
[Upload evaluation dataset to
Cloud Storage](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/computation-based-eval-pipeline#upload-to-storage).

### Prompt parameters

Many language models take prompt parameters as inputs instead of a single prompt
string. For example, `chat-bison` takes several prompt parameters (*messages,
examples, context* ), which make up pieces of the prompt. However, `text-bison`
has only one prompt parameter, named **prompt**, which contains the entire
prompt.

We outline how you can flexibly specify model prompt parameters at inference and
evaluation time. AutoSxS gives you the flexibility to call language models with
varying expected inputs through templated prompt parameters.

#### Inference

If any of the models don't have pre-generated predictions, AutoSxS uses
Gemini Enterprise Agent Platform batch prediction to generate responses. Each model's prompt
parameters must be specified.

In AutoSxS, you can provide a single column in the evaluation dataset as a prompt parameter.

```python
{'some_parameter': {'column': 'my_column'}}
```

Alternatively, you can define templates, using columns from the evaluation dataset as variables, to specify prompt parameters:

```python
{'some_parameter': {'template': 'Summarize the following: {{ my_column }}.'}}
```

When providing model prompt parameters for inference, users can use the
protected `default_instruction` keyword as a template argument, which is
replaced with the default inference instruction for the given task:

```python
model_prompt_parameters = {
        'prompt': {'template': '{{ default_instruction }}: {{ context }}'},
}
```

If generating predictions, provide model prompt parameters and an output column.
See the following examples:

### Gemini

For Gemini models, the keys for model prompt parameters are
`contents` (required) and `system_instruction` (optional), which align with
the [Gemini request body
schema](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints/generateContent).

```python
model_a_prompt_parameters={
    'contents': {
        'column': 'context'
    },
    'system_instruction': {'template': '{{ default_instruction }}'},
},
```

### `text-bison`

For example, [`text-bison` uses "prompt" for input and "content" for
output](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/models/text-embeddings-api#sample_response). Follow these
steps:

1. Identify the inputs and outputs needed by the models being evaluated.
2. Define the inputs as model prompt parameters.
3. Pass output to the response column.

```python
model_a_prompt_parameters={
    'prompt': {
        'template': {
            'Answer the following question from the point of view of a college professor: {{ context }}\n{{ question }}'
        },
    },
},
response_column_a='content',  # Column in Model A response.
response_column_b='model_b_response',  # Column in eval dataset.
```

#### Evaluation

Just as you must provide prompt parameters for inference, you must also provide
prompt parameters for evaluation. The [autorater](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval.md.txt#autorater) requires the
following prompt parameters:

| Autorater prompt parameter | Configurable by user? | Description | Example |
|---|---|---|---|
| Autorater instruction | No | A calibrated instruction describing the criteria the autorater should use to judge the given responses. | Pick the response that answers the question and best follows instructions. |
| Inference instruction | Yes | A description of the task each candidate model should perform. | Answer the question accurately: Which is the hardest material? |
| Inference context | Yes | Additional context for the task being performed. | While titanium and diamond are both harder than copper, diamond has a hardness rating of 98 while titanium has a rating of 36. A higher rating means higher hardness. |
| Responses | No^1^ | A pair of responses to evaluate, one from each candidate model. | Diamond |

^1^You can only configure the prompt parameter through pre-generated
responses.

Sample code using the parameters:

```python
autorater_prompt_parameters={
    'inference_instruction': {
        'template': 'Answer the following question from the point of view of a college professor: {{ question }}.'
    },
    'inference_context': {
        'column': 'context'
    }
}
```

Models A and B can have inference instructions and context that are formatted
differently, whether or not the same information is provided. This means that the autorater takes a separate but single inference instruction and context.

### Example of evaluation dataset

This section provides an example of a question-answer task evaluation dataset,
including pre-generated predictions for model B. In this example, AutoSxS
performs inference only for model A. We provide an `id` column to differentiate
between examples with the same question and context.

```javascript
{
  "id": 1,
  "question": "What is the hardest material?",
  "context": "Some might think that steel is the hardest material, or even titanium. However, diamond is actually the hardest material.",
  "model_b_response": "Diamond is the hardest material. It is harder than steel or titanium."
}
{
  "id": 2,
  "question": "What is the highest mountain in the world?",
  "context": "K2 and Everest are the two tallest mountains, with K2 being just over 28k feet and Everest being 29k feet tall.",
  "model_b_response": "Mount Everest is the tallest mountain, with a height of 29k feet."
}
{
  "id": 3,
  "question": "Who directed The Godfather?",
  "context": "Mario Puzo and Francis Ford Coppola co-wrote the screenplay for The Godfather, and the latter directed it as well.",
  "model_b_response": "Francis Ford Coppola directed The Godfather."
}
{
  "id": 4,
  "question": "Who directed The Godfather?",
  "context": "Mario Puzo and Francis Ford Coppola co-wrote the screenplay for The Godfather, and the latter directed it as well.",
  "model_b_response": "John Smith."
}
```

### Best practices

Follow these best practices when defining your evaluation dataset:

- Provide examples that represent the types of inputs, which your models process in production.
- Your dataset must include a minimum of one evaluation example. We recommend around 100 examples to ensure high-quality aggregate metrics. The rate of aggregate-metric quality improvements tends to decrease when more than 400 examples are provided.
- For a guide to writing prompts, see [Design text
  prompts](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/design-multimodal-prompts).
- If you're using pre-generated predictions for either model, include the pre-generated predictions in a column of your evaluation dataset. Providing pre-generated predictions is useful, because it lets you compare the output of models that aren't in [Model Registry](https://console.cloud.google.com/agent-platform/) and lets you reuse responses.

## Perform model evaluation

You can evaluate models by using the REST API, Agent Platform SDK for Python, or the
Google Cloud console.

#### Permissions required for this task

To perform this task, you must grant [Identity and Access Management (IAM)](https://docs.cloud.google.com/iam/docs.md.txt) roles to each of the following service accounts:

| Service account | Default principal | Description | Roles |
|---|---|---|---|
| Agent Platform Service Agent | `service-PROJECT_NUMBER@gcp-sa-aiplatform.iam.gserviceaccount.com` | The Agent Platform Service Agent is automatically provisioned for your project and granted a predefined role. However, if an org policy modifies the default permissions of the Agent Platform Service Agent, you must manually grant the role to the service agent. | [Vertex AI Service Agent (`roles/aiplatform.serviceAgent`)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/general/access-control.md.txt#aiplatform.serviceAgent) |
| Agent Platform Pipelines Service Account | `PROJECT_NUMBER-compute@developer.gserviceaccount.com` | The service account that runs the pipeline. The default service account used is the [Compute Engine default service account](https://docs.cloud.google.com/compute/docs/access/service-accounts.md.txt#default_service_account). Optionally, you can use a custom service account instead of the default service account. | - [Agent Platform User (`roles/aiplatform.user`)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/general/access-control.md.txt#aiplatform.user) - [Storage Object User (`roles/storage.objectUser`)](https://docs.cloud.google.com/storage/docs/access-control/iam-roles.md.txt#standard-roles) |

Depending on your input and output data sources, you may also need to grant the Agent Platform Pipelines
Service Account additional roles:

| Data source | Role | Where to grant the role |
|---|---|---|
| [Standard BigQuery table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#standard_tables) | [BigQuery Data Editor](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataEditor) | Project that runs the pipeline |
| [Standard BigQuery table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#standard_tables) | [BigQuery Data Viewer](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataViewer) | Project that the table belongs to |
| [BigQuery view](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#views) of a [standard BigQuery table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#standard_tables) | [BigQuery Data Editor](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataEditor) | Project that runs the pipeline |
| [BigQuery view](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#views) of a [standard BigQuery table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#standard_tables) | [BigQuery Data Viewer](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataViewer) | Project that the view belongs to |
| [BigQuery view](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#views) of a [standard BigQuery table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#standard_tables) | [BigQuery Data Viewer](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataViewer) | Project that the table belongs to |
| [BigQuery external table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#external_tables) that has a source Cloud Storage file | [BigQuery Data Editor](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataEditor) | Project that runs the pipeline |
| [BigQuery external table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#external_tables) that has a source Cloud Storage file | [BigQuery Data Viewer](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataViewer) | Project that the external table belongs to |
| [BigQuery external table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#external_tables) that has a source Cloud Storage file | [Storage Object Viewer](https://docs.cloud.google.com/storage/docs/access-control/iam-roles.md.txt) | Project that the source file belongs to |
| [BigQuery view](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#views) of a [BigQuery external table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#external_tables) that has a source Cloud Storage file | [BigQuery Data Editor](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataEditor) | Project that runs the pipeline |
| [BigQuery view](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#views) of a [BigQuery external table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#external_tables) that has a source Cloud Storage file | [BigQuery Data Viewer](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataViewer) | Project that the view belongs to |
| [BigQuery view](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#views) of a [BigQuery external table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#external_tables) that has a source Cloud Storage file | [BigQuery Data Viewer](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataViewer) | Project that the external table belongs to |
| [BigQuery view](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#views) of a [BigQuery external table](https://docs.cloud.google.com/bigquery/docs/tables-intro.md.txt#external_tables) that has a source Cloud Storage file | [Storage Object Viewer](https://docs.cloud.google.com/storage/docs/access-control/iam-roles.md.txt) | Project that the source file belongs to |
| Cloud Storage file | [BigQuery Data Viewer](https://docs.cloud.google.com/bigquery/docs/access-control.md.txt#bigquery.dataViewer) | Project that runs the pipeline |

Use this syntax to specify the path to your model:

- **Publisher model** : `publishers/PUBLISHER/models/MODEL` Example: `publishers/google/models/text-bison`
- **Tuned model** : `projects/PROJECT_NUMBER/locations/LOCATION/models/MODEL@VERSION`
  Example: `projects/123456789012/locations/us-central1/models/1234567890123456789`

### REST

To create a model evaluation job, send a `POST` request by using the
[pipelineJobs](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.pipelineJobs/create.md.txt) method.

Before using any of the request data, make the following replacements:

- <var class="edit" scope="PIPELINEJOB_DISPLAYNAME" translate="no">PIPELINEJOB_DISPLAYNAME</var> : Display name for the `pipelineJob`.
- <var class="edit" scope="PROJECT_ID" translate="no">PROJECT_ID</var> : Google Cloud project that runs the pipeline components.
- <var class="edit" scope="LOCATION" translate="no">LOCATION</var> : Region to run the pipeline components. `us-central1` is supported.
- <var class="edit" scope="OUTPUT_DIR" translate="no">OUTPUT_DIR</var> : Cloud Storage URI to store evaluation output.
- <var class="edit" scope="EVALUATION_DATASET" translate="no">EVALUATION_DATASET</var> : BigQuery table or a comma-separated list of Cloud Storage paths to a JSONL dataset containing evaluation examples.
- <var class="edit" scope="TASK" translate="no">TASK</var> : Evaluation task, which can be one of `[summarization, question_answering]`.
- <var class="edit" scope="ID_COLUMNS" translate="no">ID_COLUMNS</var> : Columns that distinguish unique evaluation examples.
- <var class="edit" scope="AUTORATER_PROMPT_PARAMETERS" translate="no">AUTORATER_PROMPT_PARAMETERS</var> : Autorater prompt parameters mapped to columns or templates. The expected parameters are: `inference_instruction` (details on how to perform a task) and `inference_context` (content to reference to perform the task). As an example, `{'inference_context': {'column': 'my_prompt'}}` uses the evaluation dataset's \`my_prompt\` column for the autorater's context.
- <var class="edit" scope="RESPONSE_COLUMN_A" translate="no">RESPONSE_COLUMN_A</var> : Either the name of a column in the evaluation dataset containing predefined predictions, or the name of the column in the Model A output containing predictions. If no value is provided, the correct model output column name will attempt to be inferred.
- <var class="edit" scope="RESPONSE_COLUMN_B" translate="no">RESPONSE_COLUMN_B</var> : Either the name of a column in the evaluation dataset containing predefined predictions, or the name of the column in the Model B output containing predictions. If no value is provided, the correct model output column name will attempt to be inferred.
- <var class="edit" scope="MODEL_A" translate="no">MODEL_A</var> (Optional): A fully-qualified model resource name (`projects/{project}/locations/{location}/models/{model}@{version}`) or publisher model resource name (`publishers/{publisher}/models/{model}`). If Model A responses are specified, this parameter shouldn't be provided.
- <var class="edit" scope="MODEL_B" translate="no">MODEL_B</var> (Optional): A fully-qualified model resource name (`projects/{project}/locations/{location}/models/{model}@{version}`) or publisher model resource name (`publishers/{publisher}/models/{model}`). If Model B responses are specified, this parameter shouldn't be provided.
- <var class="edit" scope="MODEL_A_PROMPT_PARAMETERS" translate="no">MODEL_A_PROMPT_PARAMETERS</var> (Optional): Model A's prompt template parameters mapped to columns or templates. If Model A responses are predefined, this parameter shouldn't be provided. Example: `{'prompt': {'column': 'my_prompt'}}` uses the evaluation dataset's `my_prompt` column for the prompt parameter named `prompt`.
- <var class="edit" scope="MODEL_B_PROMPT_PARAMETERS" translate="no">MODEL_B_PROMPT_PARAMETERS</var> (Optional): Model B's prompt template parameters mapped to columns or templates. If Model B responses are predefined, this parameter shouldn't be provided. Example: `{'prompt': {'column': 'my_prompt'}}` uses the evaluation dataset's `my_prompt` column for the prompt parameter named `prompt`.
- <var class="edit" scope="JUDGMENTS_FORMAT" translate="no">JUDGMENTS_FORMAT </var> (Optional): The format to write judgments to. Can be `jsonl` (default), `json`, or `bigquery`.
- <var class="edit" scope="BIGQUERY_DESTINATION_PREFIX" translate="no">BIGQUERY_DESTINATION_PREFIX</var>: BigQuery table to write judgments to if the specified format is `bigquery`.

Request JSON body

```json
  {
    "displayName": "PIPELINEJOB_DISPLAYNAME",
    "runtimeConfig": {
        "gcsOutputDirectory": "gs://OUTPUT_DIR",
        "parameterValues": {
            "evaluation_dataset": "EVALUATION_DATASET",
            "id_columns": ["ID_COLUMNS"],
            "task": "TASK",
            "autorater_prompt_parameters": AUTORATER_PROMPT_PARAMETERS,
            "response_column_a": "RESPONSE_COLUMN_A",
            "response_column_b": "RESPONSE_COLUMN_B",
            "model_a": "MODEL_A",
            "model_a_prompt_parameters": MODEL_A_PROMPT_PARAMETERS,
            "model_b": "MODEL_B",
            "model_b_prompt_parameters": MODEL_B_PROMPT_PARAMETERS,
            "judgments_format": "JUDGMENTS_FORMAT",
            "bigquery_destination_prefix":BIGQUERY_DESTINATION_PREFIX,
        },
    },
    "templateUri": "https://us-kfp.pkg.dev/ml-pipeline/google-cloud-registry/autosxs-template/default"
  }
```

Use `curl` to send your request.

```json
curl -X POST \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json; charset=utf-8" \
    -d @request.json \
    "https://LOCATION-aiplatform.googleapis.com/v1/projects/PROJECT_ID/locations/LOCATION/pipelineJobs"
```

Response

```javascript
  "state": "PIPELINE_STATE_PENDING",
  "labels": {
    "vertex-ai-pipelines-run-billing-id": "1234567890123456789"
  },
  "runtimeConfig": {
    "gcsOutputDirectory": "gs://my-evaluation-bucket/output",
    "parameterValues": {
      "evaluation_dataset": "gs://my-evaluation-bucket/output/data.json",
      "id_columns": [
        "context"
      ],
      "task": "question_answering",
      "autorater_prompt_parameters": {
        "inference_instruction": {
          "template": "Answer the following question: {{ question }} }."
        },
        "inference_context": {
          "column": "context"
        }
      },
      "response_column_a": "",
      "response_column_b": "response_b",
      "model_a": "publishers/google/models/text-bison@002",
      "model_a_prompt_parameters": {
        "prompt": {
          "template": "Answer the following question from the point of view of a college professor: {{ question }}\n{{ context }} }"
        }
      },
      "model_b": "",
      "model_b_prompt_parameters": {}
    }
  },
  "serviceAccount": "123456789012-compute@developer.gserviceaccount.com",
  "templateUri": "https://us-kfp.pkg.dev/ml-pipeline/google-cloud-registry/autosxs-template/default",
  "templateMetadata": {
    "version": "sha256:7366b784205551ed28f2c076e841c0dbeec4111b6df16743fc5605daa2da8f8a"
  }
}
```

### Agent Platform SDK for Python

To learn how to install or update the Agent Platform SDK for Python, see
[Install the Agent Platform SDK for
Python](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk). For more
information on the Python API, see the [Agent Platform SDK for Python
API](https://docs.cloud.google.com/python/docs/reference/aiplatform/latest).

For more information about
pipeline parameters, see [Google Cloud Pipeline Components Reference
Documentation](https://google-cloud-pipeline-components.readthedocs.io/en/google-cloud-pipeline-components-2.8.0/_modules/google_cloud_pipeline_components/preview/model_evaluation/model_based_llm_evaluation/autosxs/autosxs_pipeline.html#autosxs_pipeline).

Before using any of the request data, make the following replacements:

- <var class="edit" scope="PIPELINEJOB_DISPLAYNAME" translate="no">PIPELINEJOB_DISPLAYNAME</var> : Display name for the `pipelineJob`.
- <var class="edit" scope="PROJECT_ID" translate="no">PROJECT_ID</var> : Google Cloud project that runs the pipeline components.
- <var class="edit" scope="LOCATION" translate="no">LOCATION</var> : Region to run the pipeline components. `us-central1` is supported.
- <var class="edit" scope="OUTPUT_DIR" translate="no">OUTPUT_DIR</var> : Cloud Storage URI to store evaluation output.
- <var class="edit" scope="EVALUATION_DATASET" translate="no">EVALUATION_DATASET</var> : BigQuery table or a comma-separated list of Cloud Storage paths to a JSONL dataset containing evaluation examples.
- <var class="edit" scope="TASK" translate="no">TASK</var> : Evaluation task, which can be one of `[summarization, question_answering]`.
- <var class="edit" scope="ID_COLUMNS" translate="no">ID_COLUMNS</var> : Columns that distinguish unique evaluation examples.
- <var class="edit" scope="AUTORATER_PROMPT_PARAMETERS" translate="no">AUTORATER_PROMPT_PARAMETERS</var> : Autorater prompt parameters mapped to columns or templates. The expected parameters are: `inference_instruction` (details on how to perform a task) and `inference_context` (content to reference to perform the task). As an example, `{'inference_context': {'column': 'my_prompt'}}` uses the evaluation dataset's \`my_prompt\` column for the autorater's context.
- <var class="edit" scope="RESPONSE_COLUMN_A" translate="no">RESPONSE_COLUMN_A</var> : Either the name of a column in the evaluation dataset containing predefined predictions, or the name of the column in the Model A output containing predictions. If no value is provided, the correct model output column name will attempt to be inferred.
- <var class="edit" scope="RESPONSE_COLUMN_B" translate="no">RESPONSE_COLUMN_B</var> : Either the name of a column in the evaluation dataset containing predefined predictions, or the name of the column in the Model B output containing predictions. If no value is provided, the correct model output column name will attempt to be inferred.
- <var class="edit" scope="MODEL_A" translate="no">MODEL_A</var> (Optional): A fully-qualified model resource name (`projects/{project}/locations/{location}/models/{model}@{version}`) or publisher model resource name (`publishers/{publisher}/models/{model}`). If Model A responses are specified, this parameter shouldn't be provided.
- <var class="edit" scope="MODEL_B" translate="no">MODEL_B</var> (Optional): A fully-qualified model resource name (`projects/{project}/locations/{location}/models/{model}@{version}`) or publisher model resource name (`publishers/{publisher}/models/{model}`). If Model B responses are specified, this parameter shouldn't be provided.
- <var class="edit" scope="MODEL_A_PROMPT_PARAMETERS" translate="no">MODEL_A_PROMPT_PARAMETERS</var> (Optional): Model A's prompt template parameters mapped to columns or templates. If Model A responses are predefined, this parameter shouldn't be provided. Example: `{'prompt': {'column': 'my_prompt'}}` uses the evaluation dataset's `my_prompt` column for the prompt parameter named `prompt`.
- <var class="edit" scope="MODEL_B_PROMPT_PARAMETERS" translate="no">MODEL_B_PROMPT_PARAMETERS</var> (Optional): Model B's prompt template parameters mapped to columns or templates. If Model B responses are predefined, this parameter shouldn't be provided. Example: `{'prompt': {'column': 'my_prompt'}}` uses the evaluation dataset's `my_prompt` column for the prompt parameter named `prompt`.
- <var class="edit" scope="JUDGMENTS_FORMAT" translate="no">JUDGMENTS_FORMAT </var> (Optional): The format to write judgments to. Can be `jsonl` (default), `json`, or `bigquery`.
- <var class="edit" scope="BIGQUERY_DESTINATION_PREFIX" translate="no">BIGQUERY_DESTINATION_PREFIX</var>: BigQuery table to write judgments to if the specified format is `bigquery`.

```python
import os
from google.cloud import aiplatform
parameters = {
    'evaluation_dataset': 'EVALUATION_DATASET',
    'id_columns': ['ID_COLUMNS'],
    'task': 'TASK',
    'autorater_prompt_parameters': AUTORATER_PROMPT_PARAMETERS,
    'response_column_a': 'RESPONSE_COLUMN_A',
    'response_column_b': 'RESPONSE_COLUMN_B',
    'model_a': 'MODEL_A',
    'model_a_prompt_parameters': MODEL_A_PROMPT_PARAMETERS,
    'model_b': 'MODEL_B',
    'model_b_prompt_parameters': MODEL_B_PROMPT_PARAMETERS,
    'judgments_format': 'JUDGMENTS_FORMAT',
    'bigquery_destination_prefix':
    BIGQUERY_DESTINATION_PREFIX,
}
aiplatform.init(project='PROJECT_ID', location='LOCATION', staging_bucket='gs://OUTPUT_DIR')
aiplatform.PipelineJob(
    display_name='PIPELINEJOB_DISPLAYNAME',
    pipeline_root=os.path.join('gs://OUTPUT_DIR', 'PIPELINEJOB_DISPLAYNAME'),
    template_path=(
      'https://us-kfp.pkg.dev/ml-pipeline/google-cloud-registry/autosxs-template/default'),
    parameter_values=parameters,
).run()
```

### Console

To create a pairwise model evaluation job by using the Google Cloud console,
perform the following steps:

1. Start with a Google foundation model, or use a model that already exists
   in your Gemini Enterprise Agent Platform Model Registry:

   - To evaluate a [Google foundation model](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/google-models.md.txt):

     1. Go to the Gemini Enterprise Agent Platform Model Garden and select a model that supports
        pairwise evaluation, such as [`text-bison`](https://console.cloud.google.com/agent-platform/publishers/google/model-garden/text-bison).

        [Go to Model Garden](https://console.cloud.google.com/agent-platform/model-garden)
     2. Click **Evaluate**.

     3. In the menu that appears, click **Select** to select a model
        version.

     4. A **Save model** pane may ask you to save a copy of the model in
        Gemini Enterprise Agent Platform Model Registry if you don't have a copy already.
        Enter a **Model name** and click **Save**.

     5. A **Create Evaluation** page appears. For the **Evaluate Method**
        step, select **Evaluate this model against another model**.

     6. Click **Continue**.

   - To evaluate an existing model in the Gemini Enterprise Agent Platform Model Registry:

     1. Go to the **Gemini Enterprise Agent Platform Model Registry** page:

        [Go to
        Gemini Enterprise Agent Platform Model Registry](https://console.cloud.google.com/agent-platform/models)
     2. Click the name of the model you want to evaluate. Make sure the
        model type has pairwise evaluation support. For example,
        [`text-bison`](https://console.cloud.google.com/agent-platform/publishers/google/model-garden/text-bison).

     3. In the **Evaluate** tab, click **SxS**.

     4. Click **Create SxS Evaluation**.

2. For each step in the evaluation creation page, enter the required
   information and click **Continue**:

   1. For the **Evaluation dataset** step, select an evaluation objective and a
      model to compare against your selected model. Select an evaluation
      dataset and enter the **id columns** (response columns).

   2. For the **Model settings** step, specify whether you want to use the
      model responses already in your dataset, or if you want to use
      Gemini Enterprise Agent Platform Batch Prediction to generate the responses. Specify
      the response columns for both models. For the Gemini Enterprise Agent Platform Batch
      Prediction option, you can specify your [inference model prompt
      parameters](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval#prompt-params-inference).

   3. For the **Autorater settings** step, enter your [autorater prompt
      parameters](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval#prompt-params-evaluation) and an output location for the
      evaluations.

3. Click **Start Evaluation**.

## View evaluation results

You can find the evaluation results in the
[Agent Platform Pipelines](https://console.cloud.google.com/agent-platform/pipelines/runs)
by inspecting the following artifacts produced by the AutoSxS pipeline:

- The [judgments](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval.md.txt#judgments) table is produced by the AutoSxS arbiter.
- [Aggregate metrics](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval.md.txt#aggregate-metrics) are produced by the AutoSxS metrics component.
- [Human-preference alignment metrics](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval.md.txt#human-metrics) are produced by the AutoSxS metrics component.

### Judgments

AutoSxS outputs judgments (example-level metrics) that help users understand
model performance at the example level. Judgments include the following
information:

- Inference prompts
- Model responses
- Autorater decisions
- Rating explanations
- Confidence scores

Judgments can be written to Cloud Storage in JSONL format or to a
BigQuery table with these columns:

| Column | Description |
|---|---|
| **id columns** | Columns that distinguish unique evaluation examples. |
| **`inference_instruction`** | Instruction used to generate model responses. |
| **`inference_context`** | Context used to generate model responses. |
| **`response_a`** | Model A's response, given inference instruction and context. |
| **`response_b`** | Model B's response, given inference instruction and context. |
| **`choice`** | The model with the better response. Possible values are `Model A`, `Model B`, or `Error`. `Error` means that an error prevented the autorater from determining whether model A's response or model B's response was best. |
| **`confidence`** | A score between `0` and `1`, which signifies how confident the autorater was with its choice. |
| **`explanation`** | The autorater's reason for its choice. |

### Aggregate metrics

AutoSxS calculates aggregate (win-rate) metrics using the [judgments
table](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/side-by-side-eval#judgments). If no human-preference data is provided, then the following aggregate metrics are generated:

| Metric | Description |
|---|---|
| AutoRater model A win rate | Percentage of time the autorater decided model A had the better response. |
| AutoRater model B win rate | Percentage of time the autorater decided model B had the better response. |

To better understand the win rate, look at the row-based results and the
autorater's explanations to determine if the results and explanations align
with your expectations.

### Human-preference alignment metrics

> [!NOTE]
> To see an example of benchmarking AutoSxS against human preference data,
> run the "AutoSxS: Check autorater alignment against a human-preference dataset" notebook in one of the following
> environments:
>
> [![](https://docs.cloud.google.com/static/vertex-ai/images/colab-logo-32px.png)Open in Colab](https://colab.research.google.com/github/GoogleCloudPlatform/vertex-ai-samples/blob/main/notebooks/official/model_evaluation/model_based_llm_evaluation/autosxs_check_alignment_against_human_preference_data.ipynb)
>
>
> \|
>
> [![](https://docs.cloud.google.com/static/vertex-ai/images/colab-enterprise-logo-32px.png)Open in Colab Enterprise](https://console.cloud.google.com/agent-platform/colab/import/https%3A%2F%2Fraw.githubusercontent.com%2FGoogleCloudPlatform%2Fvertex-ai-samples%2Fmain%2Fnotebooks%2Fofficial%2Fmodel_evaluation%2Fmodel_based_llm_evaluation%2Fautosxs_check_alignment_against_human_preference_data.ipynb)
>
>
> \|
>
> [![](https://docs.cloud.google.com/static/vertex-ai/images/vertex-ai-workbench-logo-32px.png)Open
> in Agent Platform Workbench](https://console.cloud.google.com/agent-platform/workbench/deploy-notebook?download_url=https://raw.githubusercontent.com/GoogleCloudPlatform/vertex-ai-samples/main/notebooks/official/model_evaluation/model_based_llm_evaluation/autosxs_check_alignment_against_human_preference_data.ipynb)
>
>
> \|
>
> [![](https://docs.cloud.google.com/static/vertex-ai/images/github-logo-32px.png)View on GitHub](https://github.com/GoogleCloudPlatform/vertex-ai-samples/blob/main/notebooks/official/model_evaluation/model_based_llm_evaluation/autosxs_check_alignment_against_human_preference_data.ipynb)

If human-preference data is provided, AutoSxS outputs the following metrics:
Metric Description AutoRater model A win rate Percentage of time the autorater decided model A had the better response. AutoRater model B win rate Percentage of time the autorater decided model B had the better response. Human-preference model A win rate Percentage of time humans decided model A had the better response. Human-preference model B win rate Percentage of time humans decided model B had the better response. TP Number of examples where both the autorater and human preferences were that Model A had the better response. FP Number of examples where the autorater chose Model A as the better response, but the human preference was that Model B had the better response. TN Number of examples where both the autorater and human preferences were that Model B had the better response. FN Number of examples where the autorater chose Model B as the better response, but the human preference was that Model A had the better response. Accuracy Percentage of time where the autorater agreed with human raters. Precision Percentage of time where both the autorater and humans thought Model A had a better response, out of all cases where the autorater thought Model A had a better response. Recall Percentage of time where both the autorater and humans thought Model A had a better response, out of all cases where humans thought Model A had a better response. F1 Harmonic mean of precision and recall. Cohen's Kappa A measurement of agreement between the autorater and human raters that takes the likelihood of random agreement into account. Cohen suggests the following interpretation:  
`-1.0` - `0.0`Agreement worse than or equivalent to random chance`0.0` - `0.2`Slight agreement`0.2` - `0.4`Fair agreement`0.4` - `0.6`Moderate agreement`0.6` - `0.8`Substantial agreement`0.8` - `1.0`Nearly perfect agreement`1.0`Perfect agreement

## AutoSxS use cases

You can explore how to use AutoSxS with three use case scenarios.

### Compare models

Evaluate a tuned first-party (1p) model against a reference 1p model.

You can specify that inference runs on both models simultaneously.

![Figure 2. Both inference models run](https://docs.cloud.google.com/static/gemini-enterprise-agent-platform/models/images/autosxs-overview.png)

This code sample evaluates a tuned model from [Model Registry](https://console.cloud.google.com/agent-platform/)
against a reference model from the same registry.

```python
# Evaluation dataset schema:
#   my_question: str
#   my_context: str
parameters = {
    'evaluation_dataset': DATASET,
    'id_columns': ['my_context'],
    'task': 'question_answering',
    'autorater_prompt_parameters': {
      'inference_instruction': {'column': 'my_question'},
      'inference_context': {'column': 'my_context'},
  },
    'model_a': 'publishers/google/models/text-bison@002',
    'model_a_prompt_parameters': {QUESTION: {'template': '{{my_question}}\nCONTEXT: {{my_context}}'}},
  'response_column_a': 'content',
    'model_b': 'projects/abc/locations/abc/models/tuned_bison',
    'model_b_prompt_parameters': {'prompt': {'template': '{{my_context}}\n{{my_question}}'}},
  'response_column_b': 'content',
}
```

### Compare predictions

Evaluate a tuned third-party (3p) model against a reference 3p model.

You can skip inference by directly supplying model responses.

![Figure 3. Only one inference model
runs](https://docs.cloud.google.com/static/gemini-enterprise-agent-platform/models/images/compare-predictions.png)

This code sample evaluates a tuned 3p model against a reference 3p model.

```python
# Evaluation dataset schema:
#   my_question: str
#   my_context: str
#   response_b: str

parameters = {
    'evaluation_dataset': DATASET,
    'id_columns': ['my_context'],
    'task': 'question_answering',
    'autorater_prompt_parameters':
        'inference_instruction': {'column': 'my_question'},
        'inference_context': {'column': 'my_context'},
    },
    'response_column_a': 'content',
    'response_column_b': 'response_b',
}
```

### Check alignment

All supported tasks have been benchmarked using human-rater data to ensure
that the autorater responses are aligned with human preferences. If you want to benchmark AutoSxS for your use cases, provide human-preference data directly to AutoSxS, which outputs alignment-aggregate statistics.

To check alignment against a human-preference dataset, you can specify both outputs (prediction results) to the autorater. You can also provide your inference results.

![Figure 4. Outputs from both models provided to the autorater](https://docs.cloud.google.com/static/gemini-enterprise-agent-platform/models/images/check-alignment.png)

This code sample verifies that the autorater's results and explanations
align with your expectations.

```python
# Evaluation dataset schema:
#  my_question: str
#  my_context: str
#   response_a: str
#   response_b: str
#   actual: str
parameters = {
    'evaluation_dataset': DATASET,
    'id_columns': ['my_context'],
    'task': 'question_answering',
    'autorater_prompt_parameters': {
      'inference_instruction': {'column': 'my_question'},
      'inference_context': {'column': 'my_context'},
  },
  'response_column_a': 'response_a',
  'response_column_b': 'response_b',
  'human_preference_column': 'actual',
}
```

## What's next

- Learn about [generative AI evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview.md.txt).
- Learn about online evaluation with [Gen AI evaluation service](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview.md.txt).
- Learn how to [tune language foundation models](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tuning.md.txt).