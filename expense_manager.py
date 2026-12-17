"""
expense_manager.py
==================
Core data-access layer for the Personal Expense Tracker.

Every expense record lives in a plain CSV file (expenses.csv).  This module
is the ONLY place that touches the CSV file.  It uses Python's built-in
``csv`` module exclusively:

  * csv.writer    -> writing brand new rows / creating the file
  * csv.DictReader-> reading records into dictionaries
  * csv.DictWriter-> rewriting the file after an edit or delete

No database is used anywhere in the project.  All validation happens here
so that invalid data can never corrupt the CSV file.

Functions implemented (as required by the project spec):
    1. add_expense()
    2. view_expenses()
    3. update_expense()
    4. delete_expense()
    5. filter_expenses()
    6. calculate_total_expenses()
    7. category_summary()
    8. monthly_summary()
    9. export_expenses()

Extra helpers: budget settings (JSON), validation helpers, ID generation.
"""

import csv
import json
import os
from collections import defaultdict
from datetime import datetime, date

# ---------------------------------------------------------------------------
# Configuration / constants
# ---------------------------------------------------------------------------

# Resolve paths relative to THIS file so the app works from any folder.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(BASE_DIR, "expenses.csv")
BUDGET_FILE = os.path.join(BASE_DIR, "budget.json")

# Exact column order required by the specification.
FIELDNAMES = [
    "expense_id",
    "title",
    "amount",
    "category",
    "date",
    "payment_method",
    "description",
]

# Allowed values used for validation (shared with the templates).
CATEGORIES = [
    "Food",
    "Transportation",
    "Shopping",
    "Education",
    "Healthcare",
    "Entertainment",
    "Bills and Utilities",
    "Travel",
    "Other",
]

PAYMENT_METHODS = [
    "Cash",
    "UPI",
    "Debit Card",
    "Credit Card",
    "Bank Transfer",
]

# Colour palette used consistently across charts and icons in the UI.
CATEGORY_COLORS = {
    "Food": "#8b5cf6",
    "Transportation": "#3b82f6",
    "Shopping": "#ec4899",
    "Education": "#06b6d4",
    "Healthcare": "#10b981",
    "Entertainment": "#f59e0b",
    "Bills and Utilities": "#6366f1",
    "Travel": "#14b8a6",
    "Other": "#94a3b8",
}

# Icons (emoji) used for category badges.
CATEGORY_ICONS = {
    "Food": "🍔",
    "Transportation": "🚗",
    "Shopping": "🛍️",
    "Education": "📚",
    "Healthcare": "🏥",
    "Entertainment": "🎬",
    "Bills and Utilities": "💡",
    "Travel": "✈️",
    "Other": "📦",
}

DATE_FORMAT = "%Y-%m-%d"  # ISO format -> sorts correctly as strings.


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _ensure_csv_exists():
    """Create the CSV file with a header row if it does not exist yet.

    Using csv.writer here satisfies the "use csv.writer() to save expenses"
    requirement for brand-new files.  If the file exists but is empty, we
    also write the header so DictReader never breaks.
    """
    try:
        needs_header = False
        if not os.path.exists(CSV_FILE):
            needs_header = True
        elif os.path.getsize(CSV_FILE) == 0:
            needs_header = True

        if needs_header:
            with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(FIELDNAMES)
    except (OSError, csv.Error) as exc:
        raise RuntimeError("Could not initialise the expense CSV file.") from exc


def _read_all_rows():
    """Read every valid record from the CSV using csv.DictReader.

    Invalid / incomplete records are skipped instead of crashing the app.
    Returns a list of normalised dictionaries.
    """
    _ensure_csv_exists()
    records = []
    try:
        with open(CSV_FILE, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Skip completely empty lines or rows missing key columns.
                if not row or not row.get("expense_id"):
                    continue
                normalised = {key: (row.get(key) or "").strip() for key in FIELDNAMES}
                # Skip rows whose amount cannot be converted (corrupt data).
                try:
                    float(normalised["amount"])
                except (ValueError, TypeError):
                    continue
                records.append(normalised)
    except (OSError, csv.Error) as exc:
        raise RuntimeError("Could not read the expense CSV file.") from exc
    return records


def _write_all_rows(records):
    """Rewrite the whole CSV file from a list of dicts using csv.DictWriter.

    This is used after editing or deleting a record so existing data is
    preserved exactly.  A temporary file + replace keeps writes atomic and
    prevents corruption if the process crashes mid-write.
    """
    try:
        temp_file = CSV_FILE + ".tmp"
        with open(temp_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES, extrasaction="ignore")
            writer.writeheader()
            for record in records:
                writer.writerow(record)
        os.replace(temp_file, CSV_FILE)
    except (OSError, csv.Error) as exc:
        raise RuntimeError("Could not write to the expense CSV file.") from exc


def _next_expense_id(records):
    """Generate the next sequential ID (EXP0001, EXP0002, ...).

    Uses a while loop to guarantee uniqueness even after deletions.
    """
    used = {r["expense_id"] for r in records}
    counter = 1
    while True:
        candidate = "EXP{:04d}".format(counter)
        if candidate not in used:
            return candidate
        counter += 1


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def validate_expense(data):
    """Validate a dictionary of expense fields.

    Returns (cleaned_dict, error_message).  ``error_message`` is None when
    everything is valid.  All required fields are checked, amounts must be
    positive numbers, and the date must be a real calendar date.
    """
    errors = []

    title = str(data.get("title", "")).strip()
    if not title:
        errors.append("Expense title is required.")
    elif len(title) > 100:
        errors.append("Expense title is too long (max 100 characters).")

    # Amount validation: must be a positive number with at most 2 decimals.
    raw_amount = str(data.get("amount", "")).strip()
    try:
        amount = float(raw_amount)
        if amount <= 0:
            errors.append("Amount must be greater than zero.")
        elif amount > 100000000:
            errors.append("Amount is unrealistically large.")
        else:
            amount = round(amount, 2)
    except (ValueError, TypeError):
        errors.append("Amount must be a valid number.")
        amount = None

    category = str(data.get("category", "")).strip()
    if not category:
        errors.append("Category is required.")
    elif category not in CATEGORIES:
        errors.append("Invalid category selected.")

    payment_method = str(data.get("payment_method", "")).strip()
    if not payment_method:
        errors.append("Payment method is required.")
    elif payment_method not in PAYMENT_METHODS:
        errors.append("Invalid payment method selected.")

    # Date validation: must be a real date and not in the far future.
    date_str = str(data.get("date", "")).strip()
    try:
        parsed = datetime.strptime(date_str, DATE_FORMAT).date()
        if parsed > date.today():
            errors.append("Date cannot be in the future.")
    except (ValueError, TypeError):
        errors.append("Date must be in YYYY-MM-DD format.")
        parsed = None

    description = str(data.get("description", "")).strip()
    if len(description) > 500:
        errors.append("Description is too long (max 500 characters).")

    if errors:
        return None, " ".join(errors)

    cleaned = {
        "title": title,
        "amount": "{:.2f}".format(amount),
        "category": category,
        "date": date_str,
        "payment_method": payment_method,
        "description": description,
    }
    return cleaned, None


# ---------------------------------------------------------------------------
# 1. ADD  /  2. VIEW
# ---------------------------------------------------------------------------

def add_expense(data):
    """Validate and append a new expense to the CSV.

    Returns (expense_id, None) on success or (None, error_message) on failure.
    New rows are written with csv.writer via the header-creation helper and
    appended through DictWriter so existing records are preserved.
    """
    cleaned, error = validate_expense(data)
    if error:
        return None, error

    try:
        records = _read_all_rows()
        expense_id = _next_expense_id(records)
        record = {"expense_id": expense_id}
        record.update(cleaned)

        # Append with DictWriter (preserves all earlier rows).
        with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES, extrasaction="ignore")
            writer.writerow(record)
        return expense_id, None
    except (OSError, csv.Error, RuntimeError) as exc:
        return None, "Could not save expense: {}".format(exc)


def view_expenses():
    """Return every expense as a list of dictionaries.

    Each dict also contains convenient numeric/derived fields (amount_value,
    month, color, icon) used by the templates and charts.
    """
    records = _read_all_rows()
    for r in records:
        r["amount_value"] = float(r["amount"])
        r["color"] = CATEGORY_COLORS.get(r["category"], "#94a3b8")
        r["icon"] = CATEGORY_ICONS.get(r["category"], "📦")
    return records


def get_expense_by_id(expense_id):
    """Return a single expense dictionary, or None when not found."""
    for record in view_expenses():
        if record["expense_id"] == expense_id:
            return record
    return None


# ---------------------------------------------------------------------------
# 3. UPDATE  /  4. DELETE
# ---------------------------------------------------------------------------

def update_expense(expense_id, data):
    """Replace an existing record identified by ``expense_id``.

    Uses csv.DictWriter to rewrite the file.  Returns (True, None) on success
    or (False, error_message) on failure.  The ID itself is never changed,
    which prevents duplicate/invalid ID problems.
    """
    if not expense_id:
        return False, "An expense ID is required."

    cleaned, error = validate_expense(data)
    if error:
        return False, error

    records = _read_all_rows()
    found = False
    for index, record in enumerate(records):
        if record["expense_id"] == expense_id:
            updated = {"expense_id": expense_id}
            updated.update(cleaned)
            records[index] = updated
            found = True
            break

    if not found:
        return False, "Expense not found (invalid ID)."

    try:
        _write_all_rows(records)
        return True, None
    except RuntimeError as exc:
        return False, str(exc)


def delete_expense(expense_id):
    """Remove an expense by ID and rewrite the file with DictWriter."""
    if not expense_id:
        return False, "An expense ID is required."

    records = _read_all_rows()
    remaining = [r for r in records if r["expense_id"] != expense_id]
    if len(remaining) == len(records):
        return False, "Expense not found (invalid ID)."

    try:
        _write_all_rows(remaining)
        return True, None
    except RuntimeError as exc:
        return False, str(exc)


# ---------------------------------------------------------------------------
# 5. FILTER
# ---------------------------------------------------------------------------

def filter_expenses(filters):
    """Filter expenses by any combination of criteria.

    Supported keys in ``filters``:
        category, start_date, end_date, min_amount, max_amount,
        payment_method, search

    All numeric/date parsing is defensive: bad values are simply ignored so
    the user always gets friendly results instead of a crash.
    Returns a list of matching expense dictionaries.
    """
    records = view_expenses()
    results = []

    category = (filters.get("category") or "").strip()
    payment_method = (filters.get("payment_method") or "").strip()
    start_date = (filters.get("start_date") or "").strip()
    end_date = (filters.get("end_date") or "").strip()
    search = (filters.get("search") or "").strip().lower()

    # Parse numeric bounds; ignore invalid values.
    try:
        min_amount = float(filters["min_amount"]) if filters.get("min_amount") else None
    except (ValueError, TypeError):
        min_amount = None
    try:
        max_amount = float(filters["max_amount"]) if filters.get("max_amount") else None
    except (ValueError, TypeError):
        max_amount = None

    # A for loop lets us apply every condition clearly and skip bad rows.
    for r in records:
        amount = r["amount_value"]
        if category and r["category"] != category:
            continue
        if payment_method and r["payment_method"] != payment_method:
            continue
        if start_date and r["date"] < start_date:
            continue
        if end_date and r["date"] > end_date:
            continue
        if min_amount is not None and amount < min_amount:
            continue
        if max_amount is not None and amount > max_amount:
            continue
        if search and search not in r["title"].lower() and search not in r["description"].lower():
            continue
        results.append(r)

    return results


# ---------------------------------------------------------------------------
# 6. TOTAL
# ---------------------------------------------------------------------------

def calculate_total_expenses(records=None):
    """Return the sum of all amounts (or the sum of the given records)."""
    if records is None:
        records = view_expenses()
    return round(sum(r["amount_value"] for r in records), 2)


# ---------------------------------------------------------------------------
# 7. CATEGORY SUMMARY
# ---------------------------------------------------------------------------

def category_summary(records=None):
    """Aggregate spending per category using Python dictionaries/defaultdict.

    Returns a list of dicts sorted by total spent (descending), each with:
      category, color, icon, total, count, average, percentage
    """
    if records is None:
        records = view_expenses()

    totals = defaultdict(float)
    counts = defaultdict(int)
    for r in records:
        totals[r["category"]] += r["amount_value"]
        counts[r["category"]] += 1

    grand_total = sum(totals.values())
    summary = []
    for category in totals:
        total = round(totals[category], 2)
        count = counts[category]
        summary.append({
            "category": category,
            "color": CATEGORY_COLORS.get(category, "#94a3b8"),
            "icon": CATEGORY_ICONS.get(category, "📦"),
            "total": total,
            "count": count,
            "average": round(total / count, 2) if count else 0.0,
            "percentage": round((total / grand_total) * 100, 1) if grand_total else 0.0,
        })

    summary.sort(key=lambda x: x["total"], reverse=True)
    return summary


# ---------------------------------------------------------------------------
# 8. MONTHLY SUMMARY
# ---------------------------------------------------------------------------

def monthly_summary(records=None):
    """Aggregate expenses by YYYY-MM key.

    Returns a dict mapping month-string -> {
        total, count, average_daily, highest_day, highest_day_amount, days
    }
    """
    if records is None:
        records = view_expenses()

    buckets = defaultdict(lambda: {"total": 0.0, "count": 0, "days": defaultdict(float)})
    for r in records:
        month = r["date"][:7]  # first 7 chars = YYYY-MM
        buckets[month]["total"] += r["amount_value"]
        buckets[month]["count"] += 1
        buckets[month]["days"][r["date"]] += r["amount_value"]

    result = {}
    for month, data in buckets.items():
        days = data["days"]
        highest_day = max(days, key=days.get) if days else ""
        distinct_days = len(days)
        result[month] = {
            "total": round(data["total"], 2),
            "count": data["count"],
            "average_daily": round(data["total"] / distinct_days, 2) if distinct_days else 0.0,
            "highest_day": highest_day,
            "highest_day_amount": round(days[highest_day], 2) if highest_day else 0.0,
            "days": distinct_days,
        }
    return result


def month_detail(year, month, records=None):
    """Detailed report for one calendar month (1-12).

    Returns totals plus a per-day breakdown and category split.
    """
    if records is None:
        records = view_expenses()
    prefix = "{:04d}-{:02d}".format(int(year), int(month))
    selected = [r for r in records if r["date"].startswith(prefix)]

    total = calculate_total_expenses(selected)
    count = len(selected)
    by_day = defaultdict(float)
    for r in selected:
        by_day[r["date"]] += r["amount_value"]

    highest_day = max(by_day, key=by_day.get) if by_day else ""
    active_days = len(by_day)

    return {
        "month_key": prefix,
        "total": round(total, 2),
        "count": count,
        "average_daily": round(total / active_days, 2) if active_days else 0.0,
        "highest_day": highest_day,
        "highest_day_amount": round(by_day[highest_day], 2) if highest_day else 0.0,
        "active_days": active_days,
        "categories": category_summary(selected),
        "records": selected,
    }


# ---------------------------------------------------------------------------
# 9. EXPORT
# ---------------------------------------------------------------------------

def export_expenses(records=None):
    """Produce CSV text for download using csv.writer + StringIO.

    If ``records`` is provided, only those rows are exported (used for the
    monthly report download).  Otherwise every expense is exported.
    """
    import io

    if records is None:
        records = view_expenses()

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=FIELDNAMES, extrasaction="ignore")
    writer.writeheader()
    for r in records:
        # Only write the official columns (strip derived helper fields).
        writer.writerow({key: r.get(key, "") for key in FIELDNAMES})
    return output.getvalue()


def export_month_csv(year, month):
    """CSV text containing only the expenses of the given month."""
    detail = month_detail(year, month)
    return export_expenses(detail["records"])


# ---------------------------------------------------------------------------
# Budget settings (stored in JSON, expenses stay in CSV)
# ---------------------------------------------------------------------------

def get_budget():
    """Read the monthly budget from budget.json (default 50000)."""
    default = {"monthly_budget": 50000.0}
    try:
        if not os.path.exists(BUDGET_FILE):
            with open(BUDGET_FILE, "w", encoding="utf-8") as f:
                json.dump(default, f, indent=4)
            return default["monthly_budget"]
        with open(BUDGET_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        value = float(data.get("monthly_budget", 50000.0))
        return value if value > 0 else 50000.0
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return default["monthly_budget"]


def set_budget(value):
    """Persist a new monthly budget. Returns (budget, error)."""
    try:
        amount = round(float(value), 2)
        if amount <= 0:
            return None, "Budget must be greater than zero."
        with open(BUDGET_FILE, "w", encoding="utf-8") as f:
            json.dump({"monthly_budget": amount}, f, indent=4)
        return amount, None
    except (ValueError, TypeError, OSError):
        return None, "Invalid budget value."


# ---------------------------------------------------------------------------
# Dashboard statistics (all derived from real CSV records)
# ---------------------------------------------------------------------------

def dashboard_stats():
    """Compute every dashboard number from the actual CSV data."""
    records = view_expenses()
    today = date.today().isoformat()
    this_month = today[:7]

    total = calculate_total_expenses(records)
    today_total = round(sum(r["amount_value"] for r in records if r["date"] == today), 2)
    month_total = round(sum(r["amount_value"] for r in records if r["date"].startswith(this_month)), 2)
    transaction_count = len(records)

    summary = category_summary(records)
    highest_category = summary[0] if summary else None

    # Recent 6 transactions sorted by date (newest first), tie-break by ID.
    recent = sorted(records, key=lambda r: (r["date"], r["expense_id"]), reverse=True)[:6]

    # Last 6 months trend for the line chart.
    months = monthly_summary(records)
    trend = []
    year, mon = date.today().year, date.today().month
    for _ in range(6):
        key = "{:04d}-{:02d}".format(year, mon)
        trend.append({
            "month": key,
            "label": datetime.strptime(key, "%Y-%m").strftime("%b"),
            "total": months.get(key, {}).get("total", 0.0),
        })
        mon -= 1
        if mon == 0:
            mon = 12
            year -= 1
    trend.reverse()

    budget = get_budget()
    budget_used = round((month_total / budget) * 100, 1) if budget else 0.0

    return {
        "total": total,
        "today_total": today_total,
        "month_total": month_total,
        "transaction_count": transaction_count,
        "highest_category": highest_category,
        "recent": recent,
        "trend": trend,
        "budget": budget,
        "budget_used": budget_used,
        "category_summary": summary,
    }
