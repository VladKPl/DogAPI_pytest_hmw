from uuid import uuid4

import pytest

from app.database import get_session
from app.main import app
from tests.pydantic_schemas import (
    ErrorResponseSchema,
    ItemOutSchema,
    StatusResponseSchema,
    UserOutSchema,
    ValidationErrorResponseSchema,
)


JSON_HEADERS = {
    "Content-Type": "application/json",
    "X-Test-Header": "true",
}


def _create_user(client, username_prefix: str = "coverage") -> UserOutSchema:
    payload = {"username": f"{username_prefix}_{uuid4().hex[:8]}", "is_active": True}
    response = client.post("/users/", json=payload, headers=JSON_HEADERS)
    assert response.status_code == 200
    return UserOutSchema.model_validate(response.json())


def _create_item(client, user_id: str, title_prefix: str = "coverage_item") -> ItemOutSchema:
    payload = {
        "title": f"{title_prefix}_{uuid4().hex[:8]}",
        "description": "coverage branch test",
    }
    response = client.post(f"/users/{user_id}/items", json=payload, headers=JSON_HEADERS)
    assert response.status_code == 200
    return ItemOutSchema.model_validate(response.json())


@pytest.mark.negative
@pytest.mark.regress
@pytest.mark.parametrize(
    ("endpoint", "expected_detail"),
    [
        ("/users/{id}", "User not found"),
        ("/items/{id}", "Item not found"),
    ],
)
def test_get_by_id_not_found_returns_json_error(client, endpoint, expected_detail):
    response = client.get(endpoint.format(id=uuid4()))
    assert response.status_code == 404
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == expected_detail


@pytest.mark.negative
@pytest.mark.regress
@pytest.mark.parametrize(
    ("endpoint", "expected_detail"),
    [
        ("/users/{id}", "User not found"),
        ("/items/{id}", "Item not found"),
    ],
)
def test_delete_by_id_not_found_returns_json_error(client, endpoint, expected_detail):
    response = client.delete(endpoint.format(id=uuid4()))
    assert response.status_code == 404
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == expected_detail


@pytest.mark.negative
@pytest.mark.regress
def test_create_item_for_missing_user_returns_404(client):
    response = client.post(
        f"/users/{uuid4()}/items",
        json={"title": "should_fail", "description": "missing user"},
        headers=JSON_HEADERS,
    )
    assert response.status_code == 404
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == "User not found"


@pytest.mark.negative
@pytest.mark.regress
def test_get_user_items_for_missing_user_returns_404(client):
    response = client.get(f"/users/{uuid4()}/items")
    assert response.status_code == 404
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == "User not found"


@pytest.mark.negative
@pytest.mark.regress
def test_patch_user_not_found_returns_404(client):
    response = client.patch(
        f"/users/{uuid4()}",
        json={"username": f"missing_{uuid4().hex[:8]}"},
    )
    assert response.status_code == 404
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == "User not found"


@pytest.mark.negative
@pytest.mark.regress
def test_patch_user_duplicate_username_returns_409(client):
    user_a = _create_user(client, username_prefix="dup_a")
    user_b = _create_user(client, username_prefix="dup_b")

    response = client.patch(f"/users/{user_b.id}", json={"username": user_a.username})
    assert response.status_code == 409
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == "Username already exists"


@pytest.mark.negative
@pytest.mark.regress
def test_patch_item_not_found_returns_404(client):
    response = client.patch(
        f"/items/{uuid4()}",
        json={"title": "updated"},
    )
    assert response.status_code == 404
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == "Item not found"


@pytest.mark.negative
@pytest.mark.regress
def test_patch_item_with_user_id_none_returns_422(client):
    user = _create_user(client, username_prefix="null_uid")
    item = _create_item(client, str(user.id), title_prefix="null_uid_item")

    response = client.patch(f"/items/{item.id}", json={"user_id": None})
    assert response.status_code == 422
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == "user_id cannot be null"


@pytest.mark.negative
@pytest.mark.regress
def test_patch_item_with_missing_new_user_returns_404(client):
    user = _create_user(client, username_prefix="missing_target_user")
    item = _create_item(client, str(user.id), title_prefix="missing_target_item")

    response = client.patch(f"/items/{item.id}", json={"user_id": str(uuid4())})
    assert response.status_code == 404
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == "User not found"


@pytest.mark.negative
@pytest.mark.regress
def test_utils_check_db_returns_503_on_session_error(client):
    previous = app.dependency_overrides.get(get_session)

    class BrokenSession:
        async def exec(self, *_args, **_kwargs):
            raise RuntimeError("db unavailable")

    async def broken_session():
        yield BrokenSession()

    app.dependency_overrides[get_session] = broken_session
    try:
        response = client.get("/utils/check-db")
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_session, None)
        else:
            app.dependency_overrides[get_session] = previous

    assert response.status_code == 503
    error = ErrorResponseSchema.model_validate(response.json())
    assert error.detail == "Database unavailable"


@pytest.mark.regress
@pytest.mark.smoke
def test_delete_success_response_schema(client):
    user = _create_user(client, username_prefix="delete_schema")
    item = _create_item(client, str(user.id), title_prefix="delete_schema_item")

    delete_item_response = client.delete(f"/items/{item.id}")
    assert delete_item_response.status_code == 200
    StatusResponseSchema.model_validate(delete_item_response.json())

    delete_user_response = client.delete(f"/users/{user.id}")
    assert delete_user_response.status_code == 200
    StatusResponseSchema.model_validate(delete_user_response.json())


@pytest.mark.negative
@pytest.mark.boundary
def test_patch_item_with_too_long_description_returns_422(client):
    user = _create_user(client, username_prefix="long_desc")
    item = _create_item(client, str(user.id), title_prefix="long_desc_item")
    response = client.patch(
        f"/items/{item.id}",
        json={"description": "x" * 501},
    )
    assert response.status_code == 422
    validation = ValidationErrorResponseSchema.model_validate(response.json())
    assert any("description" in detail.loc for detail in validation.detail)
