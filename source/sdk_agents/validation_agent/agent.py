"""ValidationAgent — validates a generated Excel financial model.

For Claude SDK, validation resumes the previous session to retain ROW_MAP context.
For OpenAI Agents SDK, no resume is available; the prompt is self-contained
(it instructs the agent to re-read the Excel file directly).
"""
from typing import Any, Dict, Optional

from sdk_agents.base import AgentBase, ProviderSDK
from sdk_agents.validation_agent.prompt import VALIDATION_PROMPT


class ValidationAgent(AgentBase):
    """Validates a previously-generated Excel model."""

    def __init__(
        self,
        id: Optional[str] = None,
        provider_sdk: Optional[ProviderSDK] = None,
        verbose: bool = True,
    ):
        super().__init__(
            id=id,
            provider_sdk=provider_sdk,
            allowed_tools=["Read", "Write", "Bash", "Glob", "Grep"],
            permission_mode="bypassPermissions",
            verbose=verbose,
        )

    async def run(
        self,
        excel_path: str,
        session_id: Optional[str] = None,
        **_: Any,
    ) -> Dict[str, Any]:
        prompt = VALIDATION_PROMPT.format(output_path=excel_path)
        try:
            # `resume` is only honored on Claude path; ignored on OpenAI.
            result, sid = await self._run(prompt, resume=session_id)
            return {
                "success": True,
                "validation_result": result,
                "session_id": sid,
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "session_id": session_id,
            }
