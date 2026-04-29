"""Export Excel sheets to per-sheet CSV files and upload to S3."""
import csv
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict

import openpyxl
from loguru import logger

from utils.upload_to_s3 import upload_fs_to_s3


def _recalc_with_libreoffice(excel_path: Path, timeout: int = 90) -> bool:
    """Re-save the workbook via LibreOffice headless so all formulas get
    evaluated and their cached values are persisted into the .xlsx.

    openpyxl writes formulas-as-strings only — without this step, reading
    with `data_only=True` returns None for every formula cell.

    Writes the recalculated copy to a sibling temp dir then atomically
    replaces the original (LibreOffice refuses to overwrite a file in-place).
    """
    import tempfile

    soffice = shutil.which("libreoffice") or shutil.which("soffice")
    if not soffice:
        logger.warning("libreoffice/soffice not found — skipping formula recalc")
        return False

    excel_path = Path(excel_path)
    with tempfile.TemporaryDirectory(prefix="recalc_") as tmpdir:
        try:
            subprocess.run(
                [
                    soffice, "--headless", "--calc",
                    "--convert-to", "xlsx", "--outdir", tmpdir,
                    str(excel_path),
                ],
                check=True,
                timeout=timeout,
                capture_output=True,
            )
            recalc_file = Path(tmpdir) / excel_path.name
            if not recalc_file.exists():
                logger.error(f"LibreOffice did not produce {recalc_file}")
                return False
            shutil.move(str(recalc_file), str(excel_path))
            logger.info(f"LibreOffice recalc OK → {excel_path.name}")
            return True
        except subprocess.TimeoutExpired:
            logger.error(f"LibreOffice recalc timed out after {timeout}s")
        except subprocess.CalledProcessError as e:
            logger.error(f"LibreOffice recalc failed: {e.stderr.decode(errors='ignore')[:500]}")
        except Exception as e:
            logger.error(f"LibreOffice recalc error: {e}")
    return False


def export_excel_to_csv(
    excel_path: Path,
    session_dir: Path,
    model_name: str,
    session_id: str,
    s3_uploader: Callable[[str, str], str] = upload_fs_to_s3,
) -> Dict[str, Any]:
    """Recalculate formulas, split Excel into one CSV per sheet, and upload to S3.

    Workflow:
      1. Force LibreOffice headless to recalc all formulas and persist cached values.
      2. Read the recalculated workbook with data_only=True.
      3. Write one CSV per sheet, upload each to S3.
    """
    csv_dir = Path(session_dir) / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Exporting Excel to CSV: {csv_dir}")

    # Step 1: Recalculate so formulas have cached values
    _recalc_with_libreoffice(Path(excel_path))

    wb = openpyxl.load_workbook(excel_path, data_only=True)
    csv_files = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        safe_name = sheet_name.lower().replace(" ", "_").replace(".", "").replace("/", "_")
        safe_name = "_".join([p for p in safe_name.split("_") if p and not p.isdigit()])

        csv_filename = f"model_csv_{safe_name}.csv"
        csv_path = csv_dir / csv_filename

        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            for row in ws.iter_rows(values_only=True):
                writer.writerow(row)

        s3_key = f"csv/{model_name}_{session_id}/{csv_filename}"
        s3_url = s3_uploader(str(csv_path), s3_key)

        csv_files.append({
            "sheet_name": sheet_name,
            "csv_filename": csv_filename,
            "s3_url": s3_url,
        })
        logger.info(f"  Exported & uploaded: {csv_filename} → {s3_url}")

    wb.close()
    logger.info(f"CSV export complete: {len(csv_files)} sheets")
    return {"csv_dir": str(csv_dir), "csv_files": csv_files}
