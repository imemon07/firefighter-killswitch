---
name: flagsmith-firefighter-killswitch
description: Incident response workflow that traces a production error log to its Flagsmith feature flag, asks for human approval, disables the flag to restore service, verifies the fix, and opens a GitHub post-mortem issue.
---

# Flagsmith Firefighter Kill-Switch Skill

Use this skill when a production error or crash occurs and needs to be mitigated immediately by disabling the responsible Flagsmith feature flag.

## Strict Safety & Token-Efficiency Rules
1. **Token Efficiency:** Always use `--json` with `--jq` when querying the Flagsmith CLI or GitHub CLI so only required fields (`name`, `id`, `enabled`) are returned. Never dump full raw JSON payloads into context.
2. **Human-in-the-Loop Gate:** NEVER disable or modify a production feature flag without explicit human confirmation (`y/N`).

## Workflow Steps

### 1. Inspect the Latest Error
Read the last 25 lines of the error log (`demo-app/app.log`) to identify the failing file path, line number, and exception message.

### 2. Trace the Responsible Feature Flag
Search the failing file around the error line using `grep` to find the enclosing Flagsmith flag check (`is_feature_enabled("<flag_name>")`). Also check the latest commit touching that file using `git log -n 1 --oneline`.

### 3. Verify Flag Status (Token-Efficient)
Check the flag's current state using Flagsmith CLI with minimal output:
```bash
flagsmith flags list --json | jq '.[] | select(.name=="<flag_name>") | {id, name, enabled}'
4. Request Human Approval
Present a concise incident summary to the operator:

Error:

Culprit Flag: <flag_name>

Action: Disable <flag_name> in Production

Ask: Do you approve disabling "<flag_name>" in Production? [y/N]
If the user declines, abort immediately and make no changes.

5. Kill Flag, Verify Fix & Create Audit Trail
Once approved:

Disable the flag via Flagsmith CLI / API.

Verify the endpoint recovers (HTTP 200 OK on /checkout).

Create a follow-up GitHub issue using gh issue create.

Print the total token usage for the run.

## Step 6: AI Agent Banao (Sirf 2 Files)

Ab `agent` folder ke andar 2 files banani hain.

### Step 6.1: `agent/tools.py` banao
`agent` folder par right-click karo → **New File** → naam rakho **`tools.py`**  
Isme yeh poora code paste karke save (`Ctrl + S`) kar do:

```python
import os
import re
import subprocess
import requests
from dotenv import load_dotenv

load_dotenv()

ADMIN_KEY = os.getenv("FLAGSMITH_ADMIN_KEY")
ENV_CLIENT_KEY = os.getenv("FLAGSMITH_CLIENT_KEY")
BASE_URL = "https://api.flagsmith.com/api/v1"
HEADERS = {"Authorization": f"Token {ADMIN_KEY}", "Content-Type": "application/json"}


def read_latest_error(log_file: str = "demo-app/app.log") -> str:
    if not os.path.exists(log_file):
        return "No error log found."
    with open(log_file, "r", encoding="utf-8") as f:
        lines = f.readlines()
    return "".join(lines[-25:])


def trace_flag_in_code(file_path: str = "demo-app/app.py") -> dict:
    flags_found = []
    if os.path.exists(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        flags_found = re.findall(r'is_feature_enabled\(["\']([^"\']+)["\']\)', content)

    try:
        commit = subprocess.check_output(
            ["git", "log", "-n", "1", "--oneline", file_path],
            stderr=subprocess.DEVNULL,
            text=True
        ).strip()
    except Exception:
        commit = "No git commit yet"

    return {"file": file_path, "flags_found": list(set(flags_found)), "latest_commit": commit}


def get_flag_status(flag_name: str) -> dict:
    env_resp = requests.get(f"{BASE_URL}/environments/{ENV_CLIENT_KEY}/", headers=HEADERS)
    if env_resp.status_code != 200:
        return {"error": f"Failed to fetch environment: {env_resp.text}"}
    project_id = env_resp.json()["project"]

    feat_resp = requests.get(f"{BASE_URL}/projects/{project_id}/features/", headers=HEADERS)
    features = feat_resp.json().get("results", [])
    target_feature = next((f for f in features if f["name"] == flag_name), None)
    if not target_feature:
        return {"error": f"Flag '{flag_name}' not found."}

    fs_resp = requests.get(f"{BASE_URL}/environments/{ENV_CLIENT_KEY}/featurestates/", headers=HEADERS)
    states = fs_resp.json().get("results", [])
    target_state = next((s for s in states if s["feature"] == target_feature["id"]), None)
    if not target_state:
        return {"error": f"Feature state for '{flag_name}' not found."}

    return {
        "flag_name": flag_name,
        "feature_state_id": target_state["id"],
        "enabled": target_state["enabled"]
    }


def disable_flag_with_approval(flag_name: str, feature_state_id: int) -> dict:
    print("\n⚠️  HUMAN APPROVAL REQUIRED ⚠️")
    choice = input(f"Do you approve disabling '{flag_name}' in Production? [y/N]: ").strip().lower()

    if choice != "y":
        return {"status": "aborted", "message": "Human operator declined the change."}

    resp = requests.patch(
        f"{BASE_URL}/environments/{ENV_CLIENT_KEY}/featurestates/{feature_state_id}/",
        headers=HEADERS,
        json={"enabled": False}
    )
    if resp.status_code == 200:
        return {"status": "disabled", "flag_name": flag_name, "enabled": False}
    return {"status": "error", "details": resp.text}


def verify_endpoint(url: str = "http://127.0.0.1:5000/checkout") -> dict:
    try:
        r = requests.get(url, timeout=5)
        return {"http_status": r.status_code, "response": r.text.strip()}
    except Exception as e:
        return {"http_status": 0, "error": str(e)}


def create_github_issue(title: str, body: str) -> str:
    try:
        output = subprocess.check_output(
            ["gh", "issue", "create", "--title", title, "--body", body],
            stderr=subprocess.STDOUT,
            text=True
        ).strip()
        return f"GitHub Issue created: {output}"
    except Exception as e:
        return f"Skipped GitHub issue (push repo to GitHub first): {e}"