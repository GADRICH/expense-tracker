def test_landing_has_artwork_effects_and_no_inline_scripts(client):
    html = client.get("/").data.decode()
    assert "landing-fx.css" in html and "landing.js" in html
    assert 'class="hero-art"' in html and "data-split" in html and "data-reveal" in html
    assert "<script>" not in html           # strict CSP: scripts must be external files


def test_landing_assets_are_served(client):
    for path in ("/static/landing-fx.css", "/static/landing.js", "/static/theme.js"):
        assert client.get(path).status_code == 200