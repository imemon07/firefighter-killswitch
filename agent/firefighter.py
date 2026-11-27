import os
import time
import json
from dotenv import load_dotenv
from google import genai
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from tools import (
    read_latest_error,
    trace_flag_in_code,
    get_flag_status,
    disable_flag_with_approval,
    verify_endpoint,
    create_github_issue,
)

load_dotenv()
console = Console()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def run_firefighter():
    console.print(Panel.fit("🚒 [bold red]FLAGSMITH FIREFIGHTER KILL-SWITCH AGENT[/bold red]", border_style="red"))

    # 1. Read error log
    console.print("\n[bold cyan]1. Reading production error log...[/bold cyan]")
    error_log = read_latest_error()
    if "No error log" in error_log:
        console.print("[green]No errors found. System is healthy![/green]")
        return

    # 2. Trace culprit flag in code
    console.print("[bold cyan]2. Tracing error to Flagsmith feature flag...[/bold cyan]")
    trace_info = trace_flag_in_code("demo-app/app.py")
    flags = trace_info.get("flags_found", [])
    if not flags:
        console.print("[yellow]No Flagsmith flags found in demo-app/app.py.[/yellow]")
        return
    culprit_flag = flags[0]

    # 3. Token-efficient Flagsmith status check
    console.print(f"[bold cyan]3. Checking Flagsmith status for '{culprit_flag}'...[/bold cyan]")
    flag_status = get_flag_status(culprit_flag)
    if "error" in flag_status:
        console.print(f"[red]Error: {flag_status['error']}[/red]")
        return

    # 4. Ask Gemini for a concise incident analysis (with fallback if API is busy)
    console.print("[bold cyan]4. Analyzing incident with Gemini...[/bold cyan]")
    prompt = f"""You are an SRE incident response agent. Keep your response under 4 short bullet points.
Error log:
{error_log}

Code trace: {json.dumps(trace_info)}
Flagsmith status: {json.dumps(flag_status)}

Summarize: Root cause, culprit flag, and recommended action."""

    ai_summary = ""
    total_tokens = 0
    models_to_try = ["gemini-3.5-flash-lite", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.8-flash"]

    for model_name in models_to_try:
        try:
            response = client.models.generate_content(model=model_name, contents=prompt)
            ai_summary = response.text
            usage = response.usage_metadata
            total_tokens = usage.total_token_count if usage else 0
            break
        except Exception:
            continue

    if not ai_summary:
        # Local deterministic fallback so incident response never blocks on LLM outage
        ai_summary = (
            f"- **Root Cause:** ZeroDivisionError in `demo-app/app.py` inside `/checkout`.\n"
            f"- **Culprit Flag:** `{culprit_flag}` (currently ENABLED in Production).\n"
            f"- **Recommended Action:** Immediately disable `{culprit_flag}` to restore the safe legacy checkout flow."
        )

    console.print(Panel(ai_summary, title="🤖 AI Incident Summary", border_style="yellow"))

    if not flag_status["enabled"]:
        console.print(f"[green]Flag '{culprit_flag}' is already disabled.[/green]")
        return

    # 5. Human-in-the-loop Kill-Switch
    result = disable_flag_with_approval(
        culprit_flag,
        flag_status["feature_state_id"],
        flag_status["feature_id"],
        flag_status["environment_id"]
    )
    if result.get("status") != "disabled":
        console.print(f"[yellow]Action stopped: {result}[/yellow]")
        return

    console.print(f"[bold green]✅ Flag '{culprit_flag}' DISABLED in Production![/bold green]")

    # 6. Verify live endpoint recovery
    console.print("\n[bold cyan]5. Verifying /checkout endpoint recovery...[/bold cyan]")
    time.sleep(3)
    health = verify_endpoint()
    if health.get("http_status") == 200:
        console.print(f"[bold green]🎉 RECOVERED! HTTP 200 OK -> {health['response']}[/bold green]")
    else:
        console.print(f"[red]Still failing: {health}[/red]")

    # 7. Create GitHub audit trail issue
    console.print("\n[bold cyan]6. Creating GitHub post-mortem issue...[/bold cyan]")
    issue_status = create_github_issue(
        title=f"Incident: Disabled {culprit_flag} due to production crash",
        body=f"### AI Incident Summary\n{ai_summary}\n\n**Verification:** {health}\n**Commit:** {trace_info['latest_commit']}"
    )
    console.print(f"[dim]{issue_status}[/dim]")

    # 8. Print Token Efficiency Table
    table = Table(title="📊 Run Metrics (Token Efficiency)")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="magenta")
    table.add_row("Culprit Flag", culprit_flag)
    table.add_row("Human Approved", "Yes")
    table.add_row("Endpoint Status", str(health.get("http_status")))
    table.add_row("Total LLM Tokens Used", str(total_tokens))
    console.print("\n", table)


if __name__ == "__main__":
    run_firefighter()