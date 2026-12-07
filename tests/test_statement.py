from datetime import date
from types import SimpleNamespace as NS

from app.main import add_months, build_statement, local_today, month_or_none
from conftest import add_expense, register

THIS = local_today().replace(day=1)
PREV = add_months(THIS, -1)
THIS_KEY, PREV_KEY = THIS.strftime("%Y-%m"), PREV.strftime("%Y-%m")


def test_statement_requires_login(client):
    r = client.get("/statement")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_empty_statement(client):
    register(client)
    html = client.get("/statement").data.decode()
    assert "Statement of spending" in html and "No expenses were recorded" in html


def test_statement_lists_expenses_and_totals(client):
    register(client)
    add_expense(client, amount="1500", note="Lunch")
    add_expense(client, amount="2500", note="Bus")
    html = client.get("/statement").data.decode()
    assert "4,000.00" in html and "Lunch" in html and "Bus" in html and "Running total" in html


def test_statement_range_includes_and_excludes_months(client):
    register(client)
    add_expense(client, note="OldNote", day=PREV.isoformat())
    add_expense(client, note="NewNote")
    both = client.get(f"/statement?start={PREV_KEY}&end={THIS_KEY}").data.decode()
    assert "OldNote" in both and "NewNote" in both
    only_now = client.get(f"/statement?start={THIS_KEY}&end={THIS_KEY}").data.decode()
    assert "NewNote" in only_now and "OldNote" not in only_now


def test_start_and_end_can_be_swapped(client):
    register(client)
    add_expense(client, note="OldNote", day=PREV.isoformat())
    html = client.get(f"/statement?start={THIS_KEY}&end={PREV_KEY}").data.decode()
    assert "OldNote" in html


def test_future_end_and_long_ranges_are_limited(client):
    register(client)
    assert "2099" not in client.get("/statement?end=2099-12").data.decode()
    assert "January 2000" not in client.get("/statement?start=2000-01").data.decode()


def test_bad_parameters_fall_back_to_defaults(client):
    register(client)
    assert client.get("/statement?start=abc&end=zzz").status_code == 200


def test_statement_shows_only_your_own_expenses(app, client):
    register(client, "alice")
    add_expense(client, note="AliceSecret")
    bob = app.test_client()
    register(bob, "bob")
    assert "AliceSecret" not in bob.get("/statement").data.decode()


def test_statement_assets_and_no_inline_scripts(client):
    register(client)
    html = client.get("/statement").data.decode()
    assert "<script>" not in html and "statement.css" in html and "data-print" in html
    for path in ("/static/statement.css", "/static/statement.js"):
        assert client.get(path).status_code == 200


def test_dashboard_links_to_statement(client):
    register(client)
    assert 'href="/statement"' in client.get("/").data.decode()


def test_build_statement_maths():
    e = lambda d, a, c="Food": NS(date=d, amount=a, category=c, note="")
    rows = [e(date(2026, 10, 3), 1000), e(date(2026, 10, 20), 500, "Rent"),
            e(date(2026, 12, 1), 2500), e(date(2026, 12, 5), 250.5, "Transport")]
    r = build_statement(rows, date(2026, 10, 1), date(2026, 12, 1), budget=2000)
    assert [m["label"] for m in r["months"]] == ["October 2026", "November 2026", "December 2026"]
    assert [len(m["lines"]) for m in r["months"]] == [2, 0, 2]
    assert r["total"] == 4250.5 and r["count"] == 4
    assert [ln["running"] for m in r["months"] for ln in m["lines"]] == [1000, 1500, 4000, 4250.5]
    assert list(r["by_cat"]) == ["Food", "Rent", "Transport"]
    assert r["largest"].amount == 2500 and [round(m["pct"]) for m in r["months"]] == [75, 0, 138]


def test_month_or_none():
    assert month_or_none("2026-12") == date(2026, 12, 1)
    assert month_or_none("2026-13") is None and month_or_none("") is None