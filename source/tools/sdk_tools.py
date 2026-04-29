"""Function-tool wrappers for OpenAI Agents SDK.

These mirror the built-in tools provided by claude-agent-sdk (Read/Write/Bash/
Glob/Grep) so that the same agent prompt produces equivalent behavior whether
running on Claude Agent SDK or OpenAI Agents SDK.

WebSearch / WebFetch are NOT wrapped here — OpenAI Agents SDK provides
`WebSearchTool` natively (use directly when needed).
"""
import re
import subprocess
from pathlib import Path
from typing import List

from loguru import logger

try:
    from agents import function_tool
    OPENAI_AGENTS_AVAILABLE = True
except ImportError:
    OPENAI_AGENTS_AVAILABLE = False

    def function_tool(fn):  # noop fallback so import never breaks
        return fn


@function_tool
def Read(file_path: str) -> str:
    """Read a UTF-8 text file from the local filesystem and return its contents."""
    try:
        return Path(file_path).read_text(encoding="utf-8")
    except Exception as e:
        return f"Error reading {file_path}: {e}"


@function_tool
def Write(file_path: str, content: str) -> str:
    """Write content to a file (creates parent dirs, overwrites if exists)."""
    try:
        p = Path(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"File written: {file_path} ({len(content)} bytes)"
    except Exception as e:
        return f"Error writing {file_path}: {e}"


@function_tool
def Bash(command: str, timeout: int = 300) -> str:
    """Run a bash command and return stdout/stderr/returncode (truncated to ~8KB)."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = (
            f"--- stdout ---\n{result.stdout}\n"
            f"--- stderr ---\n{result.stderr}\n"
            f"--- returncode: {result.returncode} ---"
        )
        if len(out) > 8000:
            out = out[:8000] + "\n... [truncated]"
        return out
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout}s"
    except Exception as e:
        return f"Error running bash command: {e}"


@function_tool
def Glob(pattern: str, root: str = ".") -> str:
    """List files matching a glob pattern under root (max 100 results)."""
    try:
        matches = list(Path(root).glob(pattern))
        if not matches:
            return "(no matches)"
        return "\n".join(str(m) for m in matches[:100])
    except Exception as e:
        return f"Error: {e}"


@function_tool
def Grep(pattern: str, file_path: str) -> str:
    """Search for a regex pattern inside a file (max 100 matching lines)."""
    try:
        text = Path(file_path).read_text(encoding="utf-8", errors="ignore")
        matches = [
            f"{i}: {line}"
            for i, line in enumerate(text.splitlines(), 1)
            if re.search(pattern, line)
        ]
        if not matches:
            return "(no matches)"
        return "\n".join(matches[:100])
    except Exception as e:
        return f"Error: {e}"


_TOOL_REGISTRY = {
    "Read": Read,
    "Write": Write,
    "Bash": Bash,
    "Glob": Glob,
    "Grep": Grep,
}


def openai_default_tools(allowed: List[str]) -> List:
    """Return the OpenAI function-tool objects for the names in `allowed`.

    Names with no equivalent (e.g. WebSearch, WebFetch) are silently skipped —
    callers should add `WebSearchTool()` from the openai-agents package
    explicitly when needed.
    """
    if not OPENAI_AGENTS_AVAILABLE:
        logger.warning(
            "openai-agents not installed — openai_default_tools() returns empty list"
        )
        return []
    return [_TOOL_REGISTRY[name] for name in allowed if name in _TOOL_REGISTRY]
