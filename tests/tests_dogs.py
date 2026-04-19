import logging
from typing import Literal

import httpx
import pytest
from pydantic import BaseModel, Field


logger = logging.getLogger(__name__)


class DogBreedsListSchema(BaseModel):
    message: dict[str, list[str]] = Field(default_factory=dict)
    status: Literal["success"] = Field(...)


def _get(url: str) -> httpx.Response:
    response = httpx.get(url, timeout=20.0, headers={"Accept": "application/json"})
    logger.info("GET %s -> %s", url, response.status_code)
    return response


@pytest.mark.dogs
@pytest.mark.dogs_positive
@pytest.mark.contract
def test_dogs_get_all_breeds_with_schema_validation(dog_api_url: str):
    response = _get(f"{dog_api_url}/breeds/list/all")
    assert response.status_code == 200

    payload = DogBreedsListSchema.model_validate(response.json())
    assert payload.status == "success"
    assert "hound" in payload.message


@pytest.mark.dogs
@pytest.mark.dogs_positive
@pytest.mark.smoke
def test_dogs_get_random_image(dog_api_url: str):
    response = _get(f"{dog_api_url}/breeds/image/random")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "success"
    assert isinstance(payload["message"], str)
    assert payload["message"].startswith("https://")


@pytest.mark.dogs
@pytest.mark.dogs_positive
@pytest.mark.regress
def test_dogs_get_hound_sub_breeds(dog_api_url: str):
    response = _get(f"{dog_api_url}/breed/hound/list")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "success"
    assert isinstance(payload["message"], list)
    assert len(payload["message"]) >= 1


@pytest.mark.dogs
@pytest.mark.dogs_positive
@pytest.mark.regress
def test_dogs_get_random_hound_image(dog_api_url: str):
    response = _get(f"{dog_api_url}/breed/hound/images/random")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "success"
    assert isinstance(payload["message"], str)
    assert payload["message"].startswith("https://")


@pytest.mark.dogs
@pytest.mark.dogs_boundary
@pytest.mark.parametrize(
    ("count_value", "expectation"),
    [
        (1, "exact"),
        (2, "exact"),
        (0, "fallback_one"),
        ("abc", "fallback_one"),
        (1000, "up_to_requested"),
    ],
)
def test_dogs_random_hound_images_boundary_and_equivalence(
    dog_api_url: str,
    count_value,
    expectation: str,
):
    response = _get(f"{dog_api_url}/breed/hound/images/random/{count_value}")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "success"
    assert isinstance(payload["message"], list)
    assert len(payload["message"]) >= 1
    assert all(isinstance(image_url, str) and image_url.startswith("https://") for image_url in payload["message"])

    if expectation == "exact":
        assert len(payload["message"]) == int(count_value)
    elif expectation == "fallback_one":
        assert len(payload["message"]) == 1
    else:
        assert len(payload["message"]) <= int(count_value)
