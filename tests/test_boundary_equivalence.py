from uuid import uuid4

import pytest

from tests.pydantic_schemas import (
    ItemOutSchema,
    MethodNotAllowedResponseSchema,
    UserOutSchema,
    UsersOutSchema,
    ValidationErrorResponseSchema,
)


JSON_HEADERS = {
    "Content-Type": "application/json",
    "X-Test-Header": "true",
}


def _text_with_length(length: int) -> str:
    chars = []
    seed = uuid4().hex
    while len(chars) < length:
        chars.extend(seed)
        seed = uuid4().hex
    return "".join(chars)[:length]


def _create_user(client) -> UserOutSchema:
    payload = {"username": f"eq_{uuid4().hex[:10]}", "is_active": True}
    response = client.post("/users/", json=payload, headers=JSON_HEADERS)
    assert response.status_code == 200
    return UserOutSchema.model_validate(response.json())


def _assert_validation_field(response_json: dict, field_name: str) -> None:
    error = ValidationErrorResponseSchema.model_validate(response_json)
    assert any(field_name in detail.loc for detail in error.detail)


@pytest.mark.negative
@pytest.mark.boundary
def test_post_users_without_body_returns_422_with_json(client):
    response = client.post("/users/", headers=JSON_HEADERS)
    assert response.status_code == 422
    ValidationErrorResponseSchema.model_validate(response.json())


@pytest.mark.negative
@pytest.mark.boundary
def test_post_users_without_required_field_returns_422_with_json(client):
    response = client.post("/users/", json={"is_active": True}, headers=JSON_HEADERS)
    assert response.status_code == 422
    _assert_validation_field(response.json(), "username")


@pytest.mark.negative
@pytest.mark.boundary
def test_post_users_with_empty_payload_returns_422_with_json(client):
    response = client.post("/users/", json={}, headers=JSON_HEADERS)
    assert response.status_code == 422
    _assert_validation_field(response.json(), "username")


@pytest.mark.negative
@pytest.mark.boundary
@pytest.mark.parametrize(
    "username",
    [
        "",
        _text_with_length(65),
        None,
        {"bad": "type"},
    ],
)
def test_post_users_with_invalid_equivalence_classes_returns_422(client, username):
    response = client.post(
        "/users/",
        json={"username": username, "is_active": True},
        headers=JSON_HEADERS,
    )
    assert response.status_code == 422
    _assert_validation_field(response.json(), "username")


@pytest.mark.boundary
@pytest.mark.regress
@pytest.mark.parametrize("title_length", [1, 128])
def test_post_items_with_valid_boundary_titles(client, title_length):
    user = _create_user(client)
    response = client.post(
        f"/users/{user.id}/items",
        json={
            "title": _text_with_length(title_length),
            "description": "boundary title",
        },
        headers=JSON_HEADERS,
    )
    assert response.status_code == 200
    item = ItemOutSchema.model_validate(response.json())
    assert len(item.title) == title_length


@pytest.mark.negative
@pytest.mark.boundary
@pytest.mark.parametrize(
    ("payload", "field_name"),
    [
        ({"title": ""}, "title"),
        ({"title": _text_with_length(129)}, "title"),
        ({"title": "valid", "description": _text_with_length(501)}, "description"),
    ],
)
def test_post_items_with_invalid_boundary_values_returns_422(client, payload, field_name):
    user = _create_user(client)
    response = client.post(
        f"/users/{user.id}/items",
        json=payload,
        headers=JSON_HEADERS,
    )
    assert response.status_code == 422
    _assert_validation_field(response.json(), field_name)


@pytest.mark.negative
@pytest.mark.boundary
def test_post_items_with_empty_payload_returns_422_with_json(client):
    user = _create_user(client)
    response = client.post(
        f"/users/{user.id}/items",
        json={},
        headers=JSON_HEADERS,
    )
    assert response.status_code == 422
    _assert_validation_field(response.json(), "title")


@pytest.mark.negative
@pytest.mark.regress
def test_non_existing_method_returns_405_with_json(client):
    response = client.put(
        "/users/",
        json={"username": f"put_{uuid4().hex[:8]}"},
        headers=JSON_HEADERS,
    )
    assert response.status_code == 405
    MethodNotAllowedResponseSchema.model_validate(response.json())


@pytest.mark.boundary
@pytest.mark.regress
@pytest.mark.parametrize(
    ("params", "expected_status"),
    [
        ({"limit": 1, "offset": 0}, 200),
        ({"limit": 100, "offset": 0}, 200),
        ({"limit": 0, "offset": 0}, 422),
        ({"limit": 101, "offset": 0}, 422),
        ({"limit": 20, "offset": -1}, 422),
    ],
)
def test_users_list_limit_offset_equivalence_classes(client, params, expected_status):
    response = client.get("/users/", params=params)
    assert response.status_code == expected_status
    if expected_status == 200:
        UsersOutSchema.model_validate(response.json())
    else:
        ValidationErrorResponseSchema.model_validate(response.json())
