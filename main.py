"""
Main entry point for the Excel Microservices Tag Agent.

Usage:
    python main.py \
        --excel path/to/input.xlsx \
        --components path/to/components.md \
        --output path/to/output.xlsx

Environment variables required:
    OPENAI_API_KEY   — your OpenAI API key
"""

import asyncio
import argparse
import os

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as genai_types
from dotenv import load_dotenv

from agent import root_agent

load_dotenv(override=True)


async def run_agent(input_excel: str, components_md: str, output_excel: str) -> None:
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name="excel_microservices_tag_agent",
        user_id="user_1",
        session_id="session_1",
    )

    runner = Runner(
        agent=root_agent,
        app_name="excel_microservices_tag_agent",
        session_service=session_service,
    )

    user_message = (
        f"Please process the following files:\n"
        f"  input_excel:   {os.path.abspath(input_excel)}\n"
        f"  components_md: {os.path.abspath(components_md)}\n"
        f"  output_excel:  {os.path.abspath(output_excel)}\n\n"
        "Compare docker tags in the MICROSERVICES sheet against components.md, "
        "highlight matched rows yellow, and apply strikethrough to unmatched rows "
        "for the same services."
    )

    print("\n" + "=" * 60)
    print("Excel Microservices Tag Agent")
    print("=" * 60)
    print(f"Input Excel    : {input_excel}")
    print(f"Components MD  : {components_md}")
    print(f"Output Excel   : {output_excel}")
    print("=" * 60 + "\n")

    async for event in runner.run_async(
        user_id="user_1",
        session_id="session_1",
        new_message=genai_types.Content(
            role="user",
            parts=[genai_types.Part(text=user_message)],
        ),
    ):
        if event.is_final_response():
            print("Agent Response:\n")
            for part in event.content.parts:
                if hasattr(part, "text"):
                    print(part.text)


def main():
    parser = argparse.ArgumentParser(
        description="Excel Microservices Tag Agent using Google ADK + GPT-4o"
    )
    parser.add_argument(
        "--excel", required=True, help="Path to input Excel (.xlsx) file"
    )
    parser.add_argument(
        "--components", required=True, help="Path to components.md file"
    )
    parser.add_argument(
        "--output", required=True, help="Path for the output Excel file"
    )
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError(
            "OPENAI_API_KEY environment variable is not set. "
            "Export it before running: export OPENAI_API_KEY=sk-..."
        )

    asyncio.run(run_agent(args.excel, args.components, args.output))


if __name__ == "__main__":
    main()
