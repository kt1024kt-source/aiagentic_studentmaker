import pytest

from models import Favorite
from services.favorites import MAX_FAVORITES, parse_favorite_form


def test_bare_domain_gets_https_and_default_name():
    values = parse_favorite_form({"url": "www.naver.com/news"})
    assert values == {"name": "naver.com", "url": "https://www.naver.com/news"}


def test_explicit_name_is_kept_and_trimmed():
    values = parse_favorite_form({"name": "  학교 포털  ", "url": "https://plato.pusan.ac.kr/"})
    assert values["name"] == "학교 포털"


@pytest.mark.parametrize("bad", ["", "javascript:alert(1)", "ftp://example.com", "https://exa mple.com", "https://a.com:port"])
def test_unsafe_or_broken_urls_are_rejected(bad):
    with pytest.raises(ValueError):
        parse_favorite_form({"url": bad})


def test_create_list_delete(client):
    res = client.post("/api/favorites", json={"name": "GitHub", "url": "github.com"})
    assert res.status_code == 201
    created = res.get_json()
    assert created["url"] == "https://github.com"

    assert [f["name"] for f in client.get("/api/favorites").get_json()] == ["GitHub"]
    assert client.delete(f"/api/favorites/{created['id']}").status_code == 204
    assert client.get("/api/favorites").get_json() == []


def test_limit_is_enforced(app, client):
    with app.app_context():
        for i in range(MAX_FAVORITES):
            from db import db
            db.session.add(Favorite(name=f"s{i}", url=f"https://s{i}.com"))
        db.session.commit()

    res = client.post("/api/favorites", json={"url": "https://extra.com"})
    assert res.status_code == 400


def test_dashboard_renders_icon_with_safe_link(client):
    client.post("/api/favorites", json={"name": "Notion", "url": "https://notion.so"})
    page = client.get("/dashboard").get_data(as_text=True)
    assert 'href="https://notion.so"' in page
    assert 'target="_blank"' in page
    assert 'rel="noopener noreferrer"' in page
    assert 'data-letter="N"' in page
