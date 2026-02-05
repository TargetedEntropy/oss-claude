"""Tests for the MCP server tools."""

import tempfile
from pathlib import Path

import pytest

from ollama_tools_mcp.server import (
    handle_bash,
    handle_edit_file,
    handle_list_directory,
    handle_read_file,
    handle_write_file,
)


@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


class TestBash:
    async def test_simple_command(self):
        result = await handle_bash({"command": "echo hello"})
        assert len(result) == 1
        assert "hello" in result[0].text
        assert "Exit code: 0" in result[0].text

    async def test_command_with_stderr(self):
        result = await handle_bash({"command": "echo error >&2"})
        assert "STDERR" in result[0].text
        assert "error" in result[0].text

    async def test_command_failure(self):
        result = await handle_bash({"command": "exit 1"})
        assert "Exit code: 1" in result[0].text

    async def test_working_directory(self, temp_dir):
        result = await handle_bash({
            "command": "pwd",
            "working_directory": str(temp_dir),
        })
        assert str(temp_dir) in result[0].text


class TestReadFile:
    async def test_read_file(self, temp_dir):
        test_file = temp_dir / "test.txt"
        test_file.write_text("line1\nline2\nline3\n")

        result = await handle_read_file({"path": str(test_file)})
        assert "line1" in result[0].text
        assert "line2" in result[0].text
        assert "line3" in result[0].text

    async def test_read_file_with_offset(self, temp_dir):
        test_file = temp_dir / "test.txt"
        test_file.write_text("line1\nline2\nline3\n")

        result = await handle_read_file({"path": str(test_file), "offset": 2, "limit": 1})
        assert "line2" in result[0].text
        assert "line1" not in result[0].text

    async def test_read_nonexistent_file(self):
        result = await handle_read_file({"path": "/nonexistent/file.txt"})
        assert "File not found" in result[0].text


class TestWriteFile:
    async def test_write_file(self, temp_dir):
        test_file = temp_dir / "output.txt"
        content = "test content"

        result = await handle_write_file({"path": str(test_file), "content": content})
        assert "Successfully wrote" in result[0].text
        assert test_file.read_text() == content

    async def test_write_creates_directories(self, temp_dir):
        test_file = temp_dir / "subdir" / "nested" / "file.txt"
        content = "nested content"

        result = await handle_write_file({"path": str(test_file), "content": content})
        assert "Successfully wrote" in result[0].text
        assert test_file.read_text() == content


class TestEditFile:
    async def test_edit_file(self, temp_dir):
        test_file = temp_dir / "edit.txt"
        test_file.write_text("hello world")

        result = await handle_edit_file({
            "path": str(test_file),
            "old_string": "world",
            "new_string": "universe",
        })
        assert "Successfully replaced" in result[0].text
        assert test_file.read_text() == "hello universe"

    async def test_edit_file_not_unique(self, temp_dir):
        test_file = temp_dir / "edit.txt"
        test_file.write_text("hello hello")

        result = await handle_edit_file({
            "path": str(test_file),
            "old_string": "hello",
            "new_string": "hi",
        })
        assert "found 2 times" in result[0].text

    async def test_edit_file_replace_all(self, temp_dir):
        test_file = temp_dir / "edit.txt"
        test_file.write_text("hello hello")

        result = await handle_edit_file({
            "path": str(test_file),
            "old_string": "hello",
            "new_string": "hi",
            "replace_all": True,
        })
        assert "Successfully replaced 2" in result[0].text
        assert test_file.read_text() == "hi hi"


class TestListDirectory:
    async def test_list_directory(self, temp_dir):
        (temp_dir / "file1.txt").touch()
        (temp_dir / "file2.py").touch()
        (temp_dir / "subdir").mkdir()

        result = await handle_list_directory({"path": str(temp_dir)})
        assert "file1.txt" in result[0].text
        assert "file2.py" in result[0].text
        assert "subdir/" in result[0].text

    async def test_list_directory_recursive(self, temp_dir):
        (temp_dir / "subdir").mkdir()
        (temp_dir / "subdir" / "nested.txt").touch()

        result = await handle_list_directory({
            "path": str(temp_dir),
            "recursive": True,
        })
        assert "nested.txt" in result[0].text

    async def test_list_hidden_files(self, temp_dir):
        (temp_dir / ".hidden").touch()
        (temp_dir / "visible").touch()

        result_no_hidden = await handle_list_directory({"path": str(temp_dir)})
        assert ".hidden" not in result_no_hidden[0].text
        assert "visible" in result_no_hidden[0].text

        result_with_hidden = await handle_list_directory({
            "path": str(temp_dir),
            "include_hidden": True,
        })
        assert ".hidden" in result_with_hidden[0].text
