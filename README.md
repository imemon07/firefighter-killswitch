# 🚒 Flagsmith Firefighter Kill-Switch Agent

**Team:** KapsLabs  
**Tracks:** Track 2 (AI Agents) & Track 4 (Agent Skills)

An automated SRE incident response agent that detects production crashes, traces the culprit **Flagsmith** feature flag in source code, requests **Human-in-the-Loop** approval, disables the flag via Flagsmith's v2 Feature Versioning API, verifies live endpoint recovery, and opens a GitHub post-mortem issue—all with strict token efficiency.

---

## ⚡ How It Works
1. **Incident Detection:** Reads the latest 25 lines from `demo-app/app.log` (never dumps full logs).
2. **Code Tracing:** Greps the failing route in `demo-app/app.py` to locate the enclosing `is_feature_enabled("<flag_name>")` call and latest `git` commit.
3. **Token-Efficient Flag Check:** Queries Flagsmith API for only the target flag's state (`id`, `name`, `enabled`).
4. **AI Root-Cause Analysis (with Deterministic Fallback):** Summarizes root cause, culprit flag, and mitigation in <4 bullets using Gemini API, with an automatic local fallback so incident response never blocks during LLM outages.
5. **Human-in-the-Loop Gate:** Requires explicit `[y/N]` operator approval before touching Production.
6. **Kill-Switch & Live Verification:** Disables the flag via Flagsmith API, waits for propagation, and verifies `HTTP 200 OK` on `/checkout`.
7. **Audit Trail:** Automatically creates a GitHub post-mortem issue via `gh issue create` and prints a Run Metrics table.

---

## 📁 Project Structure
- `flagsmith-firefighter-killswitch/SKILL.md` — Reusable Agent Skill definition (Track 4) with strict safety & token-efficiency rules.
- `agent/firefighter.py` — Main SRE orchestrator with `rich` terminal UI and token tracking.
- `agent/tools.py` — Modular tools for log parsing, code tracing, Flagsmith v2 API, endpoint verification, and GitHub CLI.
- `demo-app/app.py` — Flask demo app simulating a `/checkout` crash controlled by the `new_checkout_flow` flag.

---

## 🚀 Quick Start
1. Install dependencies:
   ```bash
   pip install flask flagsmith google-genai python-dotenv requests rich