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
    env_data = env_resp.json()
    project_id = env_data["project"]
    environment_id = env_data["id"]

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
        "environment_id": environment_id,
        "feature_id": target_feature["id"],
        "feature_state_id": target_state["id"],
        "enabled": target_state["enabled"]
    }


def disable_flag_with_approval(flag_name: str, feature_state_id: int, feature_id: int, environment_id: int) -> dict:
    print("\n⚠️  HUMAN APPROVAL REQUIRED ⚠️")
    choice = input(f"Do you approve disabling '{flag_name}' in Production? [y/N]: ").strip().lower()

    if choice != "y":
        return {"status": "aborted", "message": "Human operator declined the change."}

    # Flagsmith v2 feature versioning endpoint (uses integer environment_id)
    v2_url = f"https://api.flagsmith.com/api/v1/environments/{environment_id}/features/{feature_id}/versions/"
    v2_payload = {
        "publish_immediately": True,
        "feature_states_to_update": [
            {
                "feature": feature_id,
                "enabled": False,
                "feature_segment": None,
                "feature_state_value": {
                    "type": "unicode",
                    "string_value": None
                }
            }
        ]
    }
    resp = requests.post(v2_url, headers=HEADERS, json=v2_payload)
    if resp.status_code in (200, 201):
        return {"status": "disabled", "flag_name": flag_name, "enabled": False}

    # Fallback to v1 endpoint if v2 is not enabled
    v1_resp = requests.patch(
        f"{BASE_URL}/environments/{ENV_CLIENT_KEY}/featurestates/{feature_state_id}/",
        headers=HEADERS,
        json={"enabled": False}
    )
    if v1_resp.status_code == 200:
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