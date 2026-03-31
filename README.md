# Excel Microservices Tag Agent

An AI agent built with **Google ADK** and **OpenAI GPT-4o** that automates
Docker image tag comparison in Excel spreadsheets.

## What it does

| Step | Action |
|------|--------|
| **STEP 1** | Parses `components.md` to extract the canonical `service → docker_tag` mapping |
| **STEP 2** | Opens the `MICROSERVICES` sheet in your Excel file and, for each service found in `components.md`: highlights the **matching tag row in Yellow** |
| **STEP 3** | Applies **Strikethrough** to all other rows for that same service |

### Rules enforced
- Only the `MICROSERVICES` sheet is touched.
- Only rows for services listed in `components.md` are modified.
- A row cannot be both Yellow **and** Strikethrough simultaneously.

---

## Project Structure

```
excel_agent/
├── agent.py          # Agent definition + tool implementations
├── main.py           # CLI entry point / runner
├── components.md     # Sample components file (replace with yours)
├── requirements.txt  # Python dependencies
└── README.md
```

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Set your OpenAI API key

```bash
export OPENAI_API_KEY=sk-...
```

---

## Usage

```bash
python main.py \
    --excel  path/to/your/input.xlsx \
    --components path/to/components.md \
    --output path/to/output.xlsx
```

### Example

```bash
python main.py \
    --excel  data/microservices.xlsx \
    --components components.md \
    --output data/microservices_tagged.xlsx
```

---

## components.md Format

The agent supports two common formats:

### Markdown Table (recommended)

```markdown
| SERVICE_NAME | TAG |
|---|---|
| app-patient-service | 2025-11-25-d08hybw04-7 |
| app-encounter-service | 2025-11-25-d08hobk04-12 |
```

### Key-value / bullet list

```markdown
- app-patient-service: 2025-11-25-d08hybw04-7
- app-encounter-service: 2025-11-25-d08hobk04-12
```

---

## Excel Sheet Requirements

The `MICROSERVICES` sheet must have at minimum:

| Column | Description |
|--------|-------------|
| `SERVICE_NAME` | Name of the microservice (must match keys in `components.md`) |
| `CANDIDATE` | Docker image tag for this row |

All other columns are left untouched.

---

## How it works (Agent internals)

```
User message
     │
     ▼
 GPT-4o (LLM)
     │
     ├─► parse_components_md(components_md_path)
     │       Reads & parses components.md → {service: tag}
     │
     └─► process_excel(excel_path, components, output_path)
             For each service in components.md:
               • Find the row where CANDIDATE == tag  → Yellow fill
               • All other rows for that service      → Strikethrough
             Saves output file
```

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `OPENAI_API_KEY not set` | `export OPENAI_API_KEY=sk-...` |
| `'MICROSERVICES' sheet not found` | Ensure your Excel file has a sheet named exactly `MICROSERVICES` |
| `Could not parse any service/tag pairs` | Check your `components.md` matches one of the supported formats |
| `Tag not found in sheet` | The tag in `components.md` has no matching row in the Excel — check for typos |
