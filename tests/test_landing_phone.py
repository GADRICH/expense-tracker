def test_landing_has_phone_illustration(client):
    html = client.get("/").data.decode()
    assert "landing-phone.css" in html
    assert 'class="phone"' in html and "Made for the moment you pay" in html


def test_phone_stylesheet_is_served(client):
    assert client.get("/static/landing-phone.css").status_code == 200