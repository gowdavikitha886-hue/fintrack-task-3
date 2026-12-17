# 💰 Personal Expense Tracker with CSV

A complete, fully functional web-based personal finance dashboard built with **Python + Flask**.
Every expense is stored permanently in a plain **`expenses.csv`** file using Python's built-in
`csv` module — **no SQL database is used anywhere**.

The project combines the simplicity of Python scripting and CSV file handling with a premium,
modern financial-management interface (glassmorphism, dark navy + purple gradients, animated
statistics, interactive Chart.js graphs, toasts and a responsive layout).

---

## 📌 Project Objectives

1. Help users **record, manage, filter and analyse** daily expenses.
2. Demonstrate core Python concepts: CSV file I/O, functions, loops, dictionaries, lists,
   exception handling, date operations and aggregation with `collections`.
3. Store all data persistently in a single human-readable CSV file.
4. Provide a professional UI suitable for a college mini-project demonstration.

---

## ✨ Main Features

| Feature | Description |
|---|---|
| **Dashboard** | Total, today's, monthly spend, transaction count, top category, animated counters, trend + pie charts, recent transactions, budget progress bar and spending alerts. |
| **Add Expense** | Validated form with title, amount, category, date, payment method and description. Saves to `expenses.csv` instantly. |
| **All Expenses** | Responsive ledger with search by title/category, sorting by date/amount/title, edit, delete (with confirmation) and copy-details actions. |
| **Filter Expenses** | Filter by category, date range, min/max amount, payment method and keyword — all computed in Python over real CSV data. Shows count, total and average. |
| **Category Analysis** | Spending per category, transaction count, average, highest/lowest category, percentage share, pie + bar charts and summary table. |
| **Monthly Reports** | Select month & year; view monthly total, transaction count, average daily spend, highest spending day, daily chart, 6-month comparison and downloadable CSV report. |
| **Budget Settings** | Configurable monthly budget stored in `budget.json`, with a progress bar and alerts at 80% / over-budget. |
| **Exports** | Download all expenses or just one month as CSV. |
| **UI/UX** | Dark/light mode, glassmorphism cards, smooth animations, toast notifications, empty-state illustrations and responsive navigation for desktop/tablet/mobile. |

---

## 🛠 Technologies Used

**Backend**
- Python 3.8+
- Flask (routes, templates, flash messages)
- Built-in modules: `csv`, `datetime`, `os`, `json`, `collections`, `io`

**Frontend**
- HTML5, CSS3, Vanilla JavaScript
- Chart.js 4 (interactive charts)
- Lucide icons

**Storage**
- `expenses.csv` — primary and only expense store
- `budget.json` — budget setting only

---

## 🧠 Python Concepts Demonstrated

- Variables and data types (`str`, `float`, `dict`, `list`, `bool`)
- Functions with parameters and return values
- Conditional statements (`if / elif / else`)
- `for` loops (reading rows, aggregation) and a `while` loop (unique ID generation)
- Lists and dictionaries (including `defaultdict` and `Counter`)
- File reading and writing with `open()` and the `csv` module
- Exception handling (`try / except`) for invalid and corrupt data
- Date and time operations (`datetime.strptime`, `date.today()`)
- Data filtering and aggregation
- Modular code split across `app.py`, `expense_manager.py` and `analytics.py`

---

## 📁 CSV Storage Explanation

`expenses.csv` contains exactly these columns:

```csv
expense_id,title,amount,category,date,payment_method,description
```

Data-access rules implemented in `expense_manager.py`:

- `csv.writer` creates the file and header automatically if it is missing.
- `csv.DictReader` reads every record into a dictionary; invalid rows are skipped.
- `csv.DictWriter` rewrites the file after edits/deletes (via a temporary file + atomic replace
  so a crash never corrupts the data).
- New expenses are appended, preserving all existing records.
- IDs are generated sequentially (`EXP0001`, `EXP0002`, …) with a `while` loop that guarantees
  uniqueness even after deletions.
- Every write is preceded by strict validation: empty fields, non-positive amounts, invalid
  dates, invalid categories/payment methods and invalid IDs are all rejected.

### Sample CSV data

```csv
expense_id,title,amount,category,date,payment_method,description
EXP0001,Weekly Groceries,2450.00,Food,2026-12-02,UPI,Fruits vegetables and daily essentials
EXP0002,Monthly Bus Pass,1200.00,Transportation,2026-12-03,Cash,Local travel pass
EXP0003,Internet Bill,899.00,Bills and Utilities,2026-12-05,Debit Card,Home broadband
EXP0010,College Canteen,180.00,Food,2026-12-17,Cash,Lunch
```

The bundled `expenses.csv` ships with sample records across a few months so all charts and
statistics are populated on first run. Delete the rows (keep the header) to start fresh — the
application handles an empty CSV gracefully.

---

## 📂 Project Structure

```
personal-expense-tracker/
│
├── app.py                  # Flask routes and controllers
├── expense_manager.py      # All 9 required CSV functions + validation + budget
├── analytics.py            # Category & monthly aggregation helpers
├── requirements.txt        # Python dependencies
├── expenses.csv            # Persistent expense records (primary storage)
├── budget.json             # Monthly budget setting
│
├── templates/
│   ├── base.html           # Shared layout, sidebar, topbar, toasts
│   ├── index.html          # Dashboard
│   ├── add_expense.html    # Add / Edit expense form
│   ├── expenses.html       # All expenses ledger
│   ├── filter_expenses.html# Advanced filters
│   ├── analytics.html      # Category analysis
│   ├── reports.html        # Monthly reports
│   └── about.html          # About project
│
├── static/
│   ├── css/
│   │   └── style.css       # Premium theme (light/dark, glassmorphism, responsive)
│   ├── js/
│   │   └── script.js       # Theme, sidebar, charts, counters, toasts, copy action
│   └── images/             # Reserved for future custom images/icons
│
└── README.md               # This documentation
```

---

## 🚀 Installation & Running

### 1. Navigate to the project folder

```powershell
cd "personal-expense-tracker"
```

### 2. Create and activate a virtual environment (recommended)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

> If PowerShell blocks the script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Run the application

```powershell
python app.py
```

### 5. Open in your browser

```
http://127.0.0.1:5000
```

The app starts in debug mode. `expenses.csv` and `budget.json` are created automatically if
they are missing, and all records persist between restarts.

---

## 📸 Screenshots Section

> Screenshots can be added here after running the application.

1. **Dashboard** — summary cards, budget bar, trend chart, pie chart and recent transactions.
2. **Add Expense** — validated form with category and payment-method dropdowns.
3. **All Expenses** — searchable, sortable ledger with edit/delete/copy actions.
4. **Filter Expenses** — advanced multi-criteria filtering with result totals.
5. **Category Analysis** — pie and bar charts with a detailed summary table.
6. **Monthly Reports** — month selector, daily/comparison charts and CSV download.

---

## ✅ Notes

- Charts, CDN fonts and icons require an internet connection on first load.
- JavaScript is used **only** for UI behaviour and chart rendering; every calculation, filter,
  validation and CSV operation is performed by Python on the server.
- The application handles empty CSV files, missing files, and invalid records without crashing.
