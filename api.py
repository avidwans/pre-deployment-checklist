"""
FastAPI REST layer for the Excel Microservices Tag Agent.

Endpoints:
  POST /process
    - Multipart form: excel_file (.xlsx) only
    - components.md is read from the same folder as this file
    - Returns: updated .xlsx file as a download

  GET /health
    - Returns service health status
"""

import os
import tempfile
import uuid
import logging

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import FileResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as genai_types

from agent import root_agent

# ──────────────────────────────────────────────
# Logging
# ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("excel_agent_api")

# ──────────────────────────────────────────────
# Resolve components.md — same folder as api.py
# ──────────────────────────────────────────────
COMPONENTS_MD_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "components.md")

if not os.path.exists(COMPONENTS_MD_PATH):
    raise RuntimeError(
        f"components.md not found at: {COMPONENTS_MD_PATH}\n"
        "Ensure components.md is in the same directory as api.py."
    )

logger.info(f"Using components.md: {COMPONENTS_MD_PATH}")

# ──────────────────────────────────────────────
# App
# ──────────────────────────────────────────────
app = FastAPI(
    title="Excel Microservices Tag Agent API",
    description=(
        "Upload an Excel file (.xlsx). "
        "The agent reads docker tags from the local components.md, "
        "highlights matched rows yellow, and applies strikethrough to unmatched rows. "
        "Returns the updated Excel file."
    ),
    version="1.0.0",
)

APP_NAME = "excel_microservices_tag_agent"


# ──────────────────────────────────────────────
# Health check
# ──────────────────────────────────────────────
@app.get("/health", summary="Health check")
async def health():
    return {
        "status": "ok",
        "agent": APP_NAME,
        "components_md": COMPONENTS_MD_PATH,
    }


# ──────────────────────────────────────────────
# Core agent runner
# ──────────────────────────────────────────────
async def run_agent_for_request(
    excel_path: str,
    output_path: str,
    session_id: str,
) -> str:
    """Runs the ADK agent and returns the final text response."""
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=APP_NAME,
        user_id="api_user",
        session_id=session_id,
    )

    runner = Runner(
        agent=root_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    user_message = (
        f"Please process the following files:\n"
        f"  input_excel:   {excel_path}\n"
        f"  components_md: {COMPONENTS_MD_PATH}\n"
        f"  output_excel:  {output_path}\n\n"
        "Compare docker tags in the MICROSERVICES sheet against components.md, "
        "highlight matched rows yellow, and apply strikethrough to unmatched rows "
        "for the same services."
    )

    final_text = ""
    async for event in runner.run_async(
        user_id="api_user",
        session_id=session_id,
        new_message=genai_types.Content(
            role="user",
            parts=[genai_types.Part(text=user_message)],
        ),
    ):
        if event.is_final_response():
            for part in event.content.parts:
                if hasattr(part, "text"):
                    final_text += part.text

    return final_text


# ──────────────────────────────────────────────
# Main endpoint
# ──────────────────────────────────────────────
@app.post(
    "/process",
    summary="Process Excel against local components.md",
    response_description="Updated Excel (.xlsx) file with highlighted/strikethrough rows",
)
async def process(
    excel_file: UploadFile = File(..., description="Input Excel file (.xlsx)"),
):
    if not excel_file.filename.endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="excel_file must be a .xlsx file")

    session_id = str(uuid.uuid4())
    tmp_dir = tempfile.mkdtemp(prefix=f"agent_{session_id}_")

    try:
        excel_path = os.path.join(tmp_dir, "input.xlsx")
        output_path = os.path.join(tmp_dir, "output.xlsx")

        with open(excel_path, "wb") as f:
            f.write(await excel_file.read())

        logger.info(f"[{session_id}] Starting agent | excel={excel_file.filename}")

        agent_response = await run_agent_for_request(
            excel_path=excel_path,
            output_path=output_path,
            session_id=session_id,
        )

        logger.info(f"[{session_id}] Agent completed")

        if not os.path.exists(output_path):
            logger.error(f"[{session_id}] Output not created. Response: {agent_response}")
            raise HTTPException(
                status_code=500,
                detail=f"Agent did not produce an output file. Details: {agent_response}",
            )

        base_name = os.path.splitext(excel_file.filename)[0]
        download_name = f"{base_name}_tagged.xlsx"

        logger.info(f"[{session_id}] Returning: {download_name}")

        return FileResponse(
            path=output_path,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=download_name,
            headers={"X-Agent-Response": agent_response[:500]
                                        .encode("ascii", errors="ignore").decode("ascii")  # remove non-ASCII (em dash etc.)
                                        .replace("\n", " ")                                  # collapse newlines to spaces
                                        .replace("\r", "")   }                                # strip carriage returns}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"[{session_id}] Unexpected error")
        raise HTTPException(status_code=500, detail=str(e))
