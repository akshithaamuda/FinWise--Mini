
import os
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session
from db import get_db_connection

load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv("FLASK_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY is missing from your .env file")


@app.route("/", methods=["GET", "POST"])
def home():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Add transaction
    if request.method == "POST" and request.form.get("form_type") == "transaction":
        cursor.execute("""
            INSERT INTO transactions
            (title, amount, category, transaction_type, transaction_date)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            request.form["title"],
            request.form["amount"],
            request.form["category"],
            request.form["transaction_type"],
            request.form["transaction_date"]
        ))
        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for("home"))

    # Set monthly budget
    if request.method == "POST" and request.form.get("form_type") == "budget":

        try:
            budget = float(request.form["budget"])
            if budget <= 0:
                raise ValueError

            session["monthly_budget"] = budget
        except ValueError:
            session["budget_error"] = "Please enter a valid budget above zero."

        cursor.close()
        conn.close()
        return redirect(url_for("home"))

    # Get transactions
    cursor.execute("""
        SELECT * FROM transactions
        ORDER BY transaction_date DESC, id DESC
    """)
    transactions = cursor.fetchall()

    # Overall income and expenses
    cursor.execute("""
        SELECT
        COALESCE(SUM(CASE WHEN transaction_type='Income'
        THEN amount ELSE 0 END), 0) AS income,
        COALESCE(SUM(CASE WHEN transaction_type='Expense'
        THEN amount ELSE 0 END), 0) AS expenses
        FROM transactions
    """)

    totals = cursor.fetchone()
    income = float(totals["income"])
    expenses = float(totals["expenses"])
    balance = income - expenses

    # Monthly expenses
    cursor.execute("""
        SELECT DATE_FORMAT(transaction_date, '%Y-%m') AS month,
        SUM(amount) AS total
        FROM transactions
        WHERE transaction_type='Expense'
        GROUP BY DATE_FORMAT(transaction_date, '%Y-%m')
        ORDER BY month
    """)
    monthly_expenses = cursor.fetchall()

    # Category expenses
    cursor.execute("""
        SELECT category, SUM(amount) AS total
        FROM transactions
        WHERE transaction_type='Expense'
        GROUP BY category
        ORDER BY total DESC
    """)
    category_expenses = cursor.fetchall()

    # Current month's expenses
    cursor.execute("""
        SELECT COALESCE(SUM(amount), 0) AS current_month_expenses
        FROM transactions
        WHERE transaction_type='Expense'
        AND YEAR(transaction_date) = YEAR(CURDATE())
        AND MONTH(transaction_date) = MONTH(CURDATE())
    """)

    current_month_expenses = float(
        cursor.fetchone()["current_month_expenses"]
    )

    cursor.close()
    conn.close()

    budget = float(session.get("monthly_budget", 5000))
    remaining = budget - current_month_expenses
    exceeded = current_month_expenses > budget

    budget_error = session.pop("budget_error", None)

    return render_template(
        "dashboard.html",
        transactions=transactions,
        income=income,
        expenses=expenses,
        balance=balance,
        monthly_expenses=monthly_expenses,
        category_expenses=category_expenses,
        budget=budget,
        current_month_expenses=current_month_expenses,
        remaining=remaining,
        exceeded=exceeded,
        budget_error=budget_error
    )


if __name__ == "__main__":
    app.run(debug=True)

