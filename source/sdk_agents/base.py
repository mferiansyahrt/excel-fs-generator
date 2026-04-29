"""Base class for SDK-powered agents — supports Claude Agent SDK and OpenAI Agents SDK.

Provider is selected via `provider_sdk` arg or env `PROVIDER_SDK`:
  - "claude" → claude_agent_sdk.query()
  - "openai" → agents.Runner.run()
"""
import os
from abc import ABC, abstractmethod
from datetime import datetime
from types import SimpleNamespace
from typing import Any, Dict, List, Literal, Optional, Tuple

from loguru import logger

from config import settings
from tools.token_tracker import TokenTracker

# ── Lazy import: claude-agent-sdk ────────────────────────────────────────────
try:
    from claude_agent_sdk import (
        query as _claude_query,
        ClaudeAgentOptions,
        SystemMessage,
        ResultMessage,
        AssistantMessage,
    )
    CLAUDE_SDK_AVAILABLE = True
except ImportError:
    CLAUDE_SDK_AVAILABLE = False

# ── Lazy import: openai-agents ───────────────────────────────────────────────
try:
    from agents import Agent as _OpenAIAgent, Runner as _OpenAIRunner
    OPENAI_AGENTS_AVAILABLE = True
except ImportError:
    OPENAI_AGENTS_AVAILABLE = False


# Backward-compat — old name still works
AGENT_SDK_AVAILABLE = CLAUDE_SDK_AVAILABLE


ProviderSDK = Literal["claude", "openai"]


class AgentBase(ABC):
    """Abstract base for any agent that calls Claude or OpenAI Agents SDK.

    Subclasses must implement async run(**kwargs).
    """

    def __init__(
        self,
        id: Optional[str] = None,
        provider_sdk: Optional[ProviderSDK] = None,
        allowed_tools: Optional[List[str]] = None,
        permission_mode: str = "bypassPermissions",
        verbose: bool = True,
        max_turns: int = 60,
        max_thinking_tokens: int = 8000,
        cwd: Optional[str] = None,
        system_instructions: str = "",
    ):
        self.provider_sdk: ProviderSDK = provider_sdk or settings.PROVIDER_SDK
        self.allowed_tools = allowed_tools or [
            "Read", "Write", "Bash", "Glob", "Grep", "WebSearch", "WebFetch"
        ]
        self.permission_mode = permission_mode
        self.verbose = verbose
        self.max_turns = max_turns
        self.max_thinking_tokens = max_thinking_tokens
        self.cwd = cwd or os.getcwd()
        self.system_instructions = system_instructions
        self.token_tracker = TokenTracker()
        self._messages: List[Any] = []

        if self.provider_sdk == "claude":
            if not CLAUDE_SDK_AVAILABLE:
                raise ImportError(
                    "claude-agent-sdk not installed. pip install claude-agent-sdk"
                )
            self.id = id or settings.DEFAULT_CLAUDE_MODEL
        elif self.provider_sdk == "openai":
            if not OPENAI_AGENTS_AVAILABLE:
                raise ImportError(
                    "openai-agents not installed. pip install openai-agents"
                )
            self.id = id or settings.DEFAULT_OPENAI_MODEL
        else:
            raise ValueError(f"Unknown provider_sdk: {self.provider_sdk!r}")

    # ── Logging ──────────────────────────────────────────────────────────────
    def _log(self, message: str):
        if self.verbose:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] {message}")

    # ── Dispatch ─────────────────────────────────────────────────────────────
    async def _run(
        self,
        prompt: str,
        resume: Optional[str] = None,
    ) -> Tuple[str, Optional[str]]:
        if self.provider_sdk == "claude":
            return await self._run_claude(prompt, resume)
        return await self._run_openai(prompt, resume)

    # ── Claude Agent SDK path ────────────────────────────────────────────────
    async def _run_claude(
        self,
        prompt: str,
        resume: Optional[str] = None,
    ) -> Tuple[str, Optional[str]]:
        options_dict: Dict[str, Any] = {
            "allowed_tools": self.allowed_tools,
            "permission_mode": self.permission_mode,
            "model": self.id,
            "max_turns": self.max_turns,
            "max_thinking_tokens": self.max_thinking_tokens,
            "cwd": self.cwd,
            "include_partial_messages": False,
            "stderr": lambda line: logger.debug(f"[CLI] {line}") if self.verbose else None,
        }
        if resume:
            options_dict["resume"] = resume
        options = ClaudeAgentOptions(**options_dict)
        self._log(
            f"🚀 [claude] Starting query (model={self.id}, max_turns={self.max_turns}, "
            f"max_thinking={self.max_thinking_tokens}, resume={bool(resume)})"
        )

        result = ""
        session_id: Optional[str] = resume

        async for message in _claude_query(prompt=prompt, options=options):
            self._messages.append(message)

            if isinstance(message, SystemMessage):
                if message.subtype == 'init' and 'session_id' in message.data:
                    if not resume:
                        session_id = message.data['session_id']
                    self._log(f"Session: {session_id}")
                elif message.subtype == 'tool_use' and self.verbose:
                    tool_name = message.data.get('tool', 'unknown')
                    self._log(f"  Tool: {tool_name}")

            elif isinstance(message, AssistantMessage):
                if self.verbose and message.content:
                    for block in message.content:
                        if hasattr(block, 'text') and block.text:
                            preview = block.text.strip().replace("\n", " ")
                            if len(preview) > 300:
                                preview = preview[:300] + "..."
                            self._log(f"  💬 Assistant: {preview}")
                        elif hasattr(block, 'name'):
                            tool_name = block.name
                            tool_input = getattr(block, 'input', {}) or {}
                            hint = ""
                            if tool_name == "Bash":
                                cmd = str(tool_input.get('command', ''))[:200]
                                hint = f" → {cmd}"
                            elif tool_name in ("Write", "Read", "Edit"):
                                fp = tool_input.get('file_path', '')
                                hint = f" → {fp}"
                            elif tool_name in ("Glob", "Grep"):
                                hint = f" → {tool_input.get('pattern', '')}"
                            self._log(f"  🔧 Tool: {tool_name}{hint}")
                        elif hasattr(block, 'content') and hasattr(block, 'tool_use_id'):
                            content = block.content
                            if isinstance(content, list):
                                for c in content:
                                    if isinstance(c, dict) and c.get('type') == 'text':
                                        text = c.get('text', '')[:200]
                                        self._log(f"  ✅ Tool result: {text}")
                                        break
                            elif isinstance(content, str):
                                self._log(f"  ✅ Tool result: {content[:200]}")

            elif isinstance(message, ResultMessage):
                if message.result:
                    result = message.result
                if message.session_id:
                    session_id = message.session_id
                self.token_tracker.update_from_message(message)
                if self.verbose:
                    cost = getattr(message, 'total_cost_usd', 0) or 0
                    dur = getattr(message, 'duration_ms', 0) or 0
                    self._log(f"  Completed in {dur}ms, cost: ${cost:.4f}")

        return result, session_id

    # ── OpenAI Agents SDK path ───────────────────────────────────────────────
    async def _run_openai(
        self,
        prompt: str,
        resume: Optional[str] = None,
    ) -> Tuple[str, Optional[str]]:
        # OpenAI Agents SDK has no built-in resume — `resume` arg is ignored.
        # The validation prompt is self-contained (re-reads the Excel file),
        # so this loses no functionality.
        if resume:
            self._log(f"⚠️ [openai] resume={resume} ignored (not supported)")

        from tools.sdk_tools import openai_default_tools  # local import to avoid cycle
        tools = openai_default_tools(self.allowed_tools)

        agent = _OpenAIAgent(
            name=self.__class__.__name__,
            instructions=self.system_instructions,
            model=self.id,
            tools=tools,
        )
        self._log(
            f"🚀 [openai] Starting Runner.run (model={self.id}, "
            f"max_turns={self.max_turns}, tools={[t.name if hasattr(t, 'name') else str(t) for t in tools]})"
        )

        run_result = await _OpenAIRunner.run(
            starting_agent=agent,
            input=prompt,
            max_turns=self.max_turns,
        )

        # Extract token usage from raw responses
        try:
            for raw in (getattr(run_result, "raw_responses", None) or []):
                usage = getattr(raw, "usage", None)
                if not usage:
                    continue
                fake_msg = SimpleNamespace(
                    usage={
                        "input_tokens": getattr(usage, "input_tokens", 0) or 0,
                        "output_tokens": getattr(usage, "output_tokens", 0) or 0,
                        "cache_read_input_tokens": 0,
                        "cache_creation_input_tokens": 0,
                    },
                    total_cost_usd=0.0,
                    duration_ms=0,
                    model=self.id,
                    session_id=None,
                )
                self.token_tracker.update_from_message(fake_msg)
        except Exception as e:
            logger.warning(f"OpenAI token extraction failed: {e}")

        # Surface tool-call traces for visibility (parallel to claude logging)
        try:
            for item in (getattr(run_result, "new_items", None) or []):
                kind = type(item).__name__
                if kind == "ToolCallItem":
                    raw = getattr(item, "raw_item", None)
                    name = getattr(raw, "name", None) or getattr(raw, "type", "tool")
                    self._log(f"  🔧 Tool: {name}")
                elif kind == "ToolCallOutputItem":
                    out = str(getattr(item, "output", ""))[:200]
                    self._log(f"  ✅ Tool result: {out}")
                elif kind == "MessageOutputItem":
                    raw = getattr(item, "raw_item", None)
                    text = getattr(raw, "content", "") if raw else ""
                    if isinstance(text, list):
                        text = "".join(getattr(t, "text", "") for t in text if hasattr(t, "text"))
                    if text:
                        self._log(f"  💬 Assistant: {str(text)[:300]}")
        except Exception as e:
            logger.debug(f"OpenAI new_items inspection skipped: {e}")

        final_text = getattr(run_result, "final_output", None) or ""
        if not isinstance(final_text, str):
            final_text = str(final_text)

        # OpenAI Agents SDK does not expose a session id; return None.
        return final_text, None

    @abstractmethod
    async def run(self, **kwargs) -> Dict[str, Any]:
        """Subclasses implement task-specific orchestration here."""
        ...


# ── Backward-compat alias ────────────────────────────────────────────────────
ClaudeSDKAgentBase = AgentBase
