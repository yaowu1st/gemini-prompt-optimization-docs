---
title_zh: "Firebase 服务端提示词模板高阶工作流"
title_en: "Advanced workflows for server prompt templates"
official_url: "https://firebase.google.com/docs/ai-logic/server-prompt-templates/advanced-workflows"
archived_at: "2026-11-25"
source_type: "html_extracted_snapshot"
---

> 原文官方链接：https://firebase.google.com/docs/ai-logic/server-prompt-templates/advanced-workflows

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
      Advanced workflows for templates

      Stay organized with collections

      Save and categorize content based on your preferences.

Preview: Using server prompt templates is a
  feature that's in Preview, which means that it isn't subject to any SLA or
  deprecation policy and could change in backwards-incompatible ways.

For Firebase AI Logic, the Firebase console provides a guided UI for you
to specify the contents of a template. However, there are several use cases
where you may need more advanced ways to set up a template, including:

-
Set a specific location for a template

-
Provide the template as a file

The advanced workflows described in this page use the
Firebase AI Logic REST API.

## Important information about using the REST API

-
If a template is unlocked, then you can overwrite the template by using the
same template ID in your REST API call. A locked template cannot be
overwritten.

-
When you
create a server prompt template via REST API
and you set its location to `global`, then the server prompt template is
automatically provisioned in all locations (including `global`), and it's
available to use with both Gemini API providers. However, if you set any
other location when creating the template via REST API, then the template will
only be available to the Agent Platform Gemini API (formerly Vertex AI). Learn more about
setting a specific location for a template
later on this page.

Note that when you use the guided UI in the Firebase console, the template
is also automatically provisioned in all locations (including `global`),
and it's available to use with both Gemini API providers.

-
To access a server prompt template in a `templateGenerateContent` or
`templateStreamGenerateContent` request via REST API, you must use the
endpoint specific to your Gemini API provider
(Gemini Developer API |
Agent Platform Gemini API (formerly Vertex AI)).

## (Agent Platform Gemini API (formerly Vertex AI) only) Set a specific location for a template

This section is applicable for these situations:

-
Your app's use case has location-based requirements.

-
Your app's requests use the Agent Platform Gemini API (formerly Vertex AI) and you specify a
location for accessing a model.

As described earlier on this page, a server prompt template is automatically
provisioned to all
supported regions for Firebase AI Logic
(including `global`) if you do either of the following:

- Create the template using the guided UI in the Firebase console.

- Create the template via REST API and set its location to `global`.

This means that you can set the location in your app's request to any of the
available regions for Firebase AI Logic, and the template will be available.
You're not required to set the location in your app's request to `global`.

However, if you want your template to
only be available in a specific location, then you need to create the
template via REST API and set that specific location explicitly. Do not
set the location as `global`.

-
Create the template by calling the
`projects.locations.templates.create` endpoint.
Specify the `location` of the template (for example, `europe-west4`)
as part of creating a
`PromptTemplate`.

-
In your app's request, make sure the
location where you access the model
matches the location of the template (`eu`).

Be aware of the following:

-
The list of templates in the Firebase console only shows templates that are
(at minimum) provisioned in the `global` location.

-
If you use the REST API to provision a template in a specific location
(that's not `global`), then the location where you access the model in your
app's request must match the location set for the template. If the locations
don't match, then the request will fail (due to regional isolation policies).

## Provide the template as a file

You can provide the contents of a server prompt template file by calling the
`projects.locations.templates.create` endpoint.

    Send feedback
