---
title_zh: "Gemini Code Assist Agent 模式结对编程提示指南"
title_en: "Use the Gemini Code Assist agent mode"
official_url: "https://docs.cloud.google.com/gemini/docs/codeassist/use-agentic-chat-pair-programmer"
raw_source_url: "https://docs.cloud.google.com/gemini/docs/codeassist/use-agentic-chat-pair-programmer.md.txt"
archived_at: "2026-12-06"
source_type: "official_markdown"
---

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

<br />

> [!IMPORTANT]
> **Important:** Agent mode in VS Code uses the Gemini CLI, which is not optimized for the latest Gemini models. For the best coding experience with Gemini models, use [Antigravity CLI](https://antigravity.google/product/antigravity-cli/).

This document describes how to configure and use Gemini Code Assist
agent mode as a pair programmer in your integrated development environment
(IDE).

With agent mode, you can do any of the following and more:

- Ask questions about your code.
- Use context and built-in tools to improve generated content.
- Configure MCP servers to extend the agent's abilities.
- Get solutions to complex tasks with multiple steps.
- Generate code from design documents, issues, and `TODO` comments.
- Control the agent behavior by commenting on, editing, and approving plans and tool use during execution.

## Limitations

Some features of [standard Gemini Code Assist chat](https://docs.cloud.google.com/gemini/docs/codeassist/chat-overview.md.txt)
might not be available in agent mode or might work differently than they do in
standard chat.

Recitation is not available in agent mode. While in agent mode, Gemini
doesn't [cite sources](https://docs.cloud.google.com/gemini/docs/discover/works.md.txt#how-when-gemini-cites-sources) and you can't
[disable code suggestions that match cited sources](https://docs.cloud.google.com/gemini/docs/codeassist/write-code-gemini.md.txt#disable_code_suggestions_that_match_cited_sources).

## Before you begin

1. [Set up Gemini Code Assist](https://docs.cloud.google.com/gemini/docs/codeassist/set-up-gemini.md.txt).

## Use agent mode

In agent mode, you can ask Gemini to complete high-level goals and
complex tasks.

To get the most out of agent mode, follow
[prompting best practices](https://docs.cloud.google.com/gemini/docs/discover/write-prompts.md.txt) and provide as much detail as
possible.

> [!CAUTION]
> **Caution:** There isn't an option to undo changes made to resources outside your IDE in agent mode, so be careful where you use it.

To switch to agent mode:

### VS Code

1. To open the Gemini Code Assist chat, in the activity bar of your IDE, click spark **Gemini Code Assist**.
2. Click the **Agent** toggle to enter agent mode. The toggle is highlighted when toggled to agent mode and grey when in regular chat.
3. In the Gemini Code Assist chat, enter your prompt.

Gemini gives you a response to your prompt, or requests permission
to use a tool.

To stop the agent, click **Stop**.

To use the standard Gemini Code Assist chat, click
**New chat** to create a new
chat.

### IntelliJ

1. Click spark **Gemini** in the tool window bar. Sign in if prompted to do so.
2. Select the **Agent** tab.
3. Describe the task you want the agent to perform.
4. As the agent goes through the steps to accomplish the task, you'll have the
   option to review and approve any changes.

5. Optional: To automatically approve changes, select
   settings **Agent options** and
   click the checkbox next to **Auto-approve changes**.

   > [!CAUTION]
   > **Caution:** The agent has access to your machine's file system and terminal actions as well as any tools you've configured for use. Be extremely careful where and when you auto-approve changes.

## Configure tools for agent mode

*Tools* are a broad category of services that an agent can use for context and
actions in its response to your prompt. Some example tools are built-in tools
like grep and file read or write, local or remote Model Context Protocol (MCP)
servers and their executable functions, or bespoke service implementations.

### Control built-in tool use

Agent mode has access to your built-in tools like file search, file read, file
write, terminal commands, and more.

### VS Code

You can use the `coreTools` and `excludeTools` settings to control which tools
Gemini has access to in agent mode.

`coreTools`
:   Lets you specify a list of tools that you want to be available to
    the model. You can also specify command-specific restrictions for tools that
    support it. For example---adding the following to your
    Gemini settings JSON will only allow the shell `ls -l` command to
    be executed:`"coreTools": ["ShellTool(ls -l)"]`.

`excludeTools`
:   Lets you specify a list of tools that you don't want to be available to the
    model. You can also specify command-specific restrictions for tools that
    support it. For example---adding the following to your Gemini
    settings JSON will block the use of the `rm -rf` command:
    `"excludeTools": ["ShellTool(rm -rf)"]`.

A tool listed in both `excludeTools` and `coreTools` is excluded.

To configure the built-in tools available in agent mode, do the following:

1. Open your Gemini settings JSON located in `~/.gemini/settings.json` where `~` is your home directory.
2. To restrict agent tool use to a list of approved tools, add the
   following line to your Gemini settings JSON:


   ```json
   "coreTools": ["TOOL_NAME_1,TOOL_NAME_2"]
   ```

   <br />

   Replace <var translate="no">`TOOL_NAME_1`</var> and
   <var translate="no">`TOOL_NAME_2`</var> with the names of the
   [built-in tools](https://geminicli.com/docs/tools/) you want the
   agent to have access to.

   You can list as many built-in tools as you want.
   By default all built-in tools are available to the agent.
3. To restrict agent tool use to specific tool commands, add the
   following line to your Gemini settings JSON:


   ```json
   "coreTools": ["TOOL_NAME(COMMAND)"]
   ```

   <br />

   Replace the following:
   - <var translate="no">`TOOL_NAME`</var>: the name of the built-in tool
   - <var translate="no">`COMMAND`</var>: the name of the built-in tool command you want the agent to be able to use.
4. To exclude a tool from agent use, add the following line to your
   Gemini settings JSON:


   ```json
   "excludeTools": ["TOOL_NAME_1,TOOL_NAME_2"]
   ```

   <br />

   Replace <var translate="no">`TOOL_NAME_1`</var> and
   <var translate="no">`TOOL_NAME_2`</var> with the names of the
   [built-in tools](https://geminicli.com/docs/tools/) you want to exclude from agent use.
5. To exclude a tool command from agent use, add the following line to your
   Gemini settings JSON:


   ```json
   "excludeTools": ["TOOL_NAME(COMMAND)"]
   ```

   <br />

   Replace the following:
   - <var translate="no">`TOOL_NAME`</var>: the name of the built-in tool
   - <var translate="no">`COMMAND`</var>: the name of the built-in tool command you want to exclude from agent use.

For more information about the `coreTools` and `excludeTools` configuration
settings, see the
[Gemini CLI configuration documentation](https://geminicli.com/docs/reference/configuration/).

### IntelliJ

This feature isn't supported in Gemini Code Assist for IntelliJ or
other JetBrains IDEs.

### Configure MCP servers

> [!CAUTION]
> **Caution:** MCP servers can run arbitrary code with the permissions available to your user account. Make sure you trust the source of any MCP servers you use.

The following instructions show how to make MCP servers available for use in
agent mode in your IDE. After you make an MCP server available,
Gemini Code Assist automatically decides when and how to use the
server tools contained within that MCP server.

### VS Code

To make MCP servers available for use in agent mode, add the configuration for
each server in your Gemini settings JSON file, according each
server's documentation.

> [!NOTE]
> **Note:** You can't use the command palette to install MCP servers for agent mode. You must add MCP servers to your Gemini settings JSON file.

1. Install any dependencies required by the MCP servers you are adding.
2. Open your Gemini settings JSON file, located at `~/.gemini/settings.json` where `~` is your home directory.
3. Configure each local or remote MCP server in the Gemini settings
   JSON file, according to each server's instructions.

   The following example Gemini settings JSON file configures two
   remote Cloudflare MCP servers, a remote GitLab MCP server, and a local
   GitHub MCP server for use with Gemini Code Assist in VS Code.


   ```json
   {
     "mcpServers": {
       "github": {
         "command": "npx",
         "args": ["-y", "@modelcontextprotocol/server-github"],
         "env": {
           "GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_example_personal_access_token12345"
         }
       },
       "gitlab": {
         "command": "npx",
         "args": ["mcp-remote", "https://your-gitlab-instance.com/api/v4/mcp"]
       },
       "cloudflare-observability": {
         "command": "npx",
         "args": ["mcp-remote", "https://observability.mcp.cloudflare.com/sse"]
       },
       "cloudflare-bindings": {
         "command": "npx",
         "args": ["mcp-remote", "https://bindings.mcp.cloudflare.com/sse"]
       }
     }
   }
   ```

   <br />

4. Open the command palette and select **Developer: Reload Window**.

Your configured MCP servers are available for the agent to use in agent mode.

### IntelliJ

To make MCP servers available for use in agent mode, add the configuration for
each server in a `mcp.json` file and place the `mcp.json` file in the
[configuration directory](https://intellij-support.jetbrains.com/hc/en-us/articles/206544519-Directories-used-by-the-IDE-to-store-settings-caches-plugins-and-logs) for your IDE.

1. Install any dependencies required by the MCP servers you are adding.
2. Create a file named `mcp.json` in your IDE's [configuration directory](https://intellij-support.jetbrains.com/hc/en-us/articles/206544519-Directories-used-by-the-IDE-to-store-settings-caches-plugins-and-logs).
3. Configure each local or remote MCP server in the `mcp.json` file,
   according to each server's instructions.

   The following example `mcp.json` file configures two remote Cloudflare MCP
   servers, a remote GitLab MCP server, and a local GitHub MCP server for use
   with Gemini Code Assist in IntelliJ.


   ```json
   {
     "mcpServers": {
       "github": {
         "command": "npx",
         "args": ["-y", "@modelcontextprotocol/server-github"],
         "env": {
           "GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_example_personal_access_token12345"
         }
       },
       "gitlab": {
         "command": "npx",
         "args": ["mcp-remote", "https://your-gitlab-instance.com/api/v4/mcp"]
       },
       "cloudflare-observability": {
         "command": "npx",
         "args": ["mcp-remote", "https://observability.mcp.cloudflare.com/sse"]
       },
       "cloudflare-bindings": {
         "command": "npx",
         "args": ["mcp-remote", "https://bindings.mcp.cloudflare.com/sse"]
       }
     }
   }
   ```

   <br />

Your configured MCP servers are available for the agent to use in agent mode.

#### MCP server authentication

Some MCP servers require authentication. Follow the server documentation to
create any required user tokens, and then specify them appropriately. Typically,
you specify authentication tokens for local servers using the appropriate
server-specific environment variable, and you specify authentication tokens for
remote servers using the HTTP `Authorization` header.

### VS Code

For MCP servers that require authentication, you can add them to your
Gemini settings JSON.

The following example shows how to specify a personal access token for the
GitHub local and remote MCP servers:


```json
{
  "mcpServers": {
    "github-remote": {
      "httpUrl": "https://api.githubcopilot.com/mcp/",
      "headers": {
        "Authorization": "Bearer ACCESS_TOKEN"
      }
    },
    "github-local": {
      "command": "/Users/username/code/github-mcp-server/cmd/github-mcp-server/github-mcp-server",
      "args": ["stdio"],
      "env": {
        "GITHUB_PERSONAL_ACCESS_TOKEN": "ACCESS_TOKEN"
      }
    }
  }
}
```

<br />

Where <var translate="no">`ACCESS_TOKEN`</var> is the user's access token.

### IntelliJ

For MCP servers that require authentication, you can add them to your
`mcp.json` file.

The following example adds a personal access token for the GitHub local server:


```json
{
  "mcpServers": {
    "github-local": {
      "command": "/Users/username/code/github-mcp-server/cmd/github-mcp-server/github-mcp-server",
      "args": ["stdio"],
      "env": {
        "GITHUB_PERSONAL_ACCESS_TOKEN": "ACCESS_TOKEN"
      }
    }
  }
}
```

<br />

Where <var translate="no">`ACCESS_TOKEN`</var> is the user's access token.

### Create a context file

Context allows an agent to generate better responses for a given prompt. Context
can be taken from files in your IDE, files in your local system folders, tool
responses, and your prompt details. For more information, see
[Agent mode context](https://docs.cloud.google.com/gemini/docs/codeassist/agent-mode.md.txt#agent-mode-context).

### VS Code

1. Create a file named `GEMINI.md` in a location that matches the scope you
   want the context to apply to. The following table details the locations for
   context files for different scopes:

   | Scope | Location |
   |---|---|
   | All your projects | `~/.gemini/GEMINI.md` |
   | A specific project | Your working directory or any parent directories up to either your project root (identified by a `.git` folder) or your home directory. |
   | A specific component, module, or sub-section of a project | Subdirectories of your working directory. |

   The agent's memory system is created by loading context files from
   multiple locations. Context from more specific files, like those for
   specific components or modules, overrides or supplements content from
   more general context files like the global context file at
   `~/.gemini/GEMINI.md`.
2. Write any rules, style guide information, or context that you want the
   agent to use in Markdown and save the file. For more information, see
   the [example context file on GitHub](https://geminicli.com/docs/cli/gemini-md/).

The agent includes the information in your context file along with any prompts
you send to it.

### IntelliJ

1. Create a file named either `GEMINI.md` or `AGENT.md` at the root of your
   project.

2. Write any rules, style guide information, or context that you want the
   agent to use in Markdown and save the file.

The agent includes the information in your context file along with any prompts
you send to it. You can also add context by including a file manually with the
`@`<var translate="no">`FILENAME`</var> syntax where
<var translate="no">`FILENAME`</var> is the name of the file with contextual
information you want to include.

## Use commands

Slash `/` commands let you quickly run commands similar to commands in a
terminal window.

### VS Code

You can use the following built-in Gemini CLI commands in agent
mode:

- `/tools`: Displays a list of tools that are available in your agent mode session.
- `/mcp`: Lists configured Model Context Protocol (MCP) servers, their connection status, server details, and available tools.


- `/deploy`: Deploys a web application to Cloud Run. This Gemini CLI-based [custom command](https://cloud.google.com/blog/topics/developers-practitioners/gemini-cli-custom-slash-commands) uses the Cloud Run Model Context Protocol (MCP) server to build, containerize, push, configure, and return a public URL for your application. You must have Cloud Run enabled in your Google Cloud project and install the [Cloud Run MCP server as a Gemini extension](https://github.com/GoogleCloudPlatform/cloud-run-mcp?tab=readme-ov-file#use-as-a-gemini-cli-extension) to use this command.

<br />

For more information on Gemini CLI commands, see
[Gemini CLI Commands](https://geminicli.com/docs/reference/commands/) and
[Gemini custom commands](https://geminicli.com/docs/cli/custom-commands/). Note that not
all Gemini CLI commands are available in agent mode.

### IntelliJ

This feature isn't supported in Gemini Code Assist for IntelliJ or
other JetBrains IDEs.

## Always allow agent actions

You can automatically allow all agent actions.

> [!WARNING]
> **Warning:** The agent has access to your machine's file system and terminal actions as well as any tools you've configured for use. Be extremely careful where and when you automatically allow agent actions.

To automatically allow all agent actions:

### VS Code

Use yolo mode to automatically allow all agent actions. Yolo mode can only be
used in a [trusted workspace](https://code.visualstudio.com/api/extension-guides/workspace-trust).

To configure yolo mode:

1. Open your VS Code user settings JSON file:

   1. Open the **Command palette** (`ctrl`/`command` + `Shift` + `P`).
   2. Select **Preferences: Open User Settings (JSON)**.
2. Add the following to your VS Code user settings JSON file:

   ```json
   //other settings...

   "geminicodeassist.agentYoloMode": true,
   //other settings...
   ```
3. Open the command palette and select **Developer: Reload Window**.

Agent mode uses yolo mode, and won't ask for permission before taking actions
when you send it a prompt. When using a
[restricted workspace](https://code.visualstudio.com/docs/editing/workspaces/workspace-trust#_restricted-mode) the agent will prompt before
taking actions regardless of this setting.

### IntelliJ

To automatically approve changes, in the Gemini chat agent tab,
select settings **Agent options** and then
click the checkbox next to **Auto-approve changes**.

Agent mode automatically approves all requests, and won't ask for permission
before taking actions when you send it a prompt.

## Additional prompts

Try out the following prompts with your own information:

- "What does this repository do? Help me understand the architecture."
- "What does this \[class/function\] do?"
- "Add a feature to this codebase - "\[link-or-path-to-codebase\]"."
- "Refactor function \[A\] and \[B\] to use the common method \[C\]."
- "Fix the GitHub issue \[link-to-github-issue\]."
- "Build an application to do \[goal\] with a UI that lets the user do \[task\] in the \[environment\]."
- "Migrate library versions in this repository from \[X\] to \[Y\]."
- "Optimize performance of this Go code so that it runs faster."
- "Use \[name-of-API\] to build out this feature."
- "Implement an algorithm to do \[x\], \[Y\], and \[Z\]."

## Optional: Use an API Key

Gemini Code Assist includes different daily
[quotas](https://docs.cloud.google.com/gemini/docs/quotas.md.txt#quotas-for-agent-mode-gemini-cli) for agentic
features, depending on the tier you're in.

If you've exhausted your daily quota for Gemini Code Assist
agent mode, you can continue to use the service by providing an API key. You can
use either a [Gemini API key](https://ai.google.dev/gemini-api/docs/api-key) or a
[Vertex AI API key](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/start/api-keys.md.txt).

To add your API key:

1. Navigate to your IDE's settings.

2. Open the `settings.json` file.

3. Add the following line, replacing `YOUR_KEY` with your
   API key:

   `"geminicodeassist.geminiApiKey": "YOUR_KEY"`

## What's next

- Read the [Gemini Code Assist overview](https://docs.cloud.google.com/gemini/docs/codeassist/overview.md.txt).
- Explore some [example MCP servers](https://modelcontextprotocol.io/examples).
- Find more [MCP servers on GitHub](https://github.com/modelcontextprotocol/servers).
- [Send feedback from your IDE](https://docs.cloud.google.com/gemini/docs/codeassist/write-code-gemini.md.txt#leave_feedback).