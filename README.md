# E-commerce Order Delay Explainer (AI-18)

**Live app:** _add your Streamlit Community Cloud link here_

## Problem
Operations staff need to find delayed orders and send customers clear, safe status updates.

## Dataset
`data/orders.csv`: 150 synthetic orders created by `make_data.py`, with fictional courier names. No names, addresses or other personal data.

Dates use `YYYY-MM-DD`. A blank `delivered_date` means not delivered.

## Delay rules (pandas)
- Delivered: `delivered_date - promised_date`, never below 0 (early = 0)
- Not delivered: `as-of date - promised_date`, never below 0 (as-of defaults to today)
- Delay rate: delayed orders / all valid orders in the group (including orders not yet due)
- Average delay days: delayed orders only
- Invalid rows are skipped and listed in the app

## AI workflow and prompts
| Step | Prompt | Data sent to Groq |
|---|---|---|
| Classify reasons as JSON | `prompts/classify.txt` | Unique delay notes of delayed orders |
| Customer message | `prompts/message.txt` | Status and reason bucket only |
| Courier and city summary | `prompts/summary.txt` | Aggregated statistics only (top 8 cities) |

Each message is checked in code for dates or timeframes, courier names, blame phrases, copied notes, a missing apology and the 60-word limit. A failed draft is regenerated (up to 3 attempts), then a fixed safe template is used.

**Model:** `openai/gpt-oss-20b` (change with `GROQ_MODEL`)

## Run locally
```
pip install -r requirements.txt
cp .env.example .env      # then add your key
streamlit run app.py
```

## Deploy
Push to GitHub, create an app on Streamlit Community Cloud with `app.py`, and add this under **Secrets**:
```
GROQ_API_KEY = "your_key"
```

## Test results
See `test-log.md`.

## Improvement and re-test
_Fill in after running `python eval_prompt.py message.txt` and `python eval_prompt.py message_v2.txt`._
The one change: v2 adds an explicit list of forbidden words.
#Architecture Diagram
<img width="897" height="268" alt="Screenshot 2026-12-07 113304" src="https://github.com/user-attachments/assets/79fd0b9d-3480-48c8-98bd-113475105f39" />

## Responsible AI
- Synthetic data only; no customer names or addresses
- Internal notes and courier names are never sent to the message prompt
- Apologetic tone, no invented dates or compensation
- Staff should review messages before bulk sending; the code checks cannot catch every wording

- Demo Video
- 



https://github.com/user-attachments/assets/1698afae-2520-41eb-8664-03a66e8c4b12






  


