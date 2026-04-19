import logging
from uuid import uuid4

import pytest


logger = logging.getLogger(__name__)
JSON_HEADERS = {
    "Content-Type": "application/json",
    "X-Test-Header": "true",
}


def _unique(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


def _create_user(client, username: str | None = None, is_active: bool = True) -> dict:
    payload = {
        "username": username or _unique("user"),
        "is_active": is_active,
    }
    response = client.post("/users/", json=payload, headers=JSON_HEADERS)
    assert response.status_code == 200
    return response.json()


def _create_item(client, user_id: str, title: str | None = None) -> dict:
    payload = {
        "title": title or _unique("item"),
        "description": "created in tests",
    }
    response = client.post(
        f"/users/{user_id}/items",
        json=payload,
        headers=JSON_HEADERS,
    )
    assert response.status_code == 200
    return response.json()


@pytest.fixture(scope="function")
def seed_entities(client) -> dict:
    owner_user = _create_user(client, username=_unique("owner"))
    second_user = _create_user(client, username=_unique("second"))
    item = _create_item(client, user_id=owner_user["id"], title=_unique("notebook"))
    return {
        "owner_user": owner_user,
        "second_user": second_user,
        "item": item,
    }


@pytest.mark.happy
@pytest.mark.regress
def test_happy_path_all_endpoints(client):
    health_response = client.get("/utils/check-db")
    assert health_response.status_code == 200
    assert health_response.json()["status"] == "OK"

    user_a = _create_user(client, username=_unique("happy_user_a"))
    user_b = _create_user(client, username=_unique("happy_user_b"))

    list_users_response = client.get(
        "/users/",
        params={"q": "happy_user", "is_active": True, "limit": 20, "offset": 0},
    )
    assert list_users_response.status_code == 200
    users_payload = list_users_response.json()
    assert users_payload["count"] >= 2
    assert isinstance(users_payload["data"], list)

    get_user_response = client.get(f"/users/{user_a['id']}")
    assert get_user_response.status_code == 200
    assert get_user_response.json()["id"] == user_a["id"]

    item = _create_item(client, user_id=user_a["id"], title="notebook_happy")

    get_user_items_response = client.get(
        f"/users/{user_a['id']}/items",
        params={"q": "notebook", "limit": 20, "offset": 0},
    )
    assert get_user_items_response.status_code == 200
    assert get_user_items_response.json()["count"] >= 1

    list_items_response = client.get(
        "/items/",
        params={"q": "notebook", "limit": 20, "offset": 0},
    )
    assert list_items_response.status_code == 200
    assert list_items_response.json()["count"] >= 1

    get_item_response = client.get(f"/items/{item['id']}")
    assert get_item_response.status_code == 200
    assert get_item_response.json()["id"] == item["id"]

    patch_user_response = client.patch(
        f"/users/{user_a['id']}",
        json={"username": _unique("happy_updated"), "is_active": False},
    )
    assert patch_user_response.status_code == 200
    assert patch_user_response.json()["is_active"] is False

    patch_item_response = client.patch(
        f"/items/{item['id']}",
        json={
            "title": "notebook_happy_updated",
            "description": "updated in happy path",
            "user_id": user_b["id"],
        },
    )
    assert patch_item_response.status_code == 200
    assert patch_item_response.json()["title"] == "notebook_happy_updated"
    assert patch_item_response.json()["user_id"] == user_b["id"]

    delete_item_response = client.delete(f"/items/{item['id']}")
    assert delete_item_response.status_code == 200
    assert delete_item_response.json()["status"] == "deleted"

    delete_user_a_response = client.delete(f"/users/{user_a['id']}")
    assert delete_user_a_response.status_code == 200
    assert delete_user_a_response.json()["status"] == "deleted"

    delete_user_b_response = client.delete(f"/users/{user_b['id']}")
    assert delete_user_b_response.status_code == 200
    assert delete_user_b_response.json()["status"] == "deleted"

    logger.info("Happy-path scenario passed for all endpoints")


@pytest.mark.smoke
@pytest.mark.parametrize(
    ("endpoint", "expected_field"),
    [
        ("/users/", "username"),
        ("/items/", "title"),
    ],
)
def test_list_endpoints_positive_with_parametrize(client, seed_entities, endpoint, expected_field):
    response = client.get(endpoint, params={"limit": 20, "offset": 0})
    assert response.status_code == 200

    payload = response.json()
    assert "data" in payload
    assert "count" in payload
    assert payload["count"] >= 1
    assert isinstance(payload["data"], list)
    assert expected_field in payload["data"][0]


@pytest.mark.regress
@pytest.mark.parametrize(
    ("endpoint_template", "entity_key", "expected_field"),
    [
        ("/users/{entity_id}", "owner_user", "username"),
        ("/items/{entity_id}", "item", "title"),
    ],
)
def test_get_by_id_endpoints_positive_with_parametrize(
    client,
    seed_entities,
    endpoint_template,
    entity_key,
    expected_field,
):
    entity = seed_entities[entity_key]
    endpoint = endpoint_template.format(entity_id=entity["id"])

    response = client.get(endpoint)
    assert response.status_code == 200
    assert expected_field in response.json()
