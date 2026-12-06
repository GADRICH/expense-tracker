import csv
import io
import random
from datetime import date, timedelta

from flask import Blueprint, Response, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from .extensions import db, limiter
from .models import Expense

bp = Blueprint("main", __name__)


@bp.app_template_filter("naira")
def naira(v):
    return "\u20a6{:,.2f}".format(v or 0)


def parse_month(s):
    try:
        y, m = map(int, s.split("-"))
        return date(y, m, 1)
    except (ValueError, AttributeError):
        return date.today().replace(day=1)


def add_months(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, 1)


def month_sum(start):
    return db.session.query(func.coalesce(func.sum(Expense.amount), 0)).filter(
        Expense.user_id == current_user.id, Expense.date >= start,
        Expense.date < add_months(start, 1)).scalar()


def parse_expense(form):
    try:
        amount = round(float(form["amount"]), 2)
        d = date.fromisoformat(form["date"])
    except (KeyError, ValueError):
        return None
    if not 0 < amount <= 1_000_000_000 or d.year < 2000 or d > date.today() + timedelta(days=366):
        return None
    category = form.get("category", "").strip()[:50].title() or "Other"
    return amount, d, category, form.get("note", "").strip()[:200]


@bp.route("/health")
def health():
    return {"status": "ok"}


@bp.route("/")
@login_required
def index():
    ms = parse_month(request.args.get("m", ""))
    me = add_months(ms, 1)
    q = request.args.get("q", "").strip()[:100]
    cat = request.args.get("cat", "")
    today = date.today()

    rows = Expense.query.filter(Expense.user_id == current_user.id,
                                Expense.date >= ms, Expense.date < me).all()
    total = sum(e.amount for e in rows)
    prev_total = month_sum(add_months(ms, -1))
    change = (total - prev_total) / prev_total * 100 if prev_total else None
    days = max((min(today, me - timedelta(days=1)) - ms).days + 1, 1)

    by_cat = {}
    for e in rows:
        by_cat[e.category] = by_cat.get(e.category, 0) + e.amount
    by_cat = dict(sorted(by_cat.items(), key=lambda kv: -kv[1]))

    trend = [(add_months(ms, -i), month_sum(add_months(ms, -i))) for i in range(5, -1, -1)]
    daily = [0.0] * (me - ms).days
    for e in rows:
        daily[e.date.day - 1] += e.amount
    running, run = [], 0
    for v in daily:
        run += v
        running.append(round(run, 2))

    shown = [e for e in sorted(rows, key=lambda e: (e.date, e.id), reverse=True)
             if (not cat or e.category == cat)
             and (not q or q.lower() in (e.note or "").lower() or q.lower() in e.category.lower())]
    budget = current_user.budget or 0
    return render_template(
        "index.html", expenses=shown, total=total, change=change, avg=total / days,
        top=next(iter(by_cat), None), budget=budget,
        pct=min(total / budget * 100, 100) if budget else 0, over=budget and total > budget,
        by_cat=by_cat, categories=list(by_cat),
        trend_labels=[d.strftime("%b") for d, _ in trend], trend_values=[v for _, v in trend],
        running=running, ms=ms, prev=add_months(ms, -1).strftime("%Y-%m"),
        nxt=add_months(ms, 1).strftime("%Y-%m"), is_current=ms == today.replace(day=1),
        q=q, cat=cat, today=today.isoformat())


@bp.route("/save", methods=["POST"])
@login_required
def save():
    parsed = parse_expense(request.form)
    if not parsed:
        flash("Enter an amount above zero and a valid date.")
        return redirect(url_for("main.index"))
    eid = request.form.get("id", type=int)
    e = (Expense.query.filter_by(id=eid, user_id=current_user.id).first_or_404()
         if eid else Expense(user_id=current_user.id))
    e.amount, e.date, e.category, e.note = parsed
    db.session.add(e)
    db.session.commit()
    return redirect(url_for("main.index", m=e.date.strftime("%Y-%m")))


@bp.route("/delete/<int:expense_id>", methods=["POST"])
@login_required
def delete(expense_id):
    e = Expense.query.filter_by(id=expense_id, user_id=current_user.id).first_or_404()
    db.session.delete(e)
    db.session.commit()
    return redirect(url_for("main.index", m=e.date.strftime("%Y-%m")))


@bp.route("/budget", methods=["POST"])
@login_required
def set_budget():
    try:
        value = float(request.form["budget"])
        if not 0 <= value <= 1_000_000_000:
            raise ValueError
        current_user.budget = value
        db.session.commit()
    except (ValueError, KeyError):
        flash("Enter a valid budget amount.")
    return redirect(url_for("main.index"))


@bp.route("/demo", methods=["POST"])
@login_required
@limiter.limit("5 per hour")
def demo():
    spec = {"Food": (1500, 9000, 22), "Transport": (500, 5000, 14), "Utilities": (8000, 25000, 2),
            "Entertainment": (3000, 15000, 4), "Health": (2000, 20000, 2),
            "Shopping": (5000, 40000, 4), "Rent": (120000, 120000, 1)}
    first = add_months(date.today().replace(day=1), -5)
    for i in range(6):
        ms = add_months(first, i)
        last = (add_months(ms, 1) - timedelta(days=1)).day
        for c, (lo, hi, n) in spec.items():
            for _ in range(n):
                d = ms.replace(day=random.randint(1, last))
                if d <= date.today():
                    db.session.add(Expense(user_id=current_user.id, category=c, date=d,
                                           amount=round(random.uniform(lo, hi), -2), note=""))
    if not current_user.budget:
        current_user.budget = 350000
    db.session.commit()
    flash("Sample data loaded.")
    return redirect(url_for("main.index"))


@bp.route("/export.csv")
@login_required
def export():
    ms = parse_month(request.args.get("m", ""))
    rows = Expense.query.filter(Expense.user_id == current_user.id, Expense.date >= ms,
                                Expense.date < add_months(ms, 1)).order_by(Expense.date).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["date", "category", "note", "amount"])
    for e in rows:
        # prefix cells that spreadsheets could run as formulas
        note = "'" + e.note if e.note and e.note[0] in "=+-@" else e.note
        w.writerow([e.date, e.category, note, e.amount])
    return Response(buf.getvalue(), mimetype="text/csv", headers={
        "Content-Disposition": f"attachment; filename=expenses-{ms:%Y-%m}.csv"})


@bp.route("/api/expenses")
@login_required
def api_expenses():
    items = Expense.query.filter_by(user_id=current_user.id).order_by(Expense.date.desc()).all()
    return jsonify([e.to_dict() for e in items])
