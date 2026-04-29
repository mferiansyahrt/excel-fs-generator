"""Session folder manager for Claude SDK financial model generation."""
import uuid
from pathlib import Path
from typing import Dict, Optional


class SessionManager:
    """Manages temp → final session folder lifecycle.

    Flow:
      1. init_temp() creates output_base/session_{uuid} with random UUID.
      2. Agent runs, creates files using temp_session_id in filenames.
      3. After agent returns Claude's session_id, finalize() renames the folder
         and all files inside to use the actual Claude session_id.
    """

    def __init__(self, output_base: Path, model_name: str):
        self.output_base = Path(output_base)
        self.model_name = model_name
        self.temp_session_id: Optional[str] = None
        self.session_id: Optional[str] = None
        self.session_dir: Optional[Path] = None

    def init_temp(self) -> Path:
        self.temp_session_id = str(uuid.uuid4())
        self.session_dir = self.output_base / f"session_{self.temp_session_id}"
        self.session_dir.mkdir(parents=True, exist_ok=True)
        return self.session_dir

    def finalize(self, claude_session_id: str) -> Path:
        self.session_id = claude_session_id
        new_session_dir = self.output_base / f"session_{self.session_id}"

        if self.session_dir and self.session_dir.exists() and self.temp_session_id:
            for file_path in self.session_dir.iterdir():
                if file_path.is_file() and self.temp_session_id in file_path.name:
                    new_name = file_path.name.replace(self.temp_session_id, self.session_id)
                    file_path.rename(self.session_dir / new_name)
            if self.session_dir != new_session_dir:
                self.session_dir.rename(new_session_dir)
                self.session_dir = new_session_dir
        return self.session_dir

    def find_excel(self) -> Optional[Path]:
        if not self.session_dir or not self.session_dir.exists():
            return None
        xlsx_files = list(self.session_dir.glob("model_*.xlsx"))
        if xlsx_files:
            xlsx_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
            return xlsx_files[0]
        xlsx_files = list(self.session_dir.glob("*.xlsx"))
        if xlsx_files:
            xlsx_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
            return xlsx_files[0]
        return None

    def get_paths(self, use_temp: bool = False) -> Dict[str, Path]:
        if not self.session_dir or not self.model_name:
            raise ValueError("Session not initialized.")
        sid = self.temp_session_id if use_temp else self.session_id
        if not sid:
            raise ValueError("No session_id available.")
        return {
            "session_dir": self.session_dir,
            "excel_file": self.session_dir / f"model_{self.model_name}_{sid}.xlsx",
            "csv_dir": self.session_dir / "csv" / f"model_csv_{sid}",
            "script_1": self.session_dir / f"build_part1_{sid}.py",
            "script_2": self.session_dir / f"build_part2_{sid}.py",
            "script_3": self.session_dir / f"build_part3_{sid}.py",
            "script_4": self.session_dir / f"build_part4_{sid}.py",
            "script_5": self.session_dir / f"build_part5_{sid}.py",
            "validation_report": self.session_dir / f"validation_{sid}.txt",
        }
