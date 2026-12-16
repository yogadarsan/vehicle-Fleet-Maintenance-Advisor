# Vehicle Fleet Maintenance Advisor (AI-39)

## Problem and Dataset Source
Fleet managers need to know which vehicles need service and what it costs.
The data is synthetic, created by generate_data.py with a fixed seed. Dates use YYYY-MM-DD.
Set As of date to 2026-12-16 to reproduce the test results.

## AI Workflow and Prompts
1. Pandas validates the data, applies the due rules and calculates costs.
2. Only the needed fields or aggregated tables are sent to Groq.
3. AI notes and schedule are checked before they can be downloaded.

Prompts are in prompts/prompts.md.

## Model Used
openai/gpt-oss-20b on Groq.

## Test Results
See test-log.md. (Add your pass count after testing.)

## Improvement and Re-test
(Describe your prompt change and its result after testing.)

## Responsible AI Checks
- Due status comes only from coded rules.
- The raw CSV is never sent to the AI.
- Vehicle IDs and days in AI output are verified.
- The AI does not diagnose faults. A person must review all output, including note wording.
- Use synthetic data only.

## Live App Link
(Paste your Streamlit link here.)
