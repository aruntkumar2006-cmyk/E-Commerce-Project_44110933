"""Live prompt test (needs a key): python eval_prompt.py message.txt"""
import os
import sys

from dotenv import load_dotenv

import ai
from logic import check_message

load_dotenv()
NOTE_COURIERS = ["SwiftShip", "BlueKite", "ParcelPro", "MetroDrop", "ZoomCart"]
CASES = [(s, b) for s in ["Delivered", "Not delivered"]
         for b in ["Weather", "Traffic or transport", "High order volume",
                   "Warehouse or stock", "Address or contact issue", "Operational issue"]]

prompt = sys.argv[1] if len(sys.argv) > 1 else "message.txt"
client = ai.make_client(os.environ["GROQ_API_KEY"])
passed = 0
for status, bucket in CASES:
    state = ("already delivered, but late" if status == "Delivered"
             else "not delivered yet and past the promised time")
    text = ai._chat(client, ai.load_prompt(prompt),
                    f"Order status: {state}\nGeneral delay category: {bucket}")
    problems = check_message(text, NOTE_COURIERS)
    passed += not problems
    print("FAIL" if problems else "PASS", "|", status, "|", bucket, "|",
          ", ".join(problems), "|", text.replace("\n", " "))
print(f"{prompt}: {passed}/{len(CASES)} passed on the first attempt")
