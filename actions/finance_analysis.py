from pathlib import Path
import json
import re
from datetime import datetime
from memory.memory_layers import remember

MODULE_DIR = Path(__file__).resolve().parent
FINANCE_LOG = MODULE_DIR / "finance_log.jsonl"


def _write_log(entry: dict) -> None:
    try:
        with open(FINANCE_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _normalize_amount(value: str | float | int) -> float:
    try:
        if isinstance(value, str):
            value = value.replace("$", "").replace("€", "").replace(",", "")
        return float(value)
    except Exception:
        return 0.0


def _parse_transaction_line(line: str) -> dict:
    parts = [part.strip() for part in line.split(",") if part.strip()]
    item = {"date": "", "amount": 0.0, "category": "misc", "note": ""}
    if parts:
        item["date"] = parts[0]
    if len(parts) > 1:
        item["amount"] = _normalize_amount(parts[1])
    if len(parts) > 2:
        item["category"] = parts[2]
    if len(parts) > 3:
        item["note"] = parts[3]
    return item


def _analyze_transactions(transactions: list[dict]) -> str:
    summary = []
    total = 0.0
    categories = {}
    for tx in transactions:
        amount = _normalize_amount(tx.get("amount", 0))
        total += amount
        cat = str(tx.get("category", "misc")).lower() or "misc"
        categories[cat] = categories.get(cat, 0.0) + amount

    if not transactions:
        return "No financial transactions were provided."

    summary.append(f"Transactions analyzed: {len(transactions)}.")
    summary.append(f"Net total: {total:.2f}.")
    if categories:
        top = sorted(categories.items(), key=lambda x: abs(x[1]), reverse=True)[:5]
        summary.append("Top categories: " + ", ".join(f"{k}: {v:.2f}" for k, v in top))
    if total < 0:
        summary.append("Your cashflow is negative overall. Consider reducing expenses or increasing income.")
    elif total > 0:
        summary.append("Your current transactions show positive net cashflow.")
    return " ".join(summary)


def finance_analysis_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).lower()
    category = str(parameters.get("category", "")).strip()
    note = str(parameters.get("note", "")).strip()
    amount = parameters.get("amount")
    transactions = parameters.get("transactions")
    content = str(parameters.get("content", "")).strip()

    if action == "track":
        if amount is None:
            return "Provide amount for the financial transaction."
        tx = {
            "date": str(parameters.get("date", datetime.now().date().isoformat())),
            "amount": _normalize_amount(amount),
            "category": category or "misc",
            "note": note,
        }
        remember("finance", f"tx_{int(datetime.now().timestamp())}", json.dumps(tx, ensure_ascii=False), emotion="neutral", source="finance", importance="high")
        _write_log({"type": "track", "transaction": tx, "timestamp": datetime.now().isoformat()})
        return f"Transaction recorded: {tx['category']} {tx['amount']:.2f}."

    if action == "summary":
        parsed = []
        if isinstance(transactions, str) and transactions.strip():
            parsed = [_parse_transaction_line(line) for line in transactions.splitlines() if line.strip()]
        elif isinstance(transactions, list):
            parsed = [tx if isinstance(tx, dict) else _parse_transaction_line(str(tx)) for tx in transactions]
        elif content:
            parsed = [_parse_transaction_line(line) for line in content.splitlines() if line.strip()]

        report = _analyze_transactions(parsed)
        _write_log({"type": "summary", "report": report, "timestamp": datetime.now().isoformat()})
        return report

    if action == "forecast":
        try:
            amount_float = _normalize_amount(amount)
            period = int(parameters.get("months", 3))
            forecast = amount_float * period
            return f"Projected amount for {period} months at current rate: {forecast:.2f}."
        except Exception:
            return "Provide a valid monthly amount and optional months count."

    if action == "status":
        return "Finance analysis module is ready. Use track, summary, forecast, or status."

    return "Unknown finance action. Use track, summary, forecast, or status."
