"""MCP server with bash execution and file operation tools."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import aiofiles
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    TextContent,
    Tool,
)

# Configuration
MAX_OUTPUT_LENGTH = 50000
DEFAULT_TIMEOUT = 120
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

server = Server("ollama-tools-mcp")


def truncate_output(output: str, max_length: int = MAX_OUTPUT_LENGTH) -> str:
    """Truncate output if it exceeds max length."""
    if len(output) > max_length:
        return output[:max_length] + f"\n\n... [truncated, {len(output) - max_length} chars omitted]"
    return output


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List all available tools."""
    return [
        Tool(
            name="bash",
            description=(
                "Execute a bash command on the system. Use this for running shell commands, "
                "git operations, package management, etc. Commands run with the user's permissions. "
                "Working directory persists between calls within a session."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The bash command to execute",
                    },
                    "working_directory": {
                        "type": "string",
                        "description": "Optional working directory for the command. Defaults to current directory.",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": f"Timeout in seconds (default: {DEFAULT_TIMEOUT}, max: 600)",
                        "default": DEFAULT_TIMEOUT,
                    },
                },
                "required": ["command"],
            },
        ),
        Tool(
            name="read_file",
            description=(
                "Read the contents of a file. Returns the file content with line numbers. "
                "Supports text files and handles various encodings. For large files, use "
                "offset and limit parameters."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Absolute or relative path to the file to read",
                    },
                    "offset": {
                        "type": "integer",
                        "description": "Line number to start reading from (1-indexed)",
                        "default": 1,
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of lines to read",
                        "default": 2000,
                    },
                },
                "required": ["path"],
            },
        ),
        Tool(
            name="write_file",
            description=(
                "Write content to a file. Creates the file if it doesn't exist, "
                "or overwrites if it does. Creates parent directories as needed."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Absolute or relative path to the file to write",
                    },
                    "content": {
                        "type": "string",
                        "description": "The content to write to the file",
                    },
                },
                "required": ["path", "content"],
            },
        ),
        Tool(
            name="edit_file",
            description=(
                "Edit a file by replacing a specific string with another. "
                "The old_string must be unique in the file to avoid ambiguous replacements. "
                "Use replace_all=true to replace all occurrences."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path to the file to edit",
                    },
                    "old_string": {
                        "type": "string",
                        "description": "The exact string to find and replace",
                    },
                    "new_string": {
                        "type": "string",
                        "description": "The string to replace it with",
                    },
                    "replace_all": {
                        "type": "boolean",
                        "description": "If true, replace all occurrences. If false, fail if not unique.",
                        "default": False,
                    },
                },
                "required": ["path", "old_string", "new_string"],
            },
        ),
        Tool(
            name="list_directory",
            description=(
                "List contents of a directory. Returns file/directory names with basic info. "
                "Use for exploring the filesystem structure."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path to the directory to list. Defaults to current directory.",
                        "default": ".",
                    },
                    "recursive": {
                        "type": "boolean",
                        "description": "If true, list recursively (max 3 levels deep)",
                        "default": False,
                    },
                    "include_hidden": {
                        "type": "boolean",
                        "description": "If true, include hidden files (starting with .)",
                        "default": False,
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="search_files",
            description=(
                "Search for files matching a pattern or containing specific text. "
                "Uses glob patterns for file matching and regex for content search."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory to search in",
                        "default": ".",
                    },
                    "pattern": {
                        "type": "string",
                        "description": "Glob pattern for file names (e.g., '*.py', '**/*.ts')",
                    },
                    "content": {
                        "type": "string",
                        "description": "Text or regex pattern to search for within files",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of results to return",
                        "default": 100,
                    },
                },
                "required": [],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Handle tool calls."""
    try:
        if name == "bash":
            return await handle_bash(arguments)
        elif name == "read_file":
            return await handle_read_file(arguments)
        elif name == "write_file":
            return await handle_write_file(arguments)
        elif name == "edit_file":
            return await handle_edit_file(arguments)
        elif name == "list_directory":
            return await handle_list_directory(arguments)
        elif name == "search_files":
            return await handle_search_files(arguments)
        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]
    except Exception as e:
        return [TextContent(type="text", text=f"Error: {type(e).__name__}: {str(e)}")]


async def handle_bash(arguments: dict[str, Any]) -> list[TextContent]:
    """Execute a bash command."""
    command = arguments["command"]
    working_dir = arguments.get("working_directory", os.getcwd())
    timeout = min(arguments.get("timeout", DEFAULT_TIMEOUT), 600)

    try:
        process = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=working_dir,
        )

        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)

        output_parts = []
        if stdout:
            output_parts.append(f"STDOUT:\n{stdout.decode('utf-8', errors='replace')}")
        if stderr:
            output_parts.append(f"STDERR:\n{stderr.decode('utf-8', errors='replace')}")

        output = "\n\n".join(output_parts) if output_parts else "(no output)"
        output = truncate_output(output)

        exit_info = f"Exit code: {process.returncode}"
        return [TextContent(type="text", text=f"{output}\n\n{exit_info}")]

    except asyncio.TimeoutError:
        return [TextContent(type="text", text=f"Command timed out after {timeout} seconds")]


async def handle_read_file(arguments: dict[str, Any]) -> list[TextContent]:
    """Read a file with line numbers."""
    path = Path(arguments["path"]).expanduser().resolve()
    offset = max(1, arguments.get("offset", 1))
    limit = arguments.get("limit", 2000)

    if not path.exists():
        return [TextContent(type="text", text=f"File not found: {path}")]

    if not path.is_file():
        return [TextContent(type="text", text=f"Not a file: {path}")]

    file_size = path.stat().st_size
    if file_size > MAX_FILE_SIZE:
        return [TextContent(type="text", text=f"File too large: {file_size} bytes (max {MAX_FILE_SIZE})")]

    try:
        async with aiofiles.open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = await f.readlines()

        total_lines = len(lines)
        start_idx = offset - 1
        end_idx = min(start_idx + limit, total_lines)

        selected_lines = lines[start_idx:end_idx]
        numbered_lines = [
            f"{i + offset:6d}\t{line.rstrip()}" for i, line in enumerate(selected_lines)
        ]

        content = "\n".join(numbered_lines)
        header = f"File: {path} (lines {offset}-{end_idx} of {total_lines})\n"

        return [TextContent(type="text", text=header + content)]

    except Exception as e:
        return [TextContent(type="text", text=f"Error reading file: {e}")]


async def handle_write_file(arguments: dict[str, Any]) -> list[TextContent]:
    """Write content to a file."""
    path = Path(arguments["path"]).expanduser().resolve()
    content = arguments["content"]

    try:
        path.parent.mkdir(parents=True, exist_ok=True)

        async with aiofiles.open(path, "w", encoding="utf-8") as f:
            await f.write(content)

        return [TextContent(type="text", text=f"Successfully wrote {len(content)} bytes to {path}")]

    except Exception as e:
        return [TextContent(type="text", text=f"Error writing file: {e}")]


async def handle_edit_file(arguments: dict[str, Any]) -> list[TextContent]:
    """Edit a file by string replacement."""
    path = Path(arguments["path"]).expanduser().resolve()
    old_string = arguments["old_string"]
    new_string = arguments["new_string"]
    replace_all = arguments.get("replace_all", False)

    if not path.exists():
        return [TextContent(type="text", text=f"File not found: {path}")]

    try:
        async with aiofiles.open(path, "r", encoding="utf-8") as f:
            content = await f.read()

        count = content.count(old_string)

        if count == 0:
            return [TextContent(type="text", text=f"String not found in file: {repr(old_string[:100])}")]

        if count > 1 and not replace_all:
            return [TextContent(
                type="text",
                text=f"String found {count} times. Use replace_all=true to replace all, or provide more context."
            )]

        new_content = content.replace(old_string, new_string) if replace_all else content.replace(
            old_string, new_string, 1
        )

        async with aiofiles.open(path, "w", encoding="utf-8") as f:
            await f.write(new_content)

        return [TextContent(
            type="text",
            text=f"Successfully replaced {count if replace_all else 1} occurrence(s) in {path}"
        )]

    except Exception as e:
        return [TextContent(type="text", text=f"Error editing file: {e}")]


async def handle_list_directory(arguments: dict[str, Any]) -> list[TextContent]:
    """List directory contents."""
    path = Path(arguments.get("path", ".")).expanduser().resolve()
    recursive = arguments.get("recursive", False)
    include_hidden = arguments.get("include_hidden", False)

    if not path.exists():
        return [TextContent(type="text", text=f"Directory not found: {path}")]

    if not path.is_dir():
        return [TextContent(type="text", text=f"Not a directory: {path}")]

    try:
        entries = []
        max_depth = 3 if recursive else 1

        def list_dir(dir_path: Path, depth: int = 0):
            if depth >= max_depth:
                return

            try:
                for entry in sorted(dir_path.iterdir()):
                    if not include_hidden and entry.name.startswith("."):
                        continue

                    rel_path = entry.relative_to(path)
                    prefix = "  " * depth

                    if entry.is_dir():
                        entries.append(f"{prefix}{rel_path}/")
                        if recursive:
                            list_dir(entry, depth + 1)
                    else:
                        size = entry.stat().st_size
                        entries.append(f"{prefix}{rel_path} ({size} bytes)")
            except PermissionError:
                entries.append(f"{'  ' * depth}[permission denied]")

        list_dir(path)

        if not entries:
            return [TextContent(type="text", text=f"Directory is empty: {path}")]

        return [TextContent(type="text", text=f"Contents of {path}:\n" + "\n".join(entries))]

    except Exception as e:
        return [TextContent(type="text", text=f"Error listing directory: {e}")]


async def handle_search_files(arguments: dict[str, Any]) -> list[TextContent]:
    """Search for files by pattern or content."""
    import re
    from glob import iglob

    path = Path(arguments.get("path", ".")).expanduser().resolve()
    pattern = arguments.get("pattern", "**/*")
    content_pattern = arguments.get("content")
    max_results = arguments.get("max_results", 100)

    if not path.exists():
        return [TextContent(type="text", text=f"Directory not found: {path}")]

    results = []
    content_regex = re.compile(content_pattern) if content_pattern else None

    try:
        for match in iglob(str(path / pattern), recursive=True):
            if len(results) >= max_results:
                results.append(f"... (truncated, max {max_results} results)")
                break

            match_path = Path(match)
            if not match_path.is_file():
                continue

            if content_regex:
                try:
                    with open(match_path, "r", encoding="utf-8", errors="ignore") as f:
                        file_content = f.read()

                    matches = list(content_regex.finditer(file_content))
                    if matches:
                        rel_path = match_path.relative_to(path) if match_path.is_relative_to(path) else match_path
                        results.append(f"{rel_path}: {len(matches)} match(es)")
                except Exception:
                    pass
            else:
                rel_path = match_path.relative_to(path) if match_path.is_relative_to(path) else match_path
                results.append(str(rel_path))

        if not results:
            return [TextContent(type="text", text="No files found matching criteria")]

        return [TextContent(type="text", text=f"Found {len(results)} file(s):\n" + "\n".join(results))]

    except Exception as e:
        return [TextContent(type="text", text=f"Error searching: {e}")]


def main():
    """Run the MCP server."""
    import asyncio

    async def run():
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())

    asyncio.run(run())


if __name__ == "__main__":
    main()
