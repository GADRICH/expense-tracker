import csv
import io
import os
import random
import zlib
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Blueprint, Response, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from .extensions import db, limiter
from .models import Expense

bp = Blueprint("main", __name__)

ALLOW_BACKDATING = True  # False = expenses can only be dated today
WARN_AT = 80             # percent of budget that triggers the amber warning

PALETTE = ["#16885F", "#E08A2E", "#3E74D6", "#C2487A", "#7B9A1E", "#7B61C9", "#1FA0B0", "#B5703A", "#D4503C", "#5B7083"]
ICONS = {"food": "\U0001F35C", "groceries": "\U0001F6D2", "transport": "\U0001F68C", "rent": "\U0001F3E0",
         "utilities": "\U0001F4A1", "entertainment": "\U0001F3AC", "health": "\U0001F48A",
         "shopping": "\U0001F6CD\uFE0F", "education": "\U0001F4DA", "travel": "\u2708\uFE0F",
         "savings": "\U0001F3E6"}


@bp.app_template_filter("naira")
def naira(v):
    return "\u20a6{:,.2f}".format(v or 0)


@bp.app_template_filter("cat_color")
def cat_color(name):
    return PALETTE[zlib.crc32((name or "").lower().encode()) % len(PALETTE)]


@bp.app_template_filter("cat_icon")
def cat_icon(name):
    return ICONS.get((name or "").lower(), "\U0001F3F7\uFE0F")


def local_now():
    try:
        tz = ZoneInfo(os.environ.get("APP_TIMEZONE", "Africa/Lagos"))
    except ZoneInfoNotFoundError:
        tz = timezone.utc
    return datetime.now(tz)


def local_today():
    return local_now().date()


def greeting():
    h = local_now().hour
    if h < 5:
        return "Good night"
    if h < 12:
        return "Good morning"
    if h < 17:
        return "Good afternoon"
    return "Good evening"


def day_label(d, today):
    if d == today:
        return "Today"
    if d == today - timedelta(days=1):
        return "Yesterday"
    return d.strftime("%a %d %b")


def parse_month(s):
    try:
        y, m = map(int, s.split("-"))
        return date(y, m, 1)
    except (ValueError, AttributeError):
        return local_today().replace(day=1)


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
    today = local_today()
    if not 0 < amount <= 1_000_000_000 or d.year < 2000 or d > today:
        return None
    if not ALLOW_BACKDATING and d != today:
        return None
    category = form.get("category", "").strip()[:50].title() or "Other"
    return amount, d, category, form.get("note", "").strip()[:200]


@bp.route("/health")
def health():
    return {"status": "ok"}


@bp.route("/")
def index():
    if not current_user.is_authenticated:
        return render_template("landing.html")
    today = local_today()
    this_month = today.replace(day=1)
    ms = min(parse_month(request.args.get("m", "")), this_month)  # no browsing the future
    me = add_months(ms, 1)
    q = request.args.get("q", "").strip()[:100]
    cat = request.args.get("cat", "")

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
    if ms == this_month:
        running = running[:today.day]  # don't draw the line into the future

    shown = [e for e in sorted(rows, key=lambda e: (e.date, e.id), reverse=True)
             if (not cat or e.category == cat)
             and (not q or q.lower() in (e.note or "").lower() or q.lower() in e.category.lower())]
    groups = []
    for e in shown:
        if not groups or groups[-1]["date"] != e.date:
            groups.append({"date": e.date, "label": day_label(e.date, today), "total": 0, "items": []})
        groups[-1]["items"].append(e)
        groups[-1]["total"] += e.amount

    budget = current_user.budget or 0
    pct_raw = total / budget * 100 if budget else 0
    state = "over" if budget and total > budget else "warn" if budget and pct_raw >= WARN_AT else ""
    return render_template(
        "index.html", groups=groups, colors=[cat_color(c) for c in by_cat], expenses=shown,
        total=total, change=change, avg=total / days, top=next(iter(by_cat), None),
        budget=budget, pct=min(pct_raw, 100), state=state, over=state == "over",
        by_cat=by_cat, categories=list(by_cat),
        trend_labels=[d.strftime("%b") for d, _ in trend], trend_values=[v for _, v in trend],
        running=running, ms=ms, prev=add_months(ms, -1).strftime("%Y-%m"),
        nxt=add_months(ms, 1).strftime("%Y-%m"), is_current=ms == this_month,
        q=q, cat=cat, today=today.isoformat(),
        min_date="" if ALLOW_BACKDATING else today.isoformat(),
        greeting=greeting(), today_label=f"{today:%A} {today.day} {today:%B}")


@bp.route("/save", methods=["POST"])
@login_required
def save():
    parsed = parse_expense(request.form)
    if not parsed:
        flash("Enter an amount above zero and a valid date (not in the future).")
        return redirect(url_for("main.index"))
    amount, d, category, note = parsed
    eid = request.form.get("id", type=int)
    e = (Expense.query.filter_by(id=eid, user_id=current_user.id).first_or_404()
         if eid else Expense(user_id=current_user.id))
    before = month_sum(d.replace(day=1))
    e.amount, e.date, e.category, e.note = amount, d, category, note
    db.session.add(e)
    db.session.commit()
    budget = current_user.budget or 0
    if budget and before <= budget < month_sum(d.replace(day=1)):
        flash(f"Budget exceeded for {d:%B}. Review your spending or start again.")
    return redirect(url_for("main.index", m=d.strftime("%Y-%m")))


@bp.route("/delete/<int:expense_id>", methods=["POST"])
@login_required
def delete(expense_id):
    e = Expense.query.filter_by(id=expense_id, user_id=current_user.id).first_or_404()
    db.session.delete(e)
    db.session.commit()
    return redirect(url_for("main.index", m=e.date.strftime("%Y-%m")))


@bp.route("/reset", methods=["POST"])
@login_required
def reset_month():
    ms = parse_month(request.form.get("m", ""))
    n = Expense.query.filter(Expense.user_id == current_user.id, Expense.date >= ms,
                             Expense.date < add_months(ms, 1)).delete(synchronize_session=False)
    db.session.commit()
    flash(f"Started again: {n} expense(s) removed from {ms:%B %Y}.")
    return redirect(url_for("main.index", m=ms.strftime("%Y-%m")))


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
    today = local_today()
    spec = {"Food": (1500, 9000, 22), "Transport": (500, 5000, 14), "Utilities": (8000, 25000, 2),
            "Entertainment": (3000, 15000, 4), "Health": (2000, 20000, 2),
            "Shopping": (5000, 40000, 4), "Rent": (120000, 120000, 1)}
    first = add_months(today.replace(day=1), -5)
    for i in range(6):
        ms = add_months(first, i)
        last = (add_months(ms, 1) - timedelta(days=1)).day
        for c, (lo, hi, n) in spec.items():
            for _ in range(n):
                d = ms.replace(day=random.randint(1, last))
                if d <= today:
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

MAX_STATEMENT_MONTHS = 24


def month_or_none(s):
    try:
        y, m = map(int, s.split("-"))
        return date(y, m, 1)
    except (ValueError, AttributeError):
        return None


def build_statement(rows, start, end, budget=0):
    """Group expenses (sorted by date) into months, with running and category totals."""
    months, index, m = [], {}, start
    while m <= end:
        sec = {"label": m.strftime("%B %Y"), "lines": [], "total": 0.0, "pct": None}
        months.append(sec)
        index[(m.year, m.month)] = sec
        m = add_months(m, 1)
    by_cat, run = {}, 0.0
    for e in rows:
        sec = index[(e.date.year, e.date.month)]
        run += e.amount
        sec["lines"].append({"e": e, "running": round(run, 2)})
        sec["total"] += e.amount
        by_cat[e.category] = by_cat.get(e.category, 0.0) + e.amount
    if budget:
        for sec in months:
            sec["pct"] = sec["total"] / budget * 100
    return {"months": months, "by_cat": dict(sorted(by_cat.items(), key=lambda kv: -kv[1])),
            "total": run, "count": len(rows), "avg": run / len(months),
            "largest": max(rows, key=lambda e: e.amount) if rows else None}


@bp.route("/statement")
@login_required
def statement():
    today = local_today()
    this_month = today.replace(day=1)
    end = min(month_or_none(request.args.get("end", "")) or this_month, this_month)
    start = month_or_none(request.args.get("start", "")) or add_months(end, -2)
    if start > end:
        start, end = end, start
    start = max(start, add_months(end, -(MAX_STATEMENT_MONTHS - 1)))
    rows = (Expense.query.filter(Expense.user_id == current_user.id, Expense.date >= start,
                                 Expense.date < add_months(end, 1))
            .order_by(Expense.date, Expense.id).all())
    budget = current_user.budget or 0
    data = build_statement(rows, start, end, budget)
    options = sorted({add_months(this_month, -i) for i in range(36)} | {start, end}, reverse=True)
    presets = [("This month", this_month, this_month), ("Last 3 months", add_months(this_month, -2), this_month),
               ("Last 6 months", add_months(this_month, -5), this_month),
               ("Year to date", date(today.year, 1, 1), this_month)]
    return render_template(
        "statement.html", **data, budget=budget,
        period=start.strftime("%B %Y") if start == end else f"{start:%B %Y} to {end:%B %Y}",
        reference=f"SP-{current_user.id:05d}-{start:%Y%m}-{end:%Y%m}",
        generated=local_now().strftime("%d %B %Y, %H:%M %Z"),
        options=[(d.strftime("%Y-%m"), d.strftime("%B %Y")) for d in options],
        presets=[(label, s.strftime("%Y-%m"), e.strftime("%Y-%m")) for label, s, e in presets],
        start_key=start.strftime("%Y-%m"), end_key=end.strftime("%Y-%m"))