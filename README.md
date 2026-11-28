# 🚒 Flagsmith Firefighter Kill-Switch Agent

**Team:** KapsLabs  
**Tracks:** Track 2 (AI Agents and Feature Flags) & Track 4 (Flagsmith Agent Skills)  
**🎥 Demo Video:** [Watch on YouTube](https://youtu.be/UNgs3c1EgUU)

An automated SRE incident response agent and reusable Agent Skill that detects production crashes, traces the culprit **Flagsmith** feature flag in source code, requests **Human-in-the-Loop** approval, disables the flag via Flagsmith's v2 Feature Versioning API, verifies live endpoint recovery, and opens a GitHub post-mortem issue—all in under 30 seconds and **862 LLM tokens**.

---

## ⚡ How It Works
1. **Incident Detection:** Reads only the latest 25 lines from `demo-app/app.log` (never dumps full logs).
2. **Code & Commit Tracing:** Scans the failing route in `demo-app/app.py` to locate the enclosing `is_feature_enabled("<flag_name>")` call and fetches the latest commit via `git log -n 1 --oneline`.
3. **Token-Efficient Flag Check:** Queries the Flagsmith API for only the target flag's state (`id`, `name`, `enabled`).
4. **AI Root-Cause Analysis (with Deterministic Fallback):** Summarizes the root cause, culprit flag, and mitigation in `<4` bullets using the Google GenAI SDK (`gemini-3.5-flash-lite` with multi-model and automatic local deterministic fallback so incident response never blocks during LLM outages).
5. **Human-in-the-Loop Gate:** Pauses for explicit `[y/N]` operator confirmation before touching any live flag.
6. **Kill-Switch & Live Verification:** Disables the flag via Flagsmith's v2 Feature Versioning API, waits for propagation, and verifies `HTTP 200 OK` on `/checkout`.
7. **Audit Trail & Metrics:** Automatically opens a GitHub post-mortem issue via `gh issue create` and prints a `Run Metrics` summary table.

---

## 🚩 How We Used Flagsmith
* **Flagsmith Cloud & Feature Flags:** Controls the live rollout of `new_checkout_flow` in the demo e-commerce checkout service.
* **Flagsmith Python SDK:** Integrated directly into `demo-app/app.py` to evaluate `is_feature_enabled("new_checkout_flow")` at runtime and route traffic between the new buggy flow and the safe legacy flow.
* **Flagsmith REST API (v1 & v2 Feature Versioning):** Used by `agent/tools.py` to inspect environment metadata and target flag state (v1), and to execute safe, versioned production kill-switch rollbacks (v2 Feature Versioning API).

---

## 📁 Project Structure
- `flagsmith-firefighter-killswitch/SKILL.md` — Reusable Agent Skill definition (Track 4) enforcing strict safety and token-efficiency guardrails.
- `agent/firefighter.py` — Main SRE orchestrator with `rich` terminal UI, Human-in-the-Loop gate, and token usage tracking.
- `agent/tools.py` — Modular tools for log tailing, code/git tracing, Flagsmith v1/v2 API calls, endpoint verification, and GitHub CLI integration.
- `demo-app/app.py` — Flask demo app simulating a `/checkout` `500 Internal Server Error` (`ZeroDivisionError`) behind the `new_checkout_flow` flag.

---

## 📊 Demo Run Metrics
| Metric | Value |
| :--- | :--- |
| **LLM Model** | `gemini-3.5-flash-lite` (with multi-model & deterministic fallback) |
| **Total LLM Tokens Used** | **862 tokens** |
| **Human-in-the-Loop Gate** | Enforced (`[y/N]` before mutation) |
| **Recovery Verification** | Live `HTTP 200 OK` on `/checkout` |
| **Post-Mortem Automation** | GitHub Issue auto-created via `gh` CLI |

---

## 🚀 Quick Start

### 1. Clone the Repository
```bash
git clone https://github.com/imemon07/firefighter-killswitch.git
cd firefighter-killswitch
```

### 2. Install Dependencies
```bash
pip install flask flagsmith google-genai python-dotenv requests rich
```
*(Make sure [GitHub CLI (`gh`)](https://cli.github.com/) is installed and authenticated via `gh auth login` for automated post-mortem issue creation.)*

### 3. Configure Environment Variables
Create a `.env` file in the project root with your Flagsmith and Gemini credentials:
```env
FLAGSMITH_ENV_KEY=your_flagsmith_environment_sdk_key
FLAGSMITH_API_TOKEN=your_flagsmith_org_or_user_api_token
FLAGSMITH_PROJECT_ID=your_flagsmith_project_id
FLAGSMITH_ENV_ID=your_flagsmith_environment_id
GEMINI_API_KEY=your_gemini_api_key
```

### 4. Start the Demo App & Trigger the Incident
1. In your Flagsmith dashboard, toggle **`new_checkout_flow`** **ON**.
2. Start the Flask demo app:
   ```bash
   python demo-app/app.py
   ```
3. Open `[http://127.0.0.1:5000/checkout](http://127.0.0.1:5000/checkout)` in your browser to trigger the `500 Internal Server Error` and write the traceback to `demo-app/app.log`.

### 5. Run the Firefighter Agent
In a second terminal, launch the agent:
```bash
python agent/firefighter.py
```
Review the Gemini root-cause summary, type **`y`** at the Human-in-the-Loop prompt to trigger the kill-switch, and watch the agent verify `HTTP 200 OK` recovery and generate a GitHub post-mortem issue.

---

## 🛠️ Tech Stack
Python · Flask · Flagsmith Cloud & REST API (v1/v2) · Google Gemini API (`google-genai`) · GitHub CLI (`gh`) · Rich CLI
