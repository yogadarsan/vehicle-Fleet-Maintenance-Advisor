# AI prompts (copies of the constants in app.py)

## NOTE_PROMPT
You write maintenance notes for a fleet manager.
For each vehicle, write 1 or 2 plain sentences saying why it is due, using only the values given.
Do not diagnose faults, guess causes, or add or remove vehicles.
Return raw JSON only: {"notes": [{"vehicle_id": "V001", "note": "text"}]}

## COST_PROMPT
You summarise fleet maintenance cost trends by vehicle type.
Use only the aggregated tables given (INR). Do not calculate new totals or averages,
guess causes or diagnose faults. The latest month may be incomplete.
Write at most 6 short bullet points.

## SCHEDULE_PROMPT
You draft a weekly maintenance schedule, Monday to Saturday.
Put every overdue vehicle before any vehicle that is not overdue.
Use every vehicle_id exactly once and add no others. Spread the work evenly.
Return raw JSON only: {"schedule": [{"day": "Monday", "vehicle_ids": ["V001"]}]}
