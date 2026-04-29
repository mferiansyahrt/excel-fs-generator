"""Prompt for ValidationAgent.

Used with .format(output_path=...) — single-brace `{output_path}` and
`{output_path}` references get substituted; literal braces in code blocks are
escaped as `{{...}}`.
"""

VALIDATION_PROMPT = """
## COMPREHENSIVE FINANCIAL MODEL VALIDATION

You have just generated an Excel financial model. Perform a THOROUGH validation of ALL 10 sheets.
This validation must check structure, formulas, numerical values, and cross-sheet consistency.

---

## PHASE 1: CRITICAL CHECKS (Must Pass)

### 1.1 CIRCULAR REFERENCE DETECTION (CRITICAL!)
Write and execute a Python script to detect circular references:

```python
import openpyxl
import re

wb = openpyxl.load_workbook('{output_path}')
circular_refs = []

for sheet_name in wb.sheetnames:
    ws = wb[sheet_name]
    for row in ws.iter_rows():
        for cell in row:
            if cell.value and isinstance(cell.value, str) and cell.value.startswith('='):
                formula = cell.value
                cell_ref = cell.coordinate
                # Check if formula references its own cell (without sheet prefix)
                if cell_ref in formula and f"'{{sheet_name}}'!{{cell_ref}}" not in formula:
                    # Might be circular - check if it's a local reference
                    if f"!{{cell_ref}}" not in formula:  # No sheet prefix means same sheet
                        circular_refs.append(f"{{sheet_name}}!{{cell_ref}}: {{formula[:60]}}...")

if circular_refs:
    print("⚠️ CIRCULAR REFERENCES DETECTED:")
    for ref in circular_refs:
        print(f"  - {{ref}}")
else:
    print("✓ No circular references found")
```

**If circular references are found, this is a CRITICAL FAILURE. Fix them before proceeding.**

### 1.2 FORMULA ERROR CHECK
Scan ALL sheets for Excel errors:
- #DIV/0!, #REF!, #VALUE!, #NAME?, #N/A, #NULL!, #CIRCULAR!

Report exact cell locations of any errors.

---

## PHASE 2: SHEET-BY-SHEET VALIDATION

For EACH sheet, extract and display KEY VALUES. Use `data_only=True` to get calculated values.

### SHEET 1: ASSUMPTIONS
Extract and display:
```
PROJECT INFO:
  - Project Name: [value]
  - Location: [value]

MACRO PARAMETERS:
  - Inflation Rate: [value]%
  - Growth Rate: [value]%
  - WACC/Discount Rate: [value]%
  - Tax Rate: [value]%

CAPITAL STRUCTURE:
  - Equity Ratio: [value]%
  - Debt Ratio: [value]%
  - Interest Rate: [value]%
  - Loan Tenor: [value] years
  - Grace Period: [value] years

VERDICT SECTION (if present):
  - NPV: [value] - [GO/NO GO]
  - IRR: [value] - [LAYAK/TIDAK LAYAK]
  - PI: [value]
  - Payback: [value] years
```

### SHEET 2: CAPEX
Extract and display:
```
INVESTMENT BREAKDOWN:
  - Tanah (Land): Rp [value]
  - Bangunan (Building): Rp [value]
  - Peralatan (Equipment): Rp [value]
  - Kendaraan (Vehicles): Rp [value]
  - Kontingensi: Rp [value]
  - TOTAL CAPEX: Rp [value]

DEPRECIATION CHECK:
  - Year 1 Total Depreciation: Rp [value]
  - Year 10 Total Depreciation: Rp [value]
```

### SHEET 3: REVENUE
Extract and display:
```
VOLUME & PRICING:
  - Annual Capacity: [value] units
  - Utilization Y1: [value]%
  - Utilization Y2: [value]%
  - Selling Price Y1: Rp [value]

REVENUE PROJECTION:
  - Year 0: Rp [value] (should be 0)
  - Year 1: Rp [value]
  - Year 5: Rp [value]
  - Year 10: Rp [value]

CHECK: Revenue should increase each year (with inflation/growth)
```

### SHEET 4: OPEX
Extract and display:
```
COST BREAKDOWN (Year 1):
  - Total Variable Cost: Rp [value]
  - Total Fixed Cost: Rp [value]
  - Depreciation: Rp [value]
  - TOTAL OPEX: Rp [value]

OPEX PROGRESSION:
  - Year 1: Rp [value]
  - Year 5: Rp [value]
  - Year 10: Rp [value]

CHECK: Verify NO circular references in cost calculations
CHECK: Costs should increase with inflation
```

### SHEET 5: DEBT
Extract and display:
```
LOAN PARAMETERS:
  - Loan Amount (Plafon): Rp [value]
  - Annual Interest Rate: [value]%
  - Tenor: [value] years
  - Grace Period: [value] years
  - PMT (Annual): Rp [value]

AMORTIZATION CHECK:
  - Year 0 Ending Balance: Rp [value] (should = Loan Amount)
  - Year 1 Interest: Rp [value]
  - Year 1 Principal: Rp [value] (if grace period > 0, should be 0)
  - Final Year Ending Balance: Rp [value] (should be 0 or near 0)

CHECK: Beginning Balance + Interest - Payment = Ending Balance
```

### SHEET 6: INCOME STATEMENT
Extract and display:
```
P&L SUMMARY (Year 1):
  - Revenue: Rp [value]
  - EBITDA: Rp [value]
  - EBIT: Rp [value]
  - EBT: Rp [value]
  - Tax: Rp [value]
  - Net Income: Rp [value]

PROFITABILITY CHECK:
  - Gross Margin: [value]%
  - EBITDA Margin: [value]%
  - Net Profit Margin: [value]%

CHECK: Net Income = EBT - Tax
CHECK: Tax = MAX(0, EBT) × Tax Rate
```

### SHEET 7: CASH FLOW
Extract and display:
```
CASH FLOW SUMMARY (Year 1):
  - Operating CF: Rp [value]
  - Investing CF: Rp [value]
  - Financing CF: Rp [value]
  - Net CF: Rp [value]

CUMULATIVE CASH FLOW:
  - Year 0: Rp [value] (should be negative - initial investment)
  - Year 5: Rp [value]
  - Year 10: Rp [value]

CHECK: Net CF = Operating + Investing + Financing
CHECK: Year 0 should show CAPEX outflow
```

### SHEET 8: BALANCE SHEET
Extract and display:
```
BALANCE SHEET (Year 1):
  - Total Assets: Rp [value]
  - Total Liabilities: Rp [value]
  - Total Equity: Rp [value]
  - Liabilities + Equity: Rp [value]

BALANCE CHECK (CRITICAL!):
  - Year 0: Assets=[X], Liab+Eq=[Y], Diff=[Z] [OK/ERROR]
  - Year 1: Assets=[X], Liab+Eq=[Y], Diff=[Z] [OK/ERROR]
  - Year 5: Assets=[X], Liab+Eq=[Y], Diff=[Z] [OK/ERROR]
  - Year 10: Assets=[X], Liab+Eq=[Y], Diff=[Z] [OK/ERROR]

CHECK: Difference MUST be 0 (or < 1 due to rounding) for ALL years!
```

### SHEET 9: FEASIBILITY
Extract and display:
```
FCFF CALCULATION:
  - Year 0 FCFF: Rp [value] (MUST be NEGATIVE!)
  - Year 1 FCFF: Rp [value]
  - Year 10 FCFF: Rp [value]

FEASIBILITY METRICS:
  - NPV: Rp [value]
  - IRR: [value]%
  - PI (Profitability Index): [value]
  - Payback Period: [value] years
  - ROI: [value]%
  - ROE: [value]%

VERDICT:
  - NPV > 0? [YES/NO] → [GO/NO GO]
  - IRR > WACC? [YES/NO] → [LAYAK/TIDAK LAYAK]
  - PI > 1? [YES/NO] → [LAYAK/TIDAK LAYAK]
  - Payback < Projection Years? [YES/NO] → [LAYAK/TIDAK LAYAK]
```

### SHEET 10: SENSITIVITY
Extract and display:
```
SCENARIO ANALYSIS:
  Pessimistic:
    - NPV: Rp [value]
    - IRR: [value]%
  Base Case:
    - NPV: Rp [value]
    - IRR: [value]%
  Optimistic:
    - NPV: Rp [value]
    - IRR: [value]%

CHECK: Pessimistic NPV < Base NPV < Optimistic NPV
```

---

## PHASE 3: CROSS-SHEET CONSISTENCY CHECKS

Verify these values match across sheets:

| Source | Target | Status |
|--------|--------|--------|
| CAPEX Total (Sheet 2) | CAPEX in FCFF (Sheet 9) | [MATCH/MISMATCH] |
| Revenue Total (Sheet 3) | Revenue in IS (Sheet 6) | [MATCH/MISMATCH] |
| OPEX Total (Sheet 4) | Expenses in IS (Sheet 6) | [MATCH/MISMATCH] |
| Net Income (Sheet 6) | Net Income in CF (Sheet 7) | [MATCH/MISMATCH] |
| Depreciation (Sheet 2) | Depreciation in OPEX (Sheet 4) | [MATCH/MISMATCH] |
| Loan Balance (Sheet 5) | Bank Loan in BS (Sheet 8) | [MATCH/MISMATCH] |
| Cumulative CF (Sheet 7) | Cash in BS (Sheet 8) | [MATCH/MISMATCH] |

---

## PHASE 4: REASONABILITY CHECKS

Flag if any of these conditions are true:
- [ ] Negative revenue in any year
- [ ] Net profit margin > 50% (unusually high)
- [ ] Net profit margin < -50% (severe losses)
- [ ] IRR > 100% (check for errors)
- [ ] IRR < 0% (project is not viable)
- [ ] Payback > projection years
- [ ] Year 0 FCFF is positive (should be negative!)
- [ ] Balance Sheet doesn't balance in any year

---

## OUTPUT FORMAT

Generate a comprehensive validation report:

```
================================================================================
                    FINANCIAL MODEL VALIDATION REPORT
================================================================================

FILE: {output_path}
DATE: [current date]
MODEL: [project name from ASSUMPTIONS]

================================================================================
PHASE 1: CRITICAL CHECKS
================================================================================

1.1 CIRCULAR REFERENCE CHECK:
    Status: [PASS/FAIL]
    [List any circular references found]

1.2 FORMULA ERROR CHECK:
    Status: [PASS/FAIL]
    Errors found: [count]
    [List all errors with cell locations]

================================================================================
PHASE 2: SHEET-BY-SHEET VALUES
================================================================================

[Include all extracted values for each sheet as shown above]

================================================================================
PHASE 3: CROSS-SHEET CONSISTENCY
================================================================================

[Include the consistency check table]

================================================================================
PHASE 4: REASONABILITY
================================================================================

[List any flagged issues]

================================================================================
SUMMARY
================================================================================

CRITICAL ISSUES: [count]
WARNINGS: [count]
OVERALL STATUS: [PASS / PASS WITH WARNINGS / FAIL]

[If FAIL, list issues that must be fixed]
================================================================================
```

---

## IF CRITICAL ISSUES ARE FOUND

1. **Circular References**: Fix by adding proper sheet name prefix
2. **Formula Errors**: Trace the error and fix the formula
3. **Balance Sheet Imbalance**: Check cash flow and equity calculations
4. **Positive Year 0 FCFF**: Ensure CAPEX is subtracted (negative)

After fixing, re-run the validation to confirm all issues are resolved.
"""
