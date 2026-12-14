# 07 · Loom script (target 7 min, hard range 5 to 10)

Record at 1280 × 720, browser full screen, notifications off. Pick the trip with the most interesting live weather that day.

| Time | Show | Say (short) |
|---|---|---|
| 0:00 to 0:30 | Landing page | Who I am. What the app does in one line: picks the safest truck route using weather at the truck's arrival time. |
| 0:30 to 1:30 | Fill form, hit Plan | Inputs. Why the interval matters (resolution vs API calls). |
| 1:30 to 3:00 | Routes + banner + cards | 3 routes, how they're generated (ORS truck profile; via-town detours because free alternatives stop at 100 km). Read the recommendation reason. Point at the miles-by-level bars. |
| 3:00 to 4:00 | Hover checkpoints | ETA-matched weather: the truck hits mile 300 at 9 PM, so we read the 9 PM forecast. Show a load-rule escalation if one exists. |
| 4:00 to 5:15 | Heatmap slider, press Play | The storm moving across the corridor over 48 h. Explain why it's smooth: data loaded once, slider only changes a GPU paint expression. |
| 5:15 to 6:30 | VS Code: `risk/rules.py`, `recommend.py`, test run | Half-open thresholds, load rules only raise, segment = max of endpoints, ranking tuple. `pytest` green. |
| 6:30 to 7:00 | README / decisions | Assumptions are documented in `08-DECISIONS.md`. What I'd add next: HOS breaks, best departure time. |

Do not read code line by line. Show the logic, then show the tests prove it.
