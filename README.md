# Ollama Tools MCP Server

An MCP (Model Context Protocol) server that provides bash execution and file operation tools. This server can be used with Claude Code, Ollama, or any MCP-compatible client to enable local command execution capabilities.

## Features

- **bash** - Execute shell commands with timeout and working directory support
- **read_file** - Read files with line numbers, offset, and limit support
- **write_file** - Create or overwrite files, auto-creates parent directories
- **edit_file** - String replacement editing with uniqueness checks
- **list_directory** - List directory contents with recursive and hidden file options
- **search_files** - Glob pattern matching and content search with regex

## Installation

```bash
# Clone and install
cd ollama-tools-mcp
pip install -e .

# Or install with dev dependencies
pip install -e ".[dev]"
```

## Usage

### With Claude Code

Add to your Claude Code MCP configuration (`~/.claude/settings.json`):

```json
{
  "mcpServers": {
    "ollama-tools": {
      "command": "ollama-tools-mcp"
    }
  }
}
```

Or with Python path explicitly:

```json
{
  "mcpServers": {
    "ollama-tools": {
      "command": "python",
      "args": ["-m", "ollama_tools_mcp.server"]
    }
  }
}
```

### With Ollama (via MCP client)

Use any MCP client library to connect to this server. The server communicates over stdio using the MCP protocol.

```python
# Example using mcp client
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

server_params = StdioServerParameters(
    command="ollama-tools-mcp",
    args=[],
)

async with stdio_client(server_params) as (read, write):
    async with ClientSession(read, write) as session:
        await session.initialize()

        # List available tools
        tools = await session.list_tools()

        # Call a tool
        result = await session.call_tool("bash", {"command": "ls -la"})
```

### Direct Execution

```bash
# Run the server directly
ollama-tools-mcp

# Or via Python
python -m ollama_tools_mcp.server
```

## Tool Reference

### bash

Execute a bash command.

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| command | string | yes | The bash command to execute |
| working_directory | string | no | Working directory for the command |
| timeout | integer | no | Timeout in seconds (default: 120, max: 600) |

### read_file

Read file contents with line numbers.

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| path | string | yes | Path to the file |
| offset | integer | no | Starting line number (default: 1) |
| limit | integer | no | Maximum lines to read (default: 2000) |

### write_file

Write content to a file.

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| path | string | yes | Path to the file |
| content | string | yes | Content to write |

### edit_file

Edit a file by string replacement.

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| path | string | yes | Path to the file |
| old_string | string | yes | String to find |
| new_string | string | yes | Replacement string |
| replace_all | boolean | no | Replace all occurrences (default: false) |

### list_directory

List directory contents.

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| path | string | no | Directory path (default: ".") |
| recursive | boolean | no | List recursively up to 3 levels (default: false) |
| include_hidden | boolean | no | Include hidden files (default: false) |

### search_files

Search for files by pattern or content.

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| path | string | no | Directory to search (default: ".") |
| pattern | string | no | Glob pattern (default: "**/*") |
| content | string | no | Regex pattern to search in file contents |
| max_results | integer | no | Maximum results (default: 100) |

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run linter
ruff check .

# Format code
ruff format .
```

## Security Considerations

This server executes commands with the permissions of the user running it. When exposing this server:

- Commands run with full user permissions
- No sandboxing is applied
- File operations can modify any file the user has access to

Only use this server in trusted environments or with appropriate access controls.

## License

MIT
