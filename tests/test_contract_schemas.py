from uuid import uuid4

import pytest

from tests.pydantic_schemas import (
    ErrorResponseSchema,
    ItemOutSchema,
    ItemsOutSchema,
    MethodNotAllowedResponseSchema,
    StatusResponseSchema,
    UserOutSchema,
    UsersOutSchema,
    ValidationErrorResponseSchema,
)


JSON_HEADERS = {
    "Content-Type": "application/json",
    "X-Test-Header": "true",
}


def _unique(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


@pytest.mark.contract
@pytest.mark.regress
def test_contract_validate_success_responses_with_pydantic(client):
    health = client.get("/utils/check-db")
    assert health.status_code == 200
    StatusResponseSchema.model_validate(health.json())

    user_a_payload = {"username": _unique("contract_user"), "is_active": True}
    user_a_resp = client.post("/users/", json=user_a_payload, headers=JSON_HEADERS)
    assert user_a_resp.status_code == 200
    user_a = UserOutSchema.model_validate(user_a_resp.json())

    user_b_payload = {"username": _unique("contract_user"), "is_active": True}
    user_b_resp = client.post("/users/", json=user_b_payload, headers=JSON_HEADERS)
    assert user_b_resp.status_code == 200
    user_b = UserOutSchema.model_validate(user_b_resp.json())

    users_resp = client.get("/users/", params={"q": "contract_user", "limit": 20, "offset": 0})
    assert users_resp.status_code == 200
    users = UsersOutSchema.model_validate(users_resp.json())
    assert users.count >= 2

    user_by_id_resp = client.get(f"/users/{user_a.id}")
    assert user_by_id_resp.status_code == 200
    UserOutSchema.model_validate(user_by_id_resp.json())

    item_payload = {"title": _unique("contract_item"), "description": "contract check"}
    item_resp = client.post(
        f"/users/{user_a.id}/items",
        json=item_payload,
        headers=JSON_HEADERS,
    )
    assert item_resp.status_code == 200
    item = ItemOutSchema.model_validate(item_resp.json())

    user_items_resp = client.get(f"/users/{user_a.id}/items", params={"limit": 20, "offset": 0})
    assert user_items_resp.status_code == 200
    user_items = ItemsOutSchema.model_validate(user_items_resp.json())
    assert user_items.count >= 1

    all_items_resp = client.get("/items/", params={"limit": 20, "offset": 0})
    assert all_items_resp.status_code == 200
    all_items = ItemsOutSchema.model_validate(all_items_resp.json())
    assert all_items.count >= 1

    item_by_id_resp = client.get(f"/items/{item.id}")
    assert item_by_id_resp.status_code == 200
    ItemOutSchema.model_validate(item_by_id_resp.json())

    patch_user_resp = client.patch(
        f"/users/{user_a.id}",
        json={"username": _unique("contract_patch"), "is_active": False},
    )
    assert patch_user_resp.status_code == 200
    patched_user = UserOutSchema.model_validate(patch_user_resp.json())
    assert patched_user.is_active is False

    patch_item_resp = client.patch(
        f"/items/{item.id}",
        json={
            "title": _unique("contract_item_patch"),
            "description": "patched",
            "user_id": str(user_b.id),
        },
    )
    assert patch_item_resp.status_code == 200
    patched_item = ItemOutSchema.model_validate(patch_item_resp.json())
    assert patched_item.user_id == user_b.id

    delete_item_resp = client.delete(f"/items/{item.id}")
    assert delete_item_resp.status_code == 200
    StatusResponseSchema.model_validate(delete_item_resp.json())

    delete_user_a_resp = client.delete(f"/users/{user_a.id}")
    assert delete_user_a_resp.status_code == 200
    StatusResponseSchema.model_validate(delete_user_a_resp.json())

    delete_user_b_resp = client.delete(f"/users/{user_b.id}")
    assert delete_user_b_resp.status_code == 200
    StatusResponseSchema.model_validate(delete_user_b_resp.json())


@pytest.mark.contract
@pytest.mark.smoke
def test_contract_validate_error_responses_with_pydantic(client):
    missing_user_resp = client.get(f"/users/{uuid4()}")
    assert missing_user_resp.status_code == 404
    ErrorResponseSchema.model_validate(missing_user_resp.json())

    invalid_user_resp = client.post("/users/", json={}, headers=JSON_HEADERS)
    assert invalid_user_resp.status_code == 422
    validation_error = ValidationErrorResponseSchema.model_validate(invalid_user_resp.json())
    assert any("username" in detail.loc for detail in validation_error.detail)

    wrong_method_resp = client.put("/users/", json={"username": _unique("x")})
    assert wrong_method_resp.status_code == 405
    MethodNotAllowedResponseSchema.model_validate(wrong_method_resp.json())
