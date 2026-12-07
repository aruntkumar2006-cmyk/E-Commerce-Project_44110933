# Test log

## Offline tests (`python test_offline.py`, run on the initial code)
| # | Test | Result |
|---|---|---|
| 1 | Delivered early gives 0 days | PASS |
| 2 | Delivered on promised date gives 0 | PASS |
| 3 | Delivered 3 days late gives 3 | PASS |
| 4 | Undelivered and overdue counts to as-of date | PASS |
| 5 | Undelivered and not yet due gives 0 | PASS |
| 6 | Empty file shows error | PASS |
| 7 | Wrong columns show error | PASS |
| 8 | Message with a date is rejected | PASS |
| 9 | Message saying tomorrow is rejected | PASS |
| 10 | Message naming a courier is rejected | PASS |
| 11 | Message copying the note is rejected | PASS |
| 12 | Message over 60 words is rejected | PASS |
| 13 | Fallback messages pass the checks | PASS |
| 14 | Sample CSV has 120+ valid rows and none rejected | PASS |

## Live tests (run with your Groq key)
| # | Test | Result |
|---|---|---|
| 15 | Sample CSV runs end to end | |
| 16 | Classification returns valid buckets | |
| 17 | Early delivery gets no message | |
| 18 | Overdue undelivered order gets a message with no date | |
| 19 | Summary numbers match the dashboard | |
| 20 | Wrong API key shows a clear error | |

## Prompt change and re-test
| Prompt | First-attempt passes (of 12) | Tone notes |
|---|---|---|
| message.txt | | |
| message_v2.txt | | |

Did it help? 
