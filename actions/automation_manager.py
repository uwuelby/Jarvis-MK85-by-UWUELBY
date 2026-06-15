from __future__ import annotations

import json
import shlex
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from integration.memory import memory
from memory.memory_layers import get_short_term, query_midterm
from actions.security_events import log_security_event, summarize_security_events

MODULE_DIR = Path(__file__).resolve().parent
AUTOMATION_REPORT_DIR = MODULE_DIR / "automation_reports"
AUTOMATION_REPORT_DIR.mkdir(parents=True, exist_ok=True)


def _safe_parse_workflow(workflow_text: str) -> list[dict[str, Any]]:
    if not workflow_text:
        return []

    try:
        data = json.loads(workflow_text)
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            return [data]
    except Exception:
        pass

    steps = []
    for line in workflow_text.splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" in line:
            action, payload = line.split(":", 1)
            steps.append({"action": action.strip().lower(), "payload": payload.strip()})
        else:
            steps.append({"action": line.strip().lower()})
    return steps


def _run_shell_command(command: str) -> str:
    if not command:
        return "No shell command provided."
    log_security_event(
        "workflow_shell",
        command,
        severity="LOW",
        source="automation_manager",
        category="automation",
    )
    try:
        parts = shlex.split(command)
        result = subprocess.run(parts, capture_output=True, text=True, timeout=60)
        output = result.stdout.strip() or result.stderr.strip() or "Command completed with no output."
        log_security_event(
            "workflow_shell_result",
            output[:500],
            severity="INFO" if result.returncode == 0 else "MEDIUM",
            source="automation_manager",
            category="automation",
            metadata={"returncode": result.returncode},
        )
        return f"Shell result: {output}"
    except Exception as e:
        log_security_event(
            "workflow_shell_error",
            str(e),
            severity="MEDIUM",
            source="automation_manager",
            category="automation",
        )
        return f"Shell execution failed: {e}"


def _summarize_automation_history(n: int = 20) -> str:
    history = memory.get_automation_history(n)
    if not history:
        return "No automation history is available yet."
    lines = [f"Automation history (last {len(history)} entries):"]
    for entry in history:
        lines.append(f"- [{entry['timestamp']}] {entry['action']} => {entry['status']} | {entry['result']}")
    return "\n".join(lines)


def _compile_report(parameters: dict[str, Any]) -> str:
    history_n = int(parameters.get("history_n", 10))
    task_n = int(parameters.get("task_n", 10))
    threat_n = int(parameters.get("threat_n", 10))
    save_report = bool(parameters.get("save_report", False))

    report_lines = [f"Automation Manager report generated: {datetime.now().isoformat()}"]

    report_lines.append("\n[Automation history]")
    automation_history = memory.get_automation_history(history_n)
    if automation_history:
        for entry in automation_history:
            report_lines.append(f"* {entry['timestamp']} | {entry['action']} | {entry['status']} | {entry['result']}")
    else:
        report_lines.append("* No automation actions recorded.")

    report_lines.append("\n[Pending tasks]")
    pending = memory.get_pending_tasks()[:task_n]
    if pending:
        for task in pending:
            report_lines.append(f"* #{task['id']} [{task['priority']}] {task['task']} (created {task['created']})")
    else:
        report_lines.append("* No pending tasks found.")

    report_lines.append("\n[Recent threats]")
    threats = memory.get_recent_threats(threat_n)
    if threats:
        for threat in threats:
            report_lines.append(f"* {threat['timestamp']} | {threat['severity']} | {threat['type']} | {threat['details']}")
    else:
        report_lines.append("* No recent threats logged.")

    report_lines.append("\n[Normalized event stream]")
    report_lines.append(summarize_security_events(max(threat_n, 10)))

    report_lines.append("\n[Developer & project signals]")
    project_notes = query_midterm("project", limit=10)
    habit_notes = query_midterm("habit", limit=10)
    if project_notes or habit_notes:
        for note in project_notes + habit_notes:
            report_lines.append(f"* [{note['category']}] {note['value']} ({note['source']})")
    else:
        report_lines.append("* No developer habit or project observations recorded.")

    if save_report:
        filename = AUTOMATION_REPORT_DIR / f"automation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        filename.write_text("\n".join(report_lines), encoding="utf-8")
        report_lines.append(f"\nReport saved to {filename}")

    return "\n".join(report_lines)


def _plan_workflow(description: str) -> str:
    if not description:
        return "Please provide a workflow goal or description."

    commands = []
    lower = description.lower()
    if "security" in lower or "audit" in lower:
        commands.append({"action": "report", "save_report": True})
        commands.append({"action": "shell", "command": "echo Security scan placeholder"})
    if "code" in lower or "project" in lower or "report" in lower:
        commands.append({"action": "report", "save_report": True})
        commands.append({"action": "shell", "command": "echo Analyze codebase placeholder"})
    if "workflow" in lower or "automate" in lower:
        commands.append({"action": "status"})

    if not commands:
        commands.append({"action": "status"})

    return json.dumps(commands, ensure_ascii=False, indent=2)


def _run_workflow(steps: list[dict[str, Any]]) -> str:
    if not steps:
        return "No workflow steps provided."

    outputs = []
    for idx, step in enumerate(steps, start=1):
        action = str(step.get("action", "")).lower()
        outputs.append(f"Step {idx}: {action}")
        if action == "shell":
            outputs.append(_run_shell_command(str(step.get("command", ""))))
        elif action == "report":
            outputs.append(_compile_report(step))
        elif action == "status":
            outputs.append(_summarize_automation_history(int(step.get("history_n", 10))))
        else:
            outputs.append(f"Unknown workflow action: {action}. Supported: shell, report, status.")

    return "\n\n".join(outputs)


def automation_manager_action(parameters: dict[str, Any]) -> str:
    action = str(parameters.get("action", "status")).lower()
    description = str(parameters.get("description", "")).strip()
    workflow = str(parameters.get("workflow", "")).strip()

    if action == "status":
        return _summarize_automation_history(int(parameters.get("history_n", 10)))

    if action == "report":
        return _compile_report(parameters)

    if action == "plan_workflow":
        return _plan_workflow(description)

    if action == "run_workflow":
        steps = _safe_parse_workflow(workflow)
        return _run_workflow(steps)

    if action == "summarize_sources":
        sources = [
            f"Pending tasks: {len(memory.get_pending_tasks())}",
            f"Automation steps: {len(memory.get_automation_history(50))}",
            f"Recent threats: {len(memory.get_recent_threats(20))}",
            f"Project signals: {len(query_midterm('project', limit=50))}",
        ]
        return " | ".join(sources)

    return "Unknown automation manager action. Use status, report, plan_workflow, run_workflow, or summarize_sources."


if __name__ == "__main__":
    print(automation_manager_action({"action": "status"}))
