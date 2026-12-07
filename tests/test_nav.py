def test_nav_stylesheet_is_linked_and_served(client):
    assert "landing-nav.css" in client.get("/").data.decode()
    assert client.get("/static/landing-nav.css").status_code == 200