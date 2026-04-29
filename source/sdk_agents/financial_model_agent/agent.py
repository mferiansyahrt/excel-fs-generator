"""FinancialModelAgent — builds 10-sheet Excel financial model via Claude or OpenAI Agents SDK."""
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from sdk_agents.base import AgentBase, ProviderSDK
from sdk_agents.financial_model_agent.prompt import (
    CROSS_SHEET_REFERENCE_MAP,
    FINANCIAL_MODEL_SKILL_PROMPT,
)
from config import FinancialModelConfig


class FinancialModelAgent(AgentBase):
    """Generates a 10-sheet Excel financial feasibility model.

    Uses a 5-script split strategy: agent writes Python scripts to disk and
    executes them with Bash, building the workbook incrementally to avoid
    context limits.

    Backend is controlled by `provider_sdk` ("claude" or "openai") or env
    var PROVIDER_SDK.
    """

    def __init__(
        self,
        id: Optional[str] = None,
        provider_sdk: Optional[ProviderSDK] = None,
        verbose: bool = True,
    ):
        super().__init__(
            id=id,
            provider_sdk=provider_sdk,
            allowed_tools=["Read", "Write", "Bash", "Glob", "Grep", "WebSearch", "WebFetch"],
            permission_mode="bypassPermissions",
            verbose=verbose,
        )

    async def run(
        self,
        session_dir: Path,
        temp_paths: Dict[str, Path],
        model_name: str,
        config: FinancialModelConfig,
        context_path: Optional[str] = None,
        context_content: Optional[str] = None,
        business_type: Optional[str] = None,
        province: Optional[str] = None,
        city: Optional[str] = None,
        district: Optional[str] = None,
        subdistrict: Optional[str] = None,
        **_: Any,
    ) -> Tuple[str, Optional[str]]:
        prompt = self._build_prompt(
            session_dir=session_dir,
            temp_paths=temp_paths,
            model_name=model_name,
            config=config,
            context_path=context_path,
            context_content=context_content,
            business_type=business_type,
            province=province,
            city=city,
            district=district,
            subdistrict=subdistrict,
        )
        return await self._run(prompt)

    def _build_prompt(
        self,
        session_dir: Path,
        temp_paths: Dict[str, Path],
        model_name: str,
        config: FinancialModelConfig,
        context_path: Optional[str],
        context_content: Optional[str],
        business_type: Optional[str],
        province: Optional[str],
        city: Optional[str],
        district: Optional[str],
        subdistrict: Optional[str],
    ) -> str:
        if context_path:
            context_instruction = f"Read the business context from: {context_path}"
        elif context_content:
            context_instruction = f"Use this business context:\n\n{context_content}"
        else:
            raise ValueError("Either context_path or context_content must be provided")

        business_hint = f"\nBusiness type hint: {business_type}" if business_type else ""

        region_parts = []
        if province:
            region_parts.append(f"Province: {province}")
        if city:
            region_parts.append(f"City/Kabupaten: {city}")
        if district:
            region_parts.append(f"District/Kecamatan: {district}")
        if subdistrict:
            region_parts.append(f"Subdistrict/Kelurahan: {subdistrict}")
        region_info = (
            "\n**Feasibility Study Region:**\n" + "\n".join(f"- {r}" for r in region_parts)
            if region_parts else ""
        )

        return f"""You are a financial modeling expert. Create a COMPLETE 10-sheet Excel financial model.

## TASK
{context_instruction}
{business_hint}

**Model name:** {model_name}
**Projection years:** {config.projection_years}
{region_info}

## FILE PATHS (USE EXACTLY AS PROVIDED)

**Session folder:** {session_dir}
**Excel output file:** {temp_paths['excel_file']}

**Build scripts:**
- Script 1: {temp_paths['script_1']}
- Script 2: {temp_paths['script_2']}
- Script 3: {temp_paths['script_3']}
- Script 4: {temp_paths['script_4']}
- Script 5: {temp_paths['script_5']}

IMPORTANT: Use these EXACT file paths. Do NOT modify or create different paths.

## CRITICAL REQUIREMENTS

1. **USE EXCEL FORMULAS** - All sheets (except ASSUMPTIONS values) must use formulas
2. **10-SHEET STRUCTURE** - Create ALL 10 sheets as specified
3. **CROSS-SHEET REFERENCES** - Sheets must reference each other correctly
4. **BALANCE SHEET MUST BALANCE** - Assets = Liabilities + Equity

{CROSS_SHEET_REFERENCE_MAP}

## BUILD APPROACH: 5 SCRIPTS

To avoid token limits, build the model in 5 separate Python scripts.

**Script 1** (`{temp_paths['script_1']}`):
- Create workbook and save to `{temp_paths['excel_file']}`
- Sheet 1: ASSUMPTIONS (with VERDICT at top, all parameters)
- Sheet 2: CAPEX (with depreciation schedule)

**Script 2** (`{temp_paths['script_2']}`):
- Load workbook from `{temp_paths['excel_file']}`
- Sheet 3: REVENUE
- Sheet 4: OPEX

**Script 3** (`{temp_paths['script_3']}`):
- Load workbook from `{temp_paths['excel_file']}`
- Sheet 5: DEBT (PMT amortization with grace period)

**Script 4** (`{temp_paths['script_4']}`):
- Load workbook from `{temp_paths['excel_file']}`
- Sheet 6: INCOME STATEMENT
- Sheet 7: CASH FLOW
- Sheet 8: BALANCE SHEET (with balance check)

**Script 5** (`{temp_paths['script_5']}`):
- Load workbook from `{temp_paths['excel_file']}`
- Sheet 9: FEASIBILITY (FCFF, NPV, IRR, PI, Payback, ROI, ROE)
- Sheet 10: SENSITIVITY

{FINANCIAL_MODEL_SKILL_PROMPT}

## DEFAULT VALUES

| Parameter | Value |
|-----------|-------|
| Inflation | {config.default_inflation:.0%} |
| WACC | {config.default_wacc:.0%} |
| Tax Rate | {config.default_tax_rate:.0%} |
| Equity Ratio | {config.default_equity_ratio:.0%} |
| Debt Ratio | {config.default_debt_ratio:.0%} |
| Interest Rate | {config.default_interest_rate:.0%} |
| Loan Tenor | {config.default_loan_tenor} years |
| Grace Period | {config.default_grace_period} year |
| Utilization Y1 | {config.default_utilization_y1:.0%} |
| Utilization Y2 | {config.default_utilization_y2:.0%} |
| Utilization Y3+ | {config.default_utilization_y3_plus:.0%} |
| Inventory Days | {config.default_inventory_days} |
| DSO | {config.default_dso_days} |
| DPO | {config.default_dpo_days} |

## EXECUTION

For each script:
1. Write the Python script
2. Run with: `python script_name.py`
3. Verify no errors

After all scripts complete:
1. Verify all 10 sheets exist
2. Verify BALANCE SHEET balances (all years)
3. Verify FEASIBILITY metrics (NPV, IRR) are calculated

Return the path to the final Excel file when complete.
"""
