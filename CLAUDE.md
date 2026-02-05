# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an MCP (Model Context Protocol) server that provides bash execution and file operation tools. It enables local command execution for MCP-compatible clients like Claude Code or custom Ollama integrations.

## Commands

```bash
# Install (editable mode)
pip install -e .

# Install with dev dependencies
pip install -e ".[dev]"

# Run the MCP server
ollama-tools-mcp
# or: python -m ollama_tools_mcp.server

# Run tests
pytest

# Run single test
pytest tests/test_server.py::TestBash::test_simple_command

# Lint
ruff check .

# Format
ruff format .
```

## Architecture

```
ollama_tools_mcp/
├── __init__.py      # Package version
└── server.py        # MCP server implementation with all tools

tests/
└── test_server.py   # pytest tests for tool handlers
```

### server.py Structure

The server uses the `mcp` library and defines:

1. **Tool definitions** via `@server.list_tools()` - Returns JSON schemas for each tool
2. **Tool handlers** via `@server.call_tool()` - Dispatches to individual `handle_*` functions
3. **Handler functions** - `handle_bash`, `handle_read_file`, `handle_write_file`, `handle_edit_file`, `handle_list_directory`, `handle_search_files`

All handlers are async and return `list[TextContent]`.

### MCP Protocol

The server communicates over stdio using MCP protocol. Entry point is `main()` which starts the async server with `stdio_server()`.

## Tools Provided

| Tool | Purpose |
|------|---------|
| bash | Execute shell commands with timeout support |
| read_file | Read files with line numbers and pagination |
| write_file | Create/overwrite files |
| edit_file | String replacement with uniqueness checks |
| list_directory | List directory contents (recursive optional) |
| search_files | Glob + content regex search |

## Configuration

Constants at top of `server.py`:
- `MAX_OUTPUT_LENGTH = 50000` - Truncation limit for command output
- `DEFAULT_TIMEOUT = 120` - Default bash timeout (seconds)
- `MAX_FILE_SIZE = 10MB` - Maximum file size for read operations
