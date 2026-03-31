"""
Excel Microservices Tag Agent - Google ADK
Compares docker image tags in Excel vs components.md and highlights rows accordingly.
"""

import os
import re
import copy
from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font
from openpyxl.styles.fills import FILL_SOLID


# ──────────────────────────────────────────────
# Tool 1: Parse components.md
# ──────────────────────────────────────────────
def parse_components_md(components_md_path: str) -> dict:
    """
    Parses the components.md file and returns a dict mapping
    service_name -> latest docker image tag.

    Args:
        components_md_path: Absolute or relative path to components.md

    Returns:
        A dict like {"app-patient-service": "2025-12-01-abc123-9", ...}
    """
    if not os.path.exists(components_md_path):
        return {"error": f"File not found: {components_md_path}"}

    with open(components_md_path, "r") as f:
        content = f.read()

    # Flexible regex: captures lines like:
    #   | service-name | tag |
    #   service-name: tag
    #   **service-name**: `tag`
    components = {}

    # Try Markdown table rows: | service | tag |
    table_pattern = re.compile(
        r"\|\s*([a-zA-Z0-9_\-]+)\s*\|\s*([a-zA-Z0-9_\-\.]+)\s*\|"
    )
    for match in table_pattern.finditer(content):
        svc, tag = match.group(1).strip(), match.group(2).strip()
        skip = {"service", "name", "component", "microservice", "service_name", "tag", "---"}
        if svc.lower() not in skip and not svc.startswith("-"):
            components[svc] = tag

    # Try key: value lines
    if not components:
        kv_pattern = re.compile(
            r"^\s*[\*\-]?\s*\*{0,2}([a-zA-Z0-9_\-]+)\*{0,2}\s*[:\|]\s*`?([a-zA-Z0-9_\-\.]+)`?"
        , re.MULTILINE)
        for match in kv_pattern.finditer(content):
            svc, tag = match.group(1).strip(), match.group(2).strip()
            components[svc] = tag

    if not components:
        return {"error": "Could not parse any service/tag pairs from components.md. Check the file format."}

    return components


# ──────────────────────────────────────────────
# Tool 2: Process Excel
# ──────────────────────────────────────────────
def process_excel(excel_path: str, components: dict, output_path: str) -> dict:
    """
    Reads the MICROSERVICES sheet, compares docker tags against `components` dict,
    highlights the matching row yellow, and strikes through all other rows
    for the same service.

    Args:
        excel_path:   Path to the input .xlsx file.
        components:   Dict of {service_name: tag} from components.md.
        output_path:  Path where the updated .xlsx will be saved.

    Returns:
        A summary dict describing what was changed.
    """
    if not os.path.exists(excel_path):
        return {"error": f"Excel file not found: {excel_path}"}

    if "error" in components:
        return {"error": components["error"]}

    wb = load_workbook(excel_path)

    if "MICROSERVICES" not in wb.sheetnames:
        return {"error": "'MICROSERVICES' sheet not found in workbook."}

    ws = wb["MICROSERVICES"]

    # Identify header row and relevant columns
    header_row = None
    service_col = None
    candidate_col = None

    for row in ws.iter_rows(min_row=1, max_row=10):
        for cell in row:
            if cell.value and str(cell.value).strip().upper() == "SERVICE_NAME":
                header_row = cell.row
                service_col = cell.column
            if cell.value and str(cell.value).strip().upper() == "CANDIDATE":
                candidate_col = cell.column

    if header_row is None or service_col is None or candidate_col is None:
        return {
            "error": "Could not find SERVICE_NAME or CANDIDATE columns in the MICROSERVICES sheet."
        }

    max_col = ws.max_column

    # Styles
    yellow_fill = PatternFill(fill_type=FILL_SOLID, fgColor="FFFF00")
    no_fill = PatternFill(fill_type=None)

    summary = {"highlighted_yellow": [], "strikethrough": [], "skipped_services": []}

    # Group rows by service name (only for services present in components.md)
    service_rows: dict[str, list] = {}
    for row in ws.iter_rows(min_row=header_row + 1):
        svc_cell = row[service_col - 1]
        svc_name = str(svc_cell.value).strip() if svc_cell.value else ""
        if svc_name in components:
            service_rows.setdefault(svc_name, []).append(row)

    for svc_name, rows in service_rows.items():
        expected_tag = components[svc_name].strip()
        matched = False
        match_row_idx = None

        # First pass: find the matching row
        for row in rows:
            candidate_cell = row[candidate_col - 1]
            candidate_val = str(candidate_cell.value).strip() if candidate_cell.value else ""
            if candidate_val == expected_tag:
                match_row_idx = row[0].row
                matched = True
                break

        if not matched:
            summary["skipped_services"].append(
                {"service": svc_name, "reason": f"Tag '{expected_tag}' not found in sheet"}
            )

        # Second pass: apply formatting
        for row in rows:
            row_num = row[0].row
            cells = [ws.cell(row=row_num, column=c) for c in range(1, max_col + 1)]

            if row_num == match_row_idx:
                # Yellow highlight — clear any strikethrough, apply fill
                for cell in cells:
                    cell.fill = copy.copy(yellow_fill)
                    existing_font = cell.font
                    cell.font = Font(
                        name=existing_font.name,
                        size=existing_font.size,
                        bold=existing_font.bold,
                        italic=existing_font.italic,
                        color=existing_font.color,
                        strikethrough=False,
                    )
                summary["highlighted_yellow"].append(
                    {"service": svc_name, "tag": expected_tag, "row": row_num}
                )
            else:
                # Strikethrough — preserve fill but add strikethrough
                for cell in cells:
                    existing_font = cell.font
                    cell.font = Font(
                        name=existing_font.name,
                        size=existing_font.size,
                        bold=existing_font.bold,
                        italic=existing_font.italic,
                        color=existing_font.color,
                        strikethrough=True,
                    )
                summary["strikethrough"].append(
                    {"service": svc_name, "row": row_num}
                )

    wb.save(output_path)
    summary["output_file"] = output_path
    return summary


# ──────────────────────────────────────────────
# Wrap as ADK FunctionTools
# ──────────────────────────────────────────────
parse_components_tool = FunctionTool(func=parse_components_md)
process_excel_tool = FunctionTool(func=process_excel)


# ──────────────────────────────────────────────
# Agent Definition
# ──────────────────────────────────────────────
root_agent = Agent(
    name="excel_microservices_tag_agent",
    model="openai/gpt-5.4-mini",          # OpenAI model via LiteLLM prefix
    description=(
        "An agent that compares docker image tags in an Excel MICROSERVICES sheet "
        "against a components.md file. It highlights the matching tag row in yellow "
        "and applies strikethrough to all other rows for the same service."
    ),
    instruction="""
You are an Excel automation agent. When the user provides:
  - An Excel file path (input_excel)
  - A components.md file path (components_md)
  - An output Excel file path (output_excel)

Follow these steps exactly:

STEP 1 — Parse components.md
  Call parse_components_md with the provided components_md path.
  This returns a dict of {service_name -> docker_tag}.

STEP 2 — Process the Excel file
  Call process_excel with:
    - excel_path = input_excel
    - components = <result from Step 1>
    - output_path = output_excel

STEP 3 — Report results
  Summarise what was done:
  - List each service where a match was found (yellow row number + tag)
  - List how many rows were struck through per service
  - List any services from components.md where no matching tag was found in the sheet
  - Confirm the output file path

Rules you must follow:
  1. Only work on the MICROSERVICES sheet.
  2. Only process rows for services present in components.md.
  3. A row cannot be both yellow AND strikethrough.
""",
    tools=[parse_components_tool, process_excel_tool],
)
