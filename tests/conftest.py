import pytest

from app import create_app
from app.main import local_today

BASE = {"TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "WTF_CSRF_ENABLED": False, "RATELIMIT_ENABLED": False}


@pytest.fixture
def app():
    return create_app(BASE)


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, name="alice", password="password123"):
    return client.post("/register", data={"username": name, "password": password}, follow_redirects=True)


def add_expense(client, amount="1500", category="food", note="Lunch", day=None):
    day = day or local_today().isoformat()
    return client.post("/save", data={"amount": amount, "category": category, "note": note, "date": day},
                       follow_redirects=True)