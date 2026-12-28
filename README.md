# AskJeebs

A tiny, ephemeral desktop assistant for local LLMs and MCP tools, accompanied by an increasingly distressed robot.

Summon Jeebs, ask a question, ask a follow-up if you need to, then hit Esc. The conversation is forgotten unless you explicitly export it.

### Watch Jeebs at work

![Local knowledge base: two-turn Sifu query](assets/jeebs-demo.gif)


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

Useful examples include [LLM Wiki MCP](https://github.com/jlnkrth/llm-wiki-mcp) for personal knowledge bases and web-search MCPs of your choice and [KIWIX MCP](https://github.com/OscillateLabsLLC/kiwix-mcp) for offline Wikipedia searching (ZIM files).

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
