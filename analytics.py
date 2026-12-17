"""
analytics.py
============
Higher-level analytics helpers built on top of expense_manager.py.

This module demonstrates the use of Python dictionaries, lists, loops,
conditional statements and the ``collections`` module for data aggregation.
It prepares ready-to-render data structures for the Category Analysis and
Monthly Reports pages.  No CSV access happens here directly - the data always
comes from expense_manager so there is a single source of truth.
"""

from collections import Counter, defaultdict
from datetime import date, datetime

import expense_manager as em


def full_category_analysis():
    """Return everything the Category Analysis page needs.

    Includes per-category stats, chart arrays, the top and bottom categories,
    and the overall grand total.
    """
    records = em.view_expenses()
    summary = em.category_summary(records)
    total = em.calculate_total_expenses(records)

    chart_labels = [item["category"] for item in summary]
    chart_values = [item["total"] for item in summary]
    chart_colors = [item["color"] for item in summary]

    # Counter demonstrates another collections tool for transaction counts.
    counts = Counter(r["category"] for r in records)

    highest = summary[0] if summary else None
    lowest = summary[-1] if summary else None

    return {
        "summary": summary,
        "total": total,
        "chart_labels": chart_labels,
        "chart_values": chart_values,
        "chart_colors": chart_colors,
        "highest": highest,
        "lowest": lowest,
        "counts": dict(counts),
        "category_count": len(summary),
        "transaction_count": len(records),
    }


def full_monthly_report(year, month):
    """Return the complete report payload for a selected month/year."""
    detail = em.month_detail(year, month)
    all_months = em.monthly_summary()

    # Build a comparison series: last 6 months up to the selected month.
    comparison = []
    y, m = int(year), int(month)
    for _ in range(6):
        key = "{:04d}-{:02d}".format(y, m)
        comparison.append({
            "key": key,
            "label": datetime.strptime(key, "%Y-%m").strftime("%b '%y"),
            "total": all_months.get(key, {}).get("total", 0.0),
            "count": all_months.get(key, {}).get("count", 0),
        })
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    comparison.reverse()

    # Per-day spending values for the daily chart (sorted chronologically).
    daily = defaultdict(float)
    for record in detail["records"]:
        daily[record["date"]] += record["amount_value"]
    daily_sorted = sorted(daily.items())
    daily_labels = [d.split("-")[-1] for d, _ in daily_sorted]
    daily_values = [round(v, 2) for _, v in daily_sorted]

    # Payment method breakdown via defaultdict.
    by_method = defaultdict(float)
    for record in detail["records"]:
        by_method[record["payment_method"]] += record["amount_value"]

    return {
        "detail": detail,
        "comparison": comparison,
        "daily_labels": daily_labels,
        "daily_values": daily_values,
        "payment_breakdown": dict(by_method),
        "year": int(year),
        "month": int(month),
        "month_name": datetime(int(year), int(month), 1).strftime("%B %Y"),
    }


def available_months():
    """List all YYYY-MM keys present in the CSV, newest first."""
    months = sorted(em.monthly_summary().keys(), reverse=True)
    if not months:
        # Always offer the current month even when there is no data yet.
        today = date.today()
        months = ["{:04d}-{:02d}".format(today.year, today.month)]
    return months


def payment_summary(records=None):
    """Aggregate totals and counts per payment method."""
    if records is None:
        records = em.view_expenses()
    totals = defaultdict(float)
    counts = defaultdict(int)
    for r in records:
        totals[r["payment_method"]] += r["amount_value"]
        counts[r["payment_method"]] += 1

    result = []
    for method in totals:
        result.append({
            "method": method,
            "total": round(totals[method], 2),
            "count": counts[method],
        })
    result.sort(key=lambda x: x["total"], reverse=True)
    return result


def budget_status():
    """Return budget, current-month spend, percentage and remaining amount."""
    stats = em.dashboard_stats()
    budget = stats["budget"]
    spent = stats["month_total"]
    remaining = round(budget - spent, 2)
    return {
        "budget": budget,
        "spent": spent,
        "remaining": remaining,
        "percent": min(stats["budget_used"], 100.0),
        "raw_percent": stats["budget_used"],
        "over_budget": spent > budget,
    }
