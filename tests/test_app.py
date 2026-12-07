from datetime import timedelta

import pytest

from app import create_app
from app.main import local_today
from conftest import BASE, add_expense, register

MONTH = local_today().strftime("%Y-%m")


def test_health(client):
    assert client.get("/health").json == {"status": "ok"}


def test_dashboard_requires_login(client):
    r = client.get("/api/expenses")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_register_login_logout(client):
    assert b"Spent in" in register(client).data
    client.post("/logout")
    assert client.get("/api/expenses").status_code == 302
    r = client.post("/login", data={"username": "ALICE", "password": "password123"}, follow_redirects=True)
    assert b"Spent in" in r.data


def test_wrong_password_rejected(client):
    register(client)
    client.post("/logout")
    r = client.post("/login", data={"username": "alice", "password": "nope"}, follow_redirects=True)
    assert b"Incorrect username or password" in r.data


@pytest.mark.parametrize("name,pw", [("ab", "password123"), ("alice", "short"), ("bad name!", "password123")])
def test_invalid_registration(client, name, pw):
    r = register(client, name, pw)
    assert b"Create your account" in r.data


def test_add_expense_and_api(client):
    register(client)
    r = add_expense(client)
    assert b"Lunch" in r.data
    items = client.get("/api/expenses").json
    assert len(items) == 1 and items[0]["category"] == "Food" and items[0]["amount"] == 1500


@pytest.mark.parametrize("amount", ["-5", "0", "abc", "nan", "inf", "99999999999"])
def test_invalid_amounts_rejected(client, amount):
    register(client)
    add_expense(client, amount=amount)
    assert client.get("/api/expenses").json == []


def test_future_dates_rejected(client):
    register(client)
    tomorrow = (local_today() + timedelta(days=1)).isoformat()
    r = add_expense(client, day=tomorrow)
    assert b"not in the future" in r.data
    assert client.get("/api/expenses").json == []


def test_past_dates_allowed(client):
    register(client)
    add_expense(client, day=(local_today() - timedelta(days=1)).isoformat())
    assert len(client.get("/api/expenses").json) == 1


def test_future_month_is_clamped(client):
    register(client)
    r = client.get("/?m=2099-01")
    assert r.status_code == 200 and b"2099" not in r.data


def test_edit_expense(client):
    register(client)
    add_expense(client)
    client.post("/save", data={"id": "1", "amount": "2000", "category": "Transport", "note": "Bus",
                               "date": local_today().isoformat()})
    item = client.get("/api/expenses").json[0]
    assert item["amount"] == 2000 and item["category"] == "Transport"


def test_users_cannot_touch_each_others_data(app, client):
    register(client, "alice")
    add_expense(client)
    bob = app.test_client()
    register(bob, "bob")
    assert bob.get("/api/expenses").json == []
    assert bob.post("/delete/1").status_code == 404
    assert bob.post("/save", data={"id": "1", "amount": "1", "category": "x",
                                   "date": local_today().isoformat()}).status_code == 404
    bob.post("/reset", data={"m": MONTH})
    assert len(client.get("/api/expenses").json) == 1


def test_delete_expense(client):
    register(client)
    add_expense(client)
    client.post("/delete/1")
    assert client.get("/api/expenses").json == []


def test_budget(client):
    register(client)
    assert b"250,000.00" in client.post("/budget", data={"budget": "250000"}, follow_redirects=True).data


def test_budget_exceeded_message_and_actions(client):
    register(client)
    client.post("/budget", data={"budget": "1000"})
    r = add_expense(client, amount="1500")
    assert b"Budget exceeded" in r.data
    assert b"Start again" in r.data and b"Review" in r.data


def test_budget_warning_before_exceeding(client):
    register(client)
    client.post("/budget", data={"budget": "1000"})
    r = add_expense(client, amount="850")
    assert b"Heads up" in r.data and b"Budget exceeded" not in r.data


def test_no_alert_under_budget(client):
    register(client)
    client.post("/budget", data={"budget": "100000"})
    r = add_expense(client, amount="500")
    assert b"Budget exceeded" not in r.data and b"Heads up" not in r.data


def test_start_again_clears_the_month(client):
    register(client)
    add_expense(client)
    add_expense(client, note="Second")
    r = client.post("/reset", data={"m": MONTH}, follow_redirects=True)
    assert b"Started again" in r.data
    assert client.get("/api/expenses").json == []


def test_greeting_shown(client):
    r = register(client, "alice")
    assert b"Alice" in r.data and (b"Good morning" in r.data or b"Good afternoon" in r.data
                                   or b"Good evening" in r.data or b"Good night" in r.data)


def test_confirmation_card_is_rendered(client):
    register(client)
    add_expense(client)
    html = client.get("/").data.decode()
    assert 'id="confirm"' in html and 'data-title="Delete this expense?"' in html


def test_csv_export_and_formula_guard(client):
    register(client)
    add_expense(client, note="=HYPERLINK(1)")
    r = client.get(f"/export.csv?m={MONTH}")
    assert r.mimetype == "text/csv" and b"'=HYPERLINK(1)" in r.data


def test_demo_data(client):
    register(client)
    client.post("/demo")
    assert len(client.get("/api/expenses").json) > 20


def test_security_headers(client):
    h = client.get("/login").headers
    assert "default-src 'self'" in h["Content-Security-Policy"]
    assert h["X-Frame-Options"] == "DENY" and h["X-Content-Type-Options"] == "nosniff"


def test_csrf_is_enforced():
    app = create_app({**BASE, "WTF_CSRF_ENABLED": True})
    r = app.test_client().post("/register", data={"username": "mallory", "password": "password123"})
    assert r.status_code == 400


def test_secret_key_required(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://"})


def test_dashboard_groups_icons_and_colours(client):
    register(client)
    add_expense(client, category="food")
    html = client.get("/").data.decode()
    assert "\U0001F35C" in html and "Today" in html and "--c:#" in html


def test_every_post_form_has_csrf_token(client):
    register(client)
    client.post("/budget", data={"budget": "1000"})
    add_expense(client, amount="1500")  # makes the "Start again" form appear
    html = client.get("/").data.decode()
    forms = html.split("<form")[1:]
    assert forms
    for f in forms:
        if 'method="post"' in f.split(">")[0]:
            assert 'name="csrf_token"' in f.split("</form>")[0]


def test_landing_page_for_visitors(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Create an account" in r.data and b"Log in" in r.data
    assert b'id="chart-data"' not in r.data  # that element only exists on the dashboard

def test_logged_in_users_see_dashboard_not_landing(client):
    register(client)
    r = client.get("/")
    assert b"Spent in" in r.data and b"Start with this month" not in r.data


def test_logout_returns_to_landing_with_message(client):
    register(client)
    r = client.post("/logout", follow_redirects=True)
    assert b"logged out" in r.data and b"Create an account" in r.data


def test_auth_pages_show_errors_inline(client):
    r = client.post("/login", data={"username": "x", "password": "y"})
    assert b'class="notice"' in r.data and b"Incorrect username or password" in r.data
    assert b'class="toasts"' not in r.data