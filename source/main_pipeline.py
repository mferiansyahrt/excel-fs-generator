"""MainPipeline — orchestrates FinancialModelAgent + ValidationAgent + S3/CSV export.

Analog of polpum-kemendagri-daily-brief/source/main_processor.py.
Called by RedisProcessor (main_processor.py) for each queued job.
"""
import asyncio
import time
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger

from sdk_agents.base import ProviderSDK
from sdk_agents.financial_model_agent import FinancialModelAgent
from sdk_agents.validation_agent import ValidationAgent
from config import FinancialModelConfig, settings
from tools.excel_to_csv import export_excel_to_csv
from tools.session_manager import SessionManager
from tools.token_tracker import TokenTracker
from utils.save_json import save_json_to_path
from utils.upload_to_s3 import upload_fs_to_s3


DUMMY_FILE = "/home/feri/workspace/book-generator/output_dummy/model_jagung_5a54bb71-10a2-472e-91ea-6674e57ac6fe.xlsx"
DUMMY_SESSION_ID = "5a54bb71-10a2-472e-91ea-6674e57ac6fe"


class MainPipeline:
    """End-to-end pipeline: init session → generate → validate → S3/CSV → finalize."""

    def __init__(
        self,
        config: Optional[FinancialModelConfig] = None,
        working_dir: Optional[Path] = None,
        verbose: bool = True,
        provider_sdk: Optional[ProviderSDK] = None,
    ):
        self.config = config or FinancialModelConfig()
        self.working_dir = Path(working_dir) if working_dir else Path(settings.WORKING_DIR)
        self.output_base = self.working_dir / settings.OUTPUT_BASE
        self.output_base.mkdir(parents=True, exist_ok=True)
        self.verbose = verbose
        self.provider_sdk: ProviderSDK = provider_sdk or settings.PROVIDER_SDK

        logger.info(f"MainPipeline using provider_sdk={self.provider_sdk}")

        self.fm_agent = FinancialModelAgent(
            provider_sdk=self.provider_sdk, verbose=verbose
        )
        self.validation_agent = ValidationAgent(
            provider_sdk=self.provider_sdk, verbose=verbose
        )

    async def process(
        self,
        context_path: Optional[str] = None,
        context_content: Optional[str] = None,
        model_name: Optional[str] = None,
        province: Optional[str] = None,
        city: Optional[str] = None,
        district: Optional[str] = None,
        subdistrict: Optional[str] = None,
        auto_validate: bool = True,
        use_dummy: bool = False,
        business_type: Optional[str] = None,
        provider_sdk: Optional[ProviderSDK] = None,
        **_: Any,
    ) -> Dict[str, Any]:
        """Run full pipeline. Extra kwargs (prod, log_id, log_index, tags, status, id) are ignored."""
        start_time = time.time()

        # Per-request provider override → rebuild agents on the fly.
        if provider_sdk and provider_sdk != self.provider_sdk:
            logger.info(
                f"Per-request override: provider_sdk={provider_sdk} (was {self.provider_sdk})"
            )
            self.provider_sdk = provider_sdk
            self.fm_agent = FinancialModelAgent(provider_sdk=provider_sdk, verbose=self.verbose)
            self.validation_agent = ValidationAgent(provider_sdk=provider_sdk, verbose=self.verbose)

        if model_name:
            model_name = model_name.lower().replace(" ", "_")
        if model_name is None:
            if context_path:
                model_name = Path(context_path).stem.replace("context_", "").replace(" ", "_").lower()
            else:
                model_name = "model"

        # Dummy mode — early return for dev/test
        if use_dummy:
            s3url = upload_fs_to_s3(DUMMY_FILE, "excel_dummy_fs.xlsx")
            return {
                "success": True,
                "session_id": DUMMY_SESSION_ID,
                "model_name": model_name,
                "csv_files": [],
                "result": {},
                "validation": None,
                "s3url_modelling": s3url,
                "token_usage": {},
                "elapsed_time": time.time() - start_time,
            }

        sm = SessionManager(self.output_base, model_name)
        sm.init_temp()
        temp_paths = sm.get_paths(use_temp=True)

        logger.info(f"Pipeline start: model={model_name} session(temp)={sm.temp_session_id}")

        try:
            # Step 1: generate
            self.fm_agent.token_tracker.reset()
            self.fm_agent.token_tracker.set_phase("generation")
            result, claude_session_id = await self.fm_agent.run(
                session_dir=sm.session_dir,
                temp_paths=temp_paths,
                model_name=model_name,
                config=self.config,
                context_path=context_path,
                context_content=context_content,
                business_type=business_type,
                province=province,
                city=city,
                district=district,
                subdistrict=subdistrict,
            )

            # OpenAI Agents SDK doesn't return a session_id — fall back to temp uuid.
            if not claude_session_id:
                claude_session_id = sm.temp_session_id
                logger.info(
                    f"No session_id from agent (provider={self.provider_sdk}); "
                    f"using temp uuid as final id: {claude_session_id}"
                )
            sm.session_id = claude_session_id

            excel_file = sm.find_excel()
            if not excel_file:
                raise ValueError(f"No Excel file produced in {sm.session_dir}")
            output_path = str(excel_file)
            logger.info(f"Generation complete: {output_path}")

            # Step 2: validation
            validation_result = None
            if auto_validate:
                logger.info("Validating...")
                self.validation_agent.token_tracker.reset()
                self.validation_agent.token_tracker.set_phase("validation")
                validation_result = await self.validation_agent.run(
                    excel_path=output_path,
                    session_id=claude_session_id,
                )

            # Step 3: S3 upload Excel
            s3url_modelling = upload_fs_to_s3(
                output_path,
                f"model_{model_name}_{claude_session_id}.xlsx",
            )

            # Step 4: Export CSV per sheet & upload
            logger.info("Exporting CSVs...")
            csv_result = export_excel_to_csv(
                excel_path=Path(output_path),
                session_dir=sm.session_dir,
                model_name=model_name,
                session_id=claude_session_id,
            )

            # Step 5: finalize folder rename
            sm.finalize(claude_session_id)

            # Step 6: merge token usage from both agents
            self.fm_agent.token_tracker.finalize()
            if auto_validate:
                self.validation_agent.token_tracker.finalize()
            combined = TokenTracker()
            combined.reset()
            combined.merge(self.fm_agent.token_tracker)
            if auto_validate:
                combined.merge(self.validation_agent.token_tracker)
            combined.finalize()

            generation_result: Dict[str, Any] = {
                "success": True,
                "session_id": claude_session_id,
                "model_name": model_name,
                "csv_files": csv_result["csv_files"],
                "result": result,
                "validation": validation_result,
                "s3url_modelling": s3url_modelling,
                "token_usage": combined.to_dict(),
                "elapsed_time": time.time() - start_time,
            }

            save_json_to_path(
                generation_result,
                "generation_result",
                f"model_{model_name}_{claude_session_id}.json",
                str(sm.session_dir),
            )

            if self.verbose:
                logger.info(combined.summary())

            return generation_result

        except Exception as e:
            logger.exception(f"Pipeline failed: {e}")
            self.fm_agent.token_tracker.finalize()
            return {
                "success": False,
                "error": str(e),
                "session_id": sm.session_id,
                "model_name": model_name,
                "csv_files": [],
                "validation": None,
                "s3url_modelling": "",
                "token_usage": self.fm_agent.token_tracker.to_dict(),
                "elapsed_time": time.time() - start_time,
            }


if __name__ == "__main__":
    import sys

    # Optional CLI: python main_pipeline.py [provider_sdk]
    provider = sys.argv[1] if len(sys.argv) > 1 else None  # "claude" | "openai" | None
    pipeline = MainPipeline(provider_sdk=provider)
    context_path = '/home/feri/workspace/excel-fs-generator/contexts/context_jagung.md'
    res = asyncio.run(pipeline.process(
        context_path=context_path,
        model_name="Jagung",
        province="Jawa Barat",
        city="Kabupaten Bandung",
        district="Kecamatan Ciwidey",
        subdistrict="Kelurahan Panundaan",
        use_dummy=False,
        provider_sdk = "openai"
    ))
    print(res)
