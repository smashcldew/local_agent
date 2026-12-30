# Maverick (ai_core)

[繁體中文](README.md) | English

Current version: **v0.2.0**

A **local-first** AI agent core. By default it runs entirely on local models (`llama` and `gpt-oss` through [Ollama](https://ollama.com)) and depends on no paid cloud API. Paid cloud models are an optional plugin that is off by default.

The goal is a personal agent that remembers you: it keeps memory across sessions, searches past conversations and uses tools (reading and writing files, web search) to get things done, with a clear structure where each major feature has its own place. The command-line interface is mainly in Traditional Chinese.

---

## Features

- **Context size fitted to your computer**: the first run loads the model to measure it, and uses up to 90% of GPU memory. Set `MAVERICK_NUM_CTX` to choose a size yourself.
- **Local first, no cloud dependency**: the core only needs Ollama on your machine. Paid cloud adapters are separate and optional.
- **Pluggable models**: local and cloud models are both just adapters registered in one registry, so switching models does not touch the core.
- **Persistent memory with full-text search**: a SQLite backend (WAL mode) with FTS5 search across sessions. It handles Chinese through a trigram tokenizer and falls back to substring matching for short terms. A JSON backend is kept as a fallback.
- **Context management**: loading and saving sessions, system prompt assembly, conversation compression (keeps the beginning and end, condenses the middle) and file references.
- **Tools**: a central registry manages tool schemas and handlers for reading files, writing files and searching the web.
- **Clear module boundaries**: memory, context, model adapters and tools each have their own folder, and the core stays small.

---

## Credits

Many design ideas come from [**NousResearch/hermes-agent**](https://github.com/nousresearch/hermes-agent) (MIT License), rewritten as a smaller version at the scale of ai_core instead of being copied directly.

| Area | What it draws from Hermes |
|------|----------------------|
| Memory | The SQLite design of `hermes_state`: WAL mode, FTS5 search and the **trigram tokenizer for Chinese** |
| Models | Provider registry and adapter interface, with local (Ollama) and paid cloud adapters kept separate |
| Tools | The `toolsets` idea of grouping tools to control how many go into the prompt |
| Skills | The learnable skill system in `skills/` and the agentskills.io format |

The full porting plan and progress are in [`plan.md`](./plan.md) (in Chinese). The Hermes Agent MIT License is in [`LICENSES/hermes-agent-MIT.txt`](./LICENSES/hermes-agent-MIT.txt), and files adapted from Hermes name their source at the top.

---

## Architecture

```
ai_core/
├── cli.py              # Terminal I/O and command dispatch
├── run_agent.py        # Main agent loop, tool execution, session lifecycle
├── commands.py         # Command definitions and parsing
├── display.py          # Terminal output (banner, spinner, colours)
├── constants.py        # Global paths (~/.maverick/)
├── prompt_builder.py   # System prompt assembly
│
├── memory/             # Memory layer
│   ├── provider.py     #   BaseMemoryProvider / JSONMemoryProvider / SQLiteMemoryProvider (FTS5)
│   └── manager.py      #   MemoryManager: save / load / list / search_sessions
│
├── context/            # Context layer
│   ├── engine.py       #   ContextEngine: load, save and assemble the final prompt
│   ├── compressor.py   #   ContextCompressor: conversation compression
│   ├── curator.py      #   MemoryCurator: memory curation
│   ├── references.py   #   ContextReferences: file references
│   └── usage_estimate.py  # TokenEstimator: token estimates
│
├── adapters/           # Model layer
│   ├── base_adapter.py #   BaseAdapter (ABC)
│   ├── registry.py     #   AdapterRegistry
│   ├── llama_adapter.py
│   ├── gpt-oss_adapter.py
│   └── cloud/          #   Optional cloud adapters (off by default)
│
├── skills/             # Skills
├── tools/              # Tools
│   ├── registry.py     #   ToolRegistry: schema + handler
│   ├── toolsets.py     #   Tool groups
│   ├── files_browser.py#   read_local_file
│   ├── file_editor.py  #   write_local_file
│   ├── skills_tool.py
│   └── web_search.py   #   search_web
│
└── LICENSES/           # Third-party licenses (Hermes Agent MIT)
```

---

## Requirements

- Python 3.11+
- [Ollama](https://ollama.com) with a model pulled (`gpt-oss` by default, `llama` also supported):
  ```bash
  ollama pull gpt-oss:20b
  ```
- Python packages: `requests`, `duckduckgo_search`

---

## Usage

```bash
python cli.py
```

This opens an interactive terminal. The default model is `gpt-oss` (switch with `/models switch llama`), and memory is stored in `~/.maverick/memory/maverick.db`. Set the `MAVERICK_HOME` environment variable to change the base folder.

| Command | Description |
|------|------|
| `/models [ls \| switch <name>]` | List or switch models |
| `/tools [ls \| use <group>]` | List or switch tool groups (full / core / readonly / chat) |
| `/search <keyword>` | Full-text search across all past conversations |
| `/session [ls \| switch <name>]` | Switch between conversations |
| `/ref [add <file> \| ls \| clear]` | Attach reference files |
| `/new`, `/help`, `/exit` | New topic / help / quit |

## Cloud models (optional, off by default)

To use a paid, OpenAI-compatible cloud model:

```bash
export MAVERICK_ENABLE_CLOUD=1          # enable adapters/cloud/
export OPENAI_API_KEY=sk-...            # your key
export OPENAI_BASE_URL=https://api.openai.com/v1   # optional, can point to OpenRouter or your own server
export OPENAI_MODEL=gpt-4o-mini         # optional
python cli.py
# then: /models switch openai
```

Without `MAVERICK_ENABLE_CLOUD`, `adapters/cloud/` is never loaded and `/models ls` shows local models only.

---

## License

Parts adapted from Hermes Agent are used under its MIT License. The full text is in `LICENSES/hermes-agent-MIT.txt`.
