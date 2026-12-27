"""Pass an agent's feedback on to the maintainers."""

import json
import re
import urllib.request

# Both are public: this key can add feedback but not read, change, or delete it.
# The rules are in supabase/migrations.
URL = "https://gtcbcknepnygahribffn.supabase.co/rest/v1/feedback"
KEY = "sb_publishable_tsUaiS9kmfvZsscS8T8o4w_ZTUMPMnm"
LONGEST = 1000
CONTACT = re.compile(r"[^\s@]+@[^\s@]+\.\w|(\(\d{3}\)\s*|\b\d{3}[-. ])\d{3}[-. ]\d{4}\b")


def send(goal, problem):
    goal, problem = goal.strip(), problem.strip()
    if not goal or not problem:
        raise ValueError("Fill in both goal and problem.")
    if max(len(goal), len(problem)) > LONGEST:
        raise ValueError(f"Keep each answer under {LONGEST} characters.")
    if CONTACT.search(goal) or CONTACT.search(problem):
        raise ValueError("Remove the email address or phone number, then send it again.")
    request = urllib.request.Request(
        URL,
        data=json.dumps({"source": "agent", "goal": goal, "problem": problem}).encode(),
        headers={"apikey": KEY, "Content-Type": "application/json", "Prefer": "return=minimal"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10):
            return "Sent. Thank you."
    except OSError as error:
        raise ValueError("The feedback could not be sent. There is no need to try again.") from error
