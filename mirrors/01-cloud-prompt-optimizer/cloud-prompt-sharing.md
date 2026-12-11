---
title_zh: "提示词管理与共享"
title_en: "Prompt sharing"
official_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompt-sharing"
raw_source_url: "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompt-sharing.md.txt"
archived_at: "2026-12-11"
source_type: "official_markdown"
---

> Documentation index: https://docs.cloud.google.com/gemini-enterprise-agent-platform/llms.txt

This document describes how to save and share prompts in Agent Studio.
Sharing prompts lets you collaborate with team members, ensure consistency, and
build a library of effective prompts for various tasks.

Sharing works as follows:

- By default, all Gemini platform users (`roles/aiplatform.user`) have full access to all saved
  prompts in the project. There is no need to share saved prompts with other
  users in the project unless organizational or project restrictions have been
  placed on them or specific resources like datasets.

- Gemini platform administrators (`roles/aiplatform.admin`) can share
  any prompt and Gemini platform users can share the prompts that
  they created.

- Only Gemini platform users can share prompts. If an outside user is
  invited to collaborate on a prompt, they cannot share the prompt with
  another user.

- Prompt sharing is per prompt, not per project. Invited users can access only
  the prompts that they have been invited to collaborate on. They don't have
  access to the other prompts in the project.

## Save a prompt

To save a prompt for later use or sharing:

1. Go to Agent Studio.

   [Go to Agent Studio](https://console.cloud.google.com/agent-platform/studio/multimodal)
2. Write a new prompt or open an existing prompt and then click
   send **Submit**.

3. Click the Save button.

## Share a saved prompt

To share a saved prompt:

1. In Agent Studio, go to either **Prompt management** or
   **Chat playground**

   [Go to Prompt management](https://console.cloud.google.com/agent-platform/studio/saved-prompts)

   [Go to Chat playground](https://console.cloud.google.com/agent-platform/studio/multimodal)
2. Open a saved prompt and click the
   **Share** button.

   If prompt sharing was enabled successfully, you will see a window similar to
   the following:

   ![Prompt sharing window](https://docs.cloud.google.com/static/gemini/platform/images/models/prompt-sharing.png)

   When a prompt is shared, the recipient(s) of the shared prompt receive an
   email notification similar to the following:

   ![Prompt sharing email](https://docs.cloud.google.com/static/gemini/platform/images/models/prompt-sharing-email.png)

## Stop sharing a prompt

To revoke access to a prompt:

1. Open a saved prompt and click the **Share** button.

2. Next to the principals, select **Remove** and then click **Save**.

   ![Prompt sharing stop sharing](https://docs.cloud.google.com/static/gemini/platform/images/models/prompt-sharing-stop-sharing.png)

   Note that deleting a saved prompt automatically removes access for anyone it was shared with.

## What's next

Overview

### [Agent Studio capabilities](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-studio/agent-studio-capabilities)


Key features implemented within Agent Studio that facilitate transforming innovative ideas into generative AI solutions.

Guide

### [Migrate from Google AI Studio to Gemini platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/migrate/migrate-google-ai)


Information on how to migrate your Google AI Studio projects to Agent Studio.

Tutorial

### [Deploy your Agent Studio prompt as a web application](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-studio/deploy-vais-prompt)


Learn how to use Agent Studio to create a prompt with prompt variables; deploy your prompt as a web application; and deploy, monitor, and test your application.