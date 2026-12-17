"""
app.py
======
Flask web application for the Personal Expense Tracker with CSV.

This file defines the routes (pages + actions).  All data processing,
validation and CSV file handling is delegated to expense_manager.py and
analytics.py.  Flask is only responsible for HTTP plumbing, templates and
user feedback via flash messages (rendered as toast notifications).
"""

import os
from datetime import date

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

import analytics
import expense_manager as em

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "expense-tracker-demo-secret-key")

# Make shared constants available to every template (nav bars, forms, colours).
@app.context_processor
def inject_globals():
    return {
        "categories": em.CATEGORIES,
        "payment_methods": em.PAYMENT_METHODS,
        "category_colors": em.CATEGORY_COLORS,
        "category_icons": em.CATEGORY_ICONS,
        "current_year": date.today().year,
    }


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Dashboard with summary cards, charts and recent transactions."""
    stats = em.dashboard_stats()
    return render_template("index.html", stats=stats, active_page="dashboard")


# ---------------------------------------------------------------------------
# Add / Edit expenses
# ---------------------------------------------------------------------------

@app.route("/add", methods=["GET", "POST"])
def add_expense():
    """Display and process the Add Expense form."""
    if request.method == "POST":
        form = {
            "title": request.form.get("title", ""),
            "amount": request.form.get("amount", ""),
            "category": request.form.get("category", ""),
            "date": request.form.get("date", ""),
            "payment_method": request.form.get("payment_method", ""),
            "description": request.form.get("description", ""),
        }
        expense_id, error = em.add_expense(form)
        if error:
            flash(error, "error")
            return render_template("add_expense.html", form=form, active_page="add", editing=False)
        flash("Expense added successfully (ID: {}).".format(expense_id), "success")
        return redirect(url_for("index"))

    # Pre-fill today's date for convenience.
    form = {"date": date.today().isoformat()}
    return render_template("add_expense.html", form=form, active_page="add", editing=False)


@app.route("/expenses/edit/<expense_id>", methods=["GET", "POST"])
def edit_expense(expense_id):
    """Edit an existing expense identified by its ID."""
    record = em.get_expense_by_id(expense_id)
    if record is None:
        flash("Expense not found. It may have been deleted.", "error")
        return redirect(url_for("all_expenses"))

    if request.method == "POST":
        form = {
            "title": request.form.get("title", ""),
            "amount": request.form.get("amount", ""),
            "category": request.form.get("category", ""),
            "date": request.form.get("date", ""),
            "payment_method": request.form.get("payment_method", ""),
            "description": request.form.get("description", ""),
        }
        success, error = em.update_expense(expense_id, form)
        if error:
            flash(error, "error")
            return render_template(
                "add_expense.html", form=form, active_page="expenses",
                editing=True, expense_id=expense_id,
            )
        flash("Expense {} updated successfully.".format(expense_id), "success")
        return redirect(url_for("all_expenses"))

    return render_template(
        "add_expense.html", form=record, active_page="expenses",
        editing=True, expense_id=expense_id,
    )


# ---------------------------------------------------------------------------
# View / Search / Sort / Delete all expenses
# ---------------------------------------------------------------------------

@app.route("/expenses")
def all_expenses():
    """Transaction table with server-side search and sorting."""
    records = em.view_expenses()

    search = (request.args.get("search") or "").strip().lower()
    if search:
        records = [
            r for r in records
            if search in r["title"].lower()
            or search in r["description"].lower()
            or search in r["category"].lower()
        ]

    sort = request.args.get("sort", "date_desc")
    if sort == "date_asc":
        records.sort(key=lambda r: (r["date"], r["expense_id"]))
    elif sort == "date_desc":
        records.sort(key=lambda r: (r["date"], r["expense_id"]), reverse=True)
    elif sort == "amount_asc":
        records.sort(key=lambda r: r["amount_value"])
    elif sort == "amount_desc":
        records.sort(key=lambda r: r["amount_value"], reverse=True)
    elif sort == "title_asc":
        records.sort(key=lambda r: r["title"].lower())

    return render_template(
        "expenses.html",
        expenses=records,
        total_count=len(records),
        grand_total=em.calculate_total_expenses(records),
        search=search,
        sort=sort,
        active_page="expenses",
    )


@app.route("/expenses/delete/<expense_id>", methods=["POST"])
def delete_expense(expense_id):
    """Delete a record after an explicit POST (confirmation handled in UI)."""
    success, error = em.delete_expense(expense_id)
    if error:
        flash(error, "error")
    else:
        flash("Expense {} deleted successfully.".format(expense_id), "success")
    return redirect(url_for("all_expenses"))


@app.route("/api/expenses/<expense_id>")
def expense_details(expense_id):
    """JSON endpoint used by the 'Copy details' action."""
    record = em.get_expense_by_id(expense_id)
    if record is None:
        return jsonify({"error": "Expense not found"}), 404
    return jsonify({
        "expense_id": record["expense_id"],
        "title": record["title"],
        "amount": record["amount"],
        "category": record["category"],
        "date": record["date"],
        "payment_method": record["payment_method"],
        "description": record["description"],
    })


# ---------------------------------------------------------------------------
# Filter expenses
# ---------------------------------------------------------------------------

@app.route("/filter", methods=["GET", "POST"])
def filter_expenses():
    """Advanced filtering over real CSV data (all work done in Python)."""
    filters = {}
    results = None
    filtered_total = 0.0

    if request.method == "POST":
        filters = {
            "category": request.form.get("category", ""),
            "start_date": request.form.get("start_date", ""),
            "end_date": request.form.get("end_date", ""),
            "min_amount": request.form.get("min_amount", ""),
            "max_amount": request.form.get("max_amount", ""),
            "payment_method": request.form.get("payment_method", ""),
            "search": request.form.get("search", ""),
        }
        results = em.filter_expenses(filters)
        filtered_total = em.calculate_total_expenses(results)
        flash("Found {} matching expense(s).".format(len(results)), "info")

    return render_template(
        "filter_expenses.html",
        filters=filters,
        results=results,
        filtered_total=filtered_total,
        active_page="filter",
    )


# ---------------------------------------------------------------------------
# Category analysis
# ---------------------------------------------------------------------------

@app.route("/analytics")
def analytics_page():
    """Category Analysis page with pie/bar charts and summary table."""
    data = analytics.full_category_analysis()
    return render_template("analytics.html", data=data, active_page="analytics")


# ---------------------------------------------------------------------------
# Monthly reports
# ---------------------------------------------------------------------------

@app.route("/reports")
def reports():
    """Monthly report for the selected month/year (defaults to current)."""
    today = date.today()
    year = request.args.get("year", today.year)
    month = request.args.get("month", today.month)
    try:
        year, month = int(year), int(month)
        if not (1 <= month <= 12):
            raise ValueError
    except (ValueError, TypeError):
        year, month = today.year, today.month

    report = analytics.full_monthly_report(year, month)
    months = analytics.available_months()
    return render_template(
        "reports.html", report=report, months=months,
        selected_year=year, selected_month=month, active_page="reports",
    )


# ---------------------------------------------------------------------------
# Exports
# ---------------------------------------------------------------------------

@app.route("/export")
def export_all():
    """Download ALL expenses as a CSV file."""
    csv_data = em.export_expenses()
    return _csv_response(csv_data, "all_expenses_{}.csv".format(date.today().isoformat()))


@app.route("/export/month/<int:year>/<int:month>")
def export_month(year, month):
    """Download one month's expenses as a CSV file."""
    csv_data = em.export_month_csv(year, month)
    return _csv_response(csv_data, "expense_report_{:04d}_{:02d}.csv".format(year, month))


def _csv_response(csv_data, filename):
    """Helper that streams CSV text as a downloadable attachment."""
    import io
    from flask import Response

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename={}".format(filename)},
    )


# ---------------------------------------------------------------------------
# Budget settings
# ---------------------------------------------------------------------------

@app.route("/budget", methods=["POST"])
def update_budget():
    """Persist the configurable monthly budget (stored in budget.json)."""
    value = request.form.get("monthly_budget", "")
    budget, error = em.set_budget(value)
    if error:
        flash(error, "error")
    else:
        flash("Monthly budget updated to ₹{:,.2f}.".format(budget), "success")
    return redirect(request.referrer or url_for("index"))


# ---------------------------------------------------------------------------
# About
# ---------------------------------------------------------------------------

@app.route("/about")
def about():
    """About Project page describing goals, stack and CSV storage."""
    return render_template("about.html", active_page="about")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Ensure the CSV exists before the first request.
    em._ensure_csv_exists()
    app.run(debug=True, host="0.0.0.0", port=5000)
