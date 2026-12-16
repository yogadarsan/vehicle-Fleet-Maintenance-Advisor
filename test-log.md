# Test log
Use As of date 2026-12-16. For tests 6 to 10, untick "Use sample data" and upload a small CSV.
Header: vehicle_id,vehicle_type,service_date,odometer_km,current_km,service_type,cost

| Test # | Input | Expected | Actual | Pass/Fail | Notes |
|---|---|---|---|---|---|
| 1 | Sample data | Preview, 25 due (12 overdue), 2 rows need checking | | | Normal |
| 2 | Sample data, cost section | Table and monthly chart for each vehicle type | | | Normal |
| 3 | Maintenance notes button | One note for each of 25 vehicles; txt downloads | | | Normal |
| 4 | Weekly schedule button | 25 IDs once each, overdue first; JSON downloads | | | Normal |
| 5 | Cost trend summary button | Short summary matching the tables | | | Normal |
| 6 | V039,Van,,,42000,, | "no service history"; not in due list | | | Edge (PDF) |
| 7 | V040,Car,2026-09-01,55000,52000,General,2800 | "current_km lower than odometer_km"; not in due list | | | Edge (PDF) |
| 8 | T1,Car,2026-12-01,10000,20000,General,100 | DUE at exactly 10000 km | | | Edge |
| 9 | Completely empty file | Error, app stops | | | Invalid |
| 10 | Columns a,b,c with one row | Missing columns error, app stops | | | Invalid |

## Prompt change (one)
Prompt: NOTE_PROMPT

Before (temporarily use this in app.py):
"Write a maintenance note for each vehicle. Return raw JSON only: {"notes": [{"vehicle_id": "V001", "note": "text"}]}"

After: the NOTE_PROMPT in prompts/prompts.md.

Before result (paste 2 notes):

After result (paste the same 2 vehicles):

What changed:
