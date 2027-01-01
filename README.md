# AskJeebs

A tiny, ephemeral desktop assistant for local LLMs and MCP tools, accompanied by an increasingly distressed robot.

Summon Jeebs, ask a question, ask a follow-up if you need to, then hit Esc. The conversation is forgotten unless you explicitly export it.

### Watch Jeebs at work

![Local knowledge base: two-turn Sifu query](assets/jeebs-demo.gif)


## Tool shortcuts: `!!bang`

Jeebs assigns persistent numerical shortcuts to enabled MCP tools. You can address a specific tool directly without changing your normal Local, Web, Both or Specific tools selection.

Open **Specific tools** to see each tool's number in the **Shortcut** column. For example, if `!!3` is assigned to PubMed:

```text
!!3 Evidence for creatine improving cognition
```

For that question only, Jeebs removes the prefix, exposes the selected tool and requires the model to call it before answering. Your previous tool scope remains selected for the next question. The endpoint must support structured tool calls and `tool_choice: "required"`.

Numbers are assigned to individual tools, not whole MCP servers. They are saved in `settings.json` and survive restarts or changes to the enabled tool list. Previously assigned numbers are not recycled. Disabled or unavailable tools cannot be invoked by their old shortcuts. Numerical shortcuts select tools; named bangs select prompts instead, as described below.

A shortcut requires an actual tool call, but that alone does not guarantee useful evidence. MCP errors, permissions and model limitations still apply.

## Opt-in raw requests for selected tools

An optional root setting maps exact `server:tool` keys to a schema-declared string argument:

```json
"raw_request_tools": {"muvitimes:get_showtimes":"query"}
```

For explicitly selected opted-in tools only, Jeebs passes the complete selector-stripped current request into that argument without model argument generation. Explicit JSON objects are parsed as arguments instead. The generated/explicit object is validated against the discovered schema, then existing tool selection and approval controls apply. Invalid configuration, malformed JSON or schema violations fail without dispatch. No prior conversation is included. Direct-result rendering remains supported; without a direct marker this branch displays the returned tool text rather than asking a model to rewrite it.

Unconfigured tools, ordinary non-selector questions, named prompt bangs and their existing model pipelines are unchanged. This is generic text delivery: cinema/title/date interpretation belongs to the selected MCP. Keep `raw_requests.py` beside `ask-jeebs.pyw` when deploying the desktop application. Restart a running desktop instance after changing code/settings; the settings file is private and is not published.

## Named prompt bangs

`prompts.json`, beside `settings.json`, maps names to prompt strings. The bundled `!!edit` prompt edits supplied text without answering its questions or explaining changes. `!!riff` is case-insensitive (`!!riff` or `!!RIFF`) and uses its canonical prompt in the same registry.

```text
!!edit Heres my text, can you tidy it up?
```

Multiline text works too (Shift+Enter inserts a newline):

```text
!!edit
Heres the first paragraph.

And heres another one.
```

Registry format (this example defines a separate custom prompt):

```json
{
  "tidy": "Correct spelling and punctuation. Return only the revised text."
}
```

Use `!!tidy <text>` with that example. Names start with an ASCII letter and may contain letters, digits, underscores and hyphens. Values must be non-empty strings; use `\n` escapes for newlines inside JSON strings. Add entries alongside `edit` to retain the bundled prompt.

The registry is read on every named invocation: edits take effect without restarting. The registered prompt is prepended to the supplied text, separated by a blank line. Named bangs other than `!!riff` use the existing **No tools** inference path with only the current input, not earlier conversation turns. The visible chat remains available for export and subsequent ordinary follow-ups. Your selected tool scope is unchanged. Missing/unreadable files, invalid JSON or registry entries, unknown names and missing input display an error without starting inference. Ordinary queries and numerical tool bangs do not require the registry.

`!!riff <quote>` checks a film quote using the configured Exa MCP search tool, regardless of the current Local/Web/Specific selection. Exa search must be enabled and connected; if it is unavailable or evidence is insufficient, Jeebs demurs rather than claiming a match. This command is code-restricted to `Exa Basic:web_search_exa`; it cannot call other MCP tools. Earlier conversation turns are excluded from the model request. The reply is presented as the responding dialogue first, speaker attribution second, and clickable search sources last. Example:

```text
!!riff Don't do that. Don't give me hope
```


## Deterministic LLM-Wiki recall: `!!recall`

`!!recall <question>` is an explicit, per-turn retrieval path. It requires both selected `llm-wiki:wiki_search` and `llm-wiki:wiki_get_page` tools and does not expand the current tool scope or ask the model to select tools. Each recall makes two bounded searches: the question and `current-state <question>` (restricted to concept pages when supported by the schema), capped at five results each. The deterministic planner reads at most two pages and synthesizes from pages actually fetched. Historical questions can combine applicable current evidence with one relevant historical page. If no usable page is retrieved, Jeebs abstains.

The path does not auto-route ordinary status questions, add compound-topic searches, or special-case ordinary follow-ups. Recall synthesis suppresses delimiter-marked reasoning from its response and recall-only context; the sanitized answer is what enters subsequent conversation history and Markdown export. Ordinary conversation, named bangs and MCP calls retain their original progressive streaming and are not reasoning-filtered. Untagged recall text is held until completion, then released intact; this filter is marker-based rather than semantic. Model-produced citations are not mechanically verified, and the five-result/two-page limits can miss relevant evidence.

### Add a current-state page without changing Python

Create a current-state concept page using the LLM-Wiki MCP's approved `wiki_put_page` path. Ask the wiki operator to enable the write tool for that approved change if it is disabled; AskJeebs does not enable it or bypass wiki protections. Do not edit wiki files or immutable `raw/` sources directly. A useful page shape is:

```markdown
---
type: concept
slug: current-media
title: Current media setup
tags:
  - current-state
  - media
  - video
  - nova-player
  - playback
---

## Verification date and scope

Verified on YYYY-MM-DD. State what host, paths, services, or evidence were inspected.

## Confirmed current state

Record only facts established by the checks, with dates and useful identifiers.

## Limitations

Record what was not inspected and what cannot be concluded.
```

A `current-…` slug is a discovery hint, not proof of authority. The fetched page must contain an ISO-looking verification date and a current/live/confirmed heading; it must also carry the `current-state` tag or a legacy `Verification date and scope/method` heading. This is a structural heuristic: the runtime checks a date-shaped string, not calendar validity or that the date is physically inside the verification section. Put topic synonyms in `tags` and near the beginning of the body; Wiki search indexes page slugs, tags and body text, not arbitrary aliases. Keep the slug, tags and opening body aligned with likely questions.

A successful LLM-Wiki MCP write reloads that server's search index. Recall performs fresh searches on each invocation and keeps no page registry, so an updated page needs no AskJeebs code change or restart. Discovery remains capped at five results per search, two searches and two page reads; a relevant page outside those result windows can be missed. Keep verification date, provenance and limitations current so historical plans are not presented as live facts.

## Direct MCP results: pass-through

Small LLMs can misquote or omit retrieved facts. Jeebs can append the original tool output directly after its answer, so you can inspect the evidence yourself.

There are two ways to enable it:

- **Per-tool setting:** Open **Specific tools** and tick the **Pass-through** column for a tool. This preference saves immediately. When that tool runs, Jeebs appends its returned text.
- **Tool-supplied opt-in:** An MCP result can provide these JSON fields to request a titled Markdown block automatically:

```json
{
  "display_verbatim": true,
  "display_title": "Name of service",
  "display_markdown": "Content to display"
}
```

A valid tool-supplied block needs a non-empty title and body. The title must be at most 120 characters and contain no newline. The Markdown body must be at most 48,000 characters.

The model still receives the tool result and may add a brief explanation. Pass-through is an extra copy of the evidence, not a guarantee that the evidence is correct. Markdown comes from the tool, so use trusted MCP sources.

## Requirements

- Python 3.10 or newer, with Tkinter (on Debian/Ubuntu, install `python3-tk`; on macOS, the Python.org installer includes Tk).
- An OpenAI-compatible chat completions endpoint, such as llama.cpp. For MCP use, choose a model and server that support structured tool calls.
- Optional: MCPProxy or individual MCP servers.
- Optional: `pynput` for the built-in global shortcut on macOS or Linux X11. Windows uses its native hotkey API.

That's it. No Electron or any other guff.

## Run

```sh
git clone https://github.com/bsgcl/AskJeebs.git
cd AskJeebs
```

Alternatively, download and extract the repository ZIP to a writable directory.

On Windows, double-click `ask-jeebs.pyw` or run `pythonw ask-jeebs.pyw` for a console-free launch. On Linux/macOS, run `python3 ask-jeebs.pyw`. To check Tkinter, run `python3 -m tkinter` (use `python` on Windows).

For the optional global shortcut on Linux X11 or macOS, use a virtual environment. On Debian/Ubuntu, install `python3-venv` first if required.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install pynput
.venv/bin/python ask-jeebs.pyw
```

On macOS, allow keyboard monitoring in System Settings > Privacy & Security > Accessibility and/or Input Monitoring for the relevant Python interpreter or launcher. On Linux Wayland, the built-in shortcut is disabled; set Shortcut to Off and use a desktop/compositor shortcut to launch Jeebs instead. Quit the existing instance before launching another. The application has been tested on Windows; macOS/Linux implementations have not been tested on those desktops.

### Launch without a terminal

The `.pyw` extension selects the windowless Python launcher on Windows. Linux and macOS run the same Python source, but their file managers do not guarantee a console-free double-click launch.

**Linux:** Create `~/.local/share/applications/ask-jeebs.desktop` with the following contents:

```ini
[Desktop Entry]
Type=Application
Name=Ask Jeebs
Exec="/usr/bin/python3" "/home/you/AskJeebs/ask-jeebs.pyw"
Terminal=false
Categories=Utility;
```

Replace both paths with the absolute paths to your Python interpreter and AskJeebs script. Find the interpreter with `command -v python3`, or use the absolute path to `.venv/bin/python` if you installed pynput there. Launch Ask Jeebs from your desktop's application menu. On Wayland, use the desktop's own keyboard shortcut settings if global hooks are unavailable.

**macOS:** Open Automator, create an Application, and add a Run Shell Script action. Enter:

```sh
exec "/absolute/path/to/python3" "/absolute/path/to/AskJeebs/ask-jeebs.pyw"
```

Replace the paths with your actual interpreter (find it with `command -v python3`, or use the absolute path to `.venv/bin/python`) and script. Save the application as Ask Jeebs.app, then launch it from Finder or Spotlight. Use a Python installation with Tkinter support.

These launchers are optional; neither requires changes to the single-file application. The Linux and macOS launcher instructions have not been tested on those desktops.

## Settings

1. Enter the OpenAI-compatible base URL (default: `http://127.0.0.1:8088/v1`).
2. Enter a model ID, or leave it blank to use the first model from the endpoint's `/models` response.
3. If the endpoint requires a key, set the named environment variable; by default, `OPENAI_API_KEY`. Desktop launchers may not inherit environment variables from your terminal.
4. Optionally configure MCPProxy's executable path, direct MCP servers, or both.
5. Optionally enter your broad location and preferred three-letter currency code (e.g. AUD).
6. Select **Discover tools** and click each tool's Access cell to cycle Off / Local / Web. The built-in currency tool supports Off / Web only.
7. Choose a global shortcut, set Always on top and select an export directory, then save.

**Always on top** is enabled by default. Disable it to let other windows cover Jeebs. Jeebs retains its borderless design, so it may not appear in Alt+Tab; use your configured global shortcut to summon it.

The default shortcut is **Ctrl+Alt+F**. Examples include `Ctrl+Shift+Space`, `Cmd+Shift+K` and `Off`. With Off, launch the script manually or via a desktop shortcut; Esc cancels and clears the conversation but leaves the window visible.

Settings are stored in `settings.json` beside the script. 

Jeebs includes the computer's current local date, time and UTC offset in each question. Optionally set a broad location and preferred three-letter currency code (e.g. AUD) in Settings. No location lookup occurs. These values are included in prompts sent to the configured model.

To enable automatic currency conversion, enter a currency code, select **Discover tools**, set `AskJeebs:convert_currency` to Web, then save. This built-in tool uses the free [Frankfurter API](https://frankfurter.dev/) without an API key or additional dependencies. It requires a model and endpoint that support structured tool calls. It is available in Web, Both, or when explicitly selected in Specific tools. Local and No tools never call it. Jeebs prefers Frankfurter for current exchange rates and conversions. It defaults to your preferred currency unless you request a different destination (e.g. AUD to USD). Only the currency pair is sent to Frankfurter; Python calculates the approximate equivalent from the returned reference rate. The original currency and source market still matter, and conversions exclude tax, fees and shipping. If the model omits conversion, Jeebs adds reference equivalents for up to five explicitly labelled foreign amounts in the final answer, provided the currency tool is enabled in the current scope. It does not guess from a bare dollar sign, rewrite source quotations or verify the reported price. If the model already uses Frankfurter, the automatic pass is skipped to avoid duplicate or reverse conversions.

### What is MCP?

MCP (Model Context Protocol) lets the model query external tools and information sources rather than relying solely on its training data.

AskJeebs can discover read tools via MCPProxy, direct Streamable HTTP MCP endpoints, or stdio-based servers. For direct servers, enter a JSON array in Settings, for example (replace the placeholders):

```json
[
  {"name": "my-http-mcp", "url": "http://127.0.0.1:1234/mcp"},
  {"name": "my-stdio-mcp", "command": "python", "args": ["path/to/server.py"]}
]
```

HTTP servers can optionally specify a `token_env` environment-variable name. Stdio servers can optionally specify `cwd` and an `env` object. Use the actual command or absolute executable path on your platform (e.g. `python3` instead of `python` on Linux/macOS).

Classify each enabled tool based on where it obtains information. A personal knowledge base or offline OCR tool is typically Local; an internet search or remote research database is typically Web. Classification is user-defined, not inferred from the transport.

For each query, choose:

- **Local:** only tools classified as Local.
- **Web:** only tools classified as Web.
- **Both:** both groups.
- **Specific tools:** only the enabled tools you select.
- **No tools:** use the LLM without MCP discovery or invocation.

The app filters available tool schemas and checks requested tool calls against the selected scope. Unannotated read tools require approval; known write/destructive tools are excluded. This is not a network sandbox: classified Local servers may still access the network, and external LLM endpoints receive the prompt.

### Suggested MCPs

These are optional examples, not bundled dependencies. Combine whichever ones suit your setup.

| MCP | Suggested scope | What it adds |
| --- | --- | --- |
| [MCPProxy](https://github.com/smart-mcp-proxy/mcpproxy-go) | Tool manager | Central discovery, selection and control of MCP servers and individual tools. Jeebs can also connect to MCP servers directly. |
| [LLM Wiki MCP](https://github.com/jlnkrth/llm-wiki-mcp) | Local | Search a structured personal knowledge base. |
| [Desktop Commander MCP](https://github.com/wonderwhy-er/DesktopCommanderMCP) | Local | Search folders and read files on your computer. |
| [Exa MCP](https://github.com/exa-labs/exa-mcp-server) | Web | Internet search and research. Exa offers API access with a free allowance; check its current limits. |
| [Kiwix MCP](https://github.com/OscillateLabsLLC/kiwix-mcp) | Local | Search offline Wikipedia and other ZIM archives. |
| [PubMed MCP](https://github.com/openpharma-org/pubmed-mcp) | Web | Search biomedical and clinical literature. |
| [RapidOCR MCP](https://github.com/21010/mcp-ocr-api) | Local | Extract text from images and screenshots without a vision LLM or cloud OCR. |

The Local and Web labels **control which tools Jeebs exposes**, not whether a server can access the network. Apply network restrictions separately.

For a cautious setup, use MCPProxy to disable unnecessary tools, particularly anything that writes files, executes commands or changes system state. Jeebs excludes recognisable write/destructive tools and asks for approval before invoking unannotated read tools, but name and annotation checks are not a security boundary. A tool labelled Local is not automatically safe or offline.

Some examples below - 

#### Web-only search

![Web-only Voyager 1 query](assets/jeebs-web.gif)

#### Specific tools: PubMed

![PubMed-only meniscal regeneration search](assets/jeebs-pubmed.gif)

PubMed was expressly authorised for this demonstration.

## Everyday use

- Enter to ask; Shift+Enter to insert a new line. The input grows to four lines and scrolls for longer prompts. Esc to cancel, forget and dismiss when a global shortcut is active (otherwise the window stays visible). Quit, Ctrl+Q (Cmd+Q on macOS), or the window close command exits Jeebs.
- Drag the heading/robot to move the overlay; drag the bottom-right handle to resize.
- PP/TG show prompt-processing and generation speeds when reported by the endpoint; CTX shows reported context usage/capacity where available.
- Copy answer copies the latest response. Export chat saves the complete visible conversation to a timestamped UTF-8 Markdown file and attempts to open its destination folder. On Linux, automatic folder opening requires `xdg-open`. The default directory is `exports/`.
- Old raw MCP results are discarded between turns; the visible questions and answers remain until dismissal. This saves context, but detailed follow-ups may need to retrieve a source again.
- Esc and Quit disconnect active inference and cancel Jeebs-owned tool subprocesses. The model server and MCPProxy remain running. Cancellation of work on an external server depends on its implementation.

Nothing is automatically exported. A configured inference endpoint or MCP server may have its own logs or retention policies.

## Limitations

Small models can (and will) misunderstand retrieved evidence, choose irrelevant tools, hallucinate source details or emit malformed tool calls. Jeebs does not magically solve those problems. Manage expectations accordingly! 

## Licence

MIT.
