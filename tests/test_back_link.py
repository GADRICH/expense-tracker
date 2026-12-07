import pytest


@pytest.mark.parametrize("page", ["/login", "/register"])
def test_sign_in_pages_link_back_to_landing(client, page):
    html = client.get(page).data.decode()
    assert "Back to home" in html
    assert 'href="/"' in html