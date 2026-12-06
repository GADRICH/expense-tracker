import pytest

from app import create_app
from conftest import BASE, add_expense, register


def test_health(client):
    assert client.get("/health").json == {"status": "ok"}


def test_dashboard_requires_login(client):
    r = client.get("/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_register_login_logout(client):
    assert b"Spent in" in register(client).data
    client.post("/logout")
    assert client.get("/").status_code == 302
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


def test_edit_expense(client):
    register(client)
    add_expense(client)
    client.post("/save", data={"id": "1", "amount": "2000", "category": "Transport",
                               "note": "Bus", "date": "2026-12-02"})
    item = client.get("/api/expenses").json[0]
    assert item["amount"] == 2000 and item["category"] == "Transport"


def test_users_cannot_touch_each_others_data(app, client):
    register(client, "alice")
    add_expense(client)
    bob = app.test_client()
    register(bob, "bob")
    assert bob.get("/api/expenses").json == []
    assert bob.post("/delete/1").status_code == 404
    assert bob.post("/save", data={"id": "1", "amount": "1", "category": "x", "date": "2026-12-01"}).status_code == 404
    assert len(client.get("/api/expenses").json) == 1


def test_delete_expense(client):
    register(client)
    add_expense(client)
    client.post("/delete/1")
    assert client.get("/api/expenses").json == []


def test_budget(client):
    register(client)
    assert b"250,000.00" in client.post("/budget", data={"budget": "250000"}, follow_redirects=True).data


def test_csv_export_and_formula_guard(client):
    register(client)
    add_expense(client, note="=HYPERLINK(1)")
    r = client.get("/export.csv?m=2026-12")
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

def test_every_post_form_has_csrf_token(client):
    register(client)
    client.post("/demo")
    html = client.get("/").data.decode()
    forms = html.split("<form")[1:]
    assert forms
    for f in forms:
        if 'method="post"' in f.split(">")[0]:
            assert 'name="csrf_token"' in f.split("</form>")[0]

def test_every_post_form_has_csrf_token(client):
    register(client)
    client.post("/demo")
    html = client.get("/").data.decode()
    forms = html.split("<form")[1:]
    assert forms
    for f in forms:
        if 'method="post"' in f.split(">")[0]:
            assert 'name="csrf_token"' in f.split("</form>")[0]