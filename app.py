import os
import re
import sqlite3
from functools import wraps

from flask import (
    Flask,
    Response,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from auth import hash_password, verify_password
from database.db import (
    create_expense,
    create_user,
    delete_expense,
    expense_for_user,
    expense_summary_for_user,
    expenses_for_user,
    init_db,
    seed_db,
    update_expense,
    update_user_profile,
    user_by_email,
    user_by_id,
)
from charts import category_spending_charts_png, monthly_spending_bar_png
from expense_analytics import load_expenses_dataframe, monthly_spending_analysis

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to continue.", "error")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def parse_amount(raw: str):
    try:
        s = (raw or "").strip().replace(",", "")
        v = float(s)
        if v <= 0:
            return None
        return round(v, 2)
    except (TypeError, ValueError):
        return None


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("landing"))

    if request.method == "POST":
        name = request.form.get("name") or ""
        email = request.form.get("email") or ""
        password = request.form.get("password") or ""

        if len(password) < 8:
            return render_template(
                "register.html",
                error="Password must be at least 8 characters.",
            )

        if not name.strip() or not email.strip():
            return render_template(
                "register.html",
                error="Please enter your name and email.",
            )

        pw_hash = hash_password(password)
        try:
            create_user(name, email, pw_hash)
        except sqlite3.IntegrityError:
            return render_template(
                "register.html",
                error="An account with this email already exists.",
            )

        flash("Account created. You can sign in now.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("landing"))

    if request.method == "POST":
        raw_email = request.form.get("email") or ""
        password = request.form.get("password") or ""
        next_param = (request.form.get("next") or "").strip() or (
            request.args.get("next") or ""
        ).strip()

        email = raw_email.strip()
        error = None
        if not email:
            error = "Email is required."
        elif not _EMAIL_RE.match(email):
            error = "Enter a valid email address."
        elif not password:
            error = "Password is required."

        if error:
            return render_template(
                "login.html",
                error=error,
                email=raw_email,
                next_url=next_param or None,
            )

        user = user_by_email(email)
        if user is None or not verify_password(user["password_hash"], password):
            return render_template(
                "login.html",
                error="Invalid email or password.",
                email=raw_email,
                next_url=next_param or None,
            )

        session.clear()
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]

        safe_next = next_param if next_param.startswith("/") else ""
        if safe_next:
            return redirect(safe_next)
        return redirect(url_for("dashboard"))

    return render_template("login.html", next_url=request.args.get("next"))


@app.route("/dashboard")
@login_required
def dashboard():
    uid = session["user_id"]
    total, breakdown = expense_summary_for_user(uid)
    return render_template(
        "dashboard.html",
        total=total,
        breakdown=breakdown,
    )


@app.route("/charts/category-spending.png")
@login_required
def category_spending_chart():
    uid = session["user_id"]
    _total, breakdown = expense_summary_for_user(uid)
    cats = [r["category"] for r in breakdown]
    amts = [float(r["amount"]) for r in breakdown]
    png = category_spending_charts_png(cats, amts)
    return Response(png, mimetype="image/png")


@app.route("/charts/monthly-spending.png")
@login_required
def monthly_spending_chart():
    uid = session["user_id"]
    df = load_expenses_dataframe(uid)
    monthly_rows, _stats = monthly_spending_analysis(df)
    labels = [r["label"] for r in monthly_rows]
    totals = [float(r["total"]) for r in monthly_rows]
    png = monthly_spending_bar_png(labels, totals)
    return Response(png, mimetype="image/png")


@app.route("/analytics")
@login_required
def analytics():
    uid = session["user_id"]
    df = load_expenses_dataframe(uid)
    monthly_rows, stats = monthly_spending_analysis(df)
    return render_template(
        "analytics.html",
        monthly_rows=monthly_rows,
        stats=stats,
        row_count=len(df),
    )


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("landing"))


@app.route("/expenses")
@login_required
def list_expenses():
    uid = session["user_id"]
    rows = expenses_for_user(uid)
    total = sum(float(r["amount"]) for r in rows)
    return render_template(
        "expenses_list.html",
        expenses=rows,
        total=total,
    )


@app.route("/expenses/add", methods=["GET", "POST"])
@login_required
def add_expense():
    uid = session["user_id"]
    if request.method == "POST":
        amount = parse_amount(request.form.get("amount") or "")
        category = (request.form.get("category") or "").strip()
        description = request.form.get("description") or ""
        spent_at = (request.form.get("spent_at") or "").strip()

        err = None
        if amount is None:
            err = "Enter a valid amount greater than zero."
        elif not category:
            err = "Category is required."
        elif not spent_at:
            err = "Date is required."

        if err:
            return render_template(
                "expense_form.html",
                mode="add",
                expense=None,
                form_data=request.form,
                error=err,
            )

        create_expense(uid, amount, category, description, spent_at)
        flash("Expense added.", "success")
        return redirect(url_for("list_expenses"))

    return render_template("expense_form.html", mode="add", expense=None)


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_expense(id):
    uid = session["user_id"]
    exp = expense_for_user(id, uid)
    if exp is None:
        flash("Expense not found.", "error")
        return redirect(url_for("list_expenses"))

    if request.method == "POST":
        amount = parse_amount(request.form.get("amount") or "")
        category = (request.form.get("category") or "").strip()
        description = request.form.get("description") or ""
        spent_at = (request.form.get("spent_at") or "").strip()

        err = None
        if amount is None:
            err = "Enter a valid amount greater than zero."
        elif not category:
            err = "Category is required."
        elif not spent_at:
            err = "Date is required."

        if err:
            return render_template(
                "expense_form.html",
                mode="edit",
                expense=exp,
                form_data=request.form,
                error=err,
            )

        if not update_expense(id, uid, amount, category, description, spent_at):
            flash("Could not update expense.", "error")
            return redirect(url_for("list_expenses"))

        flash("Expense updated.", "success")
        return redirect(url_for("list_expenses"))

    return render_template("expense_form.html", mode="edit", expense=exp)


@app.route("/expenses/<int:id>/delete", methods=["POST"])
@login_required
def delete_expense_view(id):
    uid = session["user_id"]
    if delete_expense(id, uid):
        flash("Expense deleted.", "success")
    else:
        flash("Expense not found.", "error")
    return redirect(url_for("list_expenses"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    uid = session["user_id"]
    row = user_by_id(uid)
    if row is None:
        session.clear()
        flash("Account not found.", "error")
        return redirect(url_for("login"))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        current_pw = request.form.get("current_password") or ""
        new_pw = (request.form.get("new_password") or "").strip()
        confirm_pw = (request.form.get("confirm_password") or "").strip()

        error = None
        if not name:
            error = "Name is required."
        elif not email:
            error = "Email is required."
        elif not _EMAIL_RE.match(email):
            error = "Enter a valid email address."

        new_hash = None
        if not error:
            pw_change = bool(new_pw or confirm_pw or current_pw)
            if pw_change:
                if len(new_pw) < 8:
                    error = "New password must be at least 8 characters."
                elif new_pw != confirm_pw:
                    error = "New passwords do not match."
                elif not verify_password(row["password_hash"], current_pw):
                    error = "Current password is incorrect."
                else:
                    new_hash = hash_password(new_pw)

        if error:
            return render_template(
                "profile.html",
                error=error,
                name=name,
                email=email,
                created_at=row["created_at"],
            )

        try:
            update_user_profile(uid, name, email, new_hash)
        except sqlite3.IntegrityError:
            return render_template(
                "profile.html",
                error="That email address is already in use.",
                name=name,
                email=email,
                created_at=row["created_at"],
            )

        session["user_name"] = name.strip()
        flash("Profile updated.", "success")
        return redirect(url_for("profile"))

    return render_template(
        "profile.html",
        name=row["name"],
        email=row["email"],
        created_at=row["created_at"],
    )


init_db()
seed_db()



if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
