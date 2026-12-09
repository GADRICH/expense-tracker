def test_home_page_content_and_assets(client):
    r = client.get("/")
    html = r.data.decode()
    assert r.status_code == 200
    assert "Where did the money" in html and "Create an account" in html and "Log in" in html
    assert "home.css" in html and "home.js" in html
    assert "<script>" not in html  # strict CSP: scripts must be external files


def test_home_assets_are_served(client):
    for path in ("/static/home.css", "/static/home.js", "/static/theme.js"):
        assert client.get(path).status_code == 200