from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from .main import create_app

RECIPE = {
    "title": "Омлет",
    "cooking_time": 10,
    "ingredients": ["2 яйца", "50 мл молока"],
    "description": "Взбейте яйца с молоком и обжарьте смесь на сковороде.",
}


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(tmp_path / "test.db")) as test_client:
        yield test_client


def test_empty_list(client: TestClient) -> None:
    response = client.get("/recipes")
    assert response.status_code == 200
    assert response.json() == []


def test_create_open_and_count_views(client: TestClient) -> None:
    created = client.post("/recipes", json=RECIPE)
    assert created.status_code == 201
    recipe_id = created.json()["id"]
    detail = {"id": recipe_id, **RECIPE}
    assert created.json() == detail

    summary = {"id": recipe_id, "title": "Омлет", "cooking_time": 10}
    assert client.get("/recipes").json() == [{**summary, "views": 0}]

    for _ in range(2):
        response = client.get(f"/recipes/{recipe_id}")
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json() == detail

    assert client.get("/recipes").json() == [{**summary, "views": 2}]
    assert client.get("/recipes").json() == [{**summary, "views": 2}]


def test_list_order(client: TestClient) -> None:
    for title, duration in [("Суп", 30), ("Салат", 5), ("Каша", 5), ("Рагу", 40)]:
        created = client.post(
            "/recipes", json={**RECIPE, "title": title, "cooking_time": duration}
        )
        assert created.status_code == 201

    assert client.get(f"/recipes/{created.json()['id']}").status_code == 200
    titles = [recipe["title"] for recipe in client.get("/recipes").json()]
    assert titles == ["Рагу", "Салат", "Каша", "Суп"]


def test_concurrent_views_are_counted(client: TestClient) -> None:
    created = client.post("/recipes", json=RECIPE)
    assert created.status_code == 201
    path = f"/recipes/{created.json()['id']}"
    with ThreadPoolExecutor(max_workers=4) as executor:
        requests = [executor.submit(client.get, path) for _ in range(8)]
        assert [request.result().status_code for request in requests] == [200] * 8

    assert client.get("/recipes").json()[0]["views"] == 8


def test_database_persists_after_restart(tmp_path: Path) -> None:
    db_path = tmp_path / "recipes.db"
    with TestClient(create_app(db_path)) as client:
        created = client.post("/recipes", json=RECIPE)
        assert created.status_code == 201
        recipe_id = created.json()["id"]
        assert client.get(f"/recipes/{recipe_id}").status_code == 200

    with TestClient(create_app(db_path)) as client:
        assert client.get("/recipes").json() == [
            {"id": recipe_id, "title": "Омлет", "cooking_time": 10, "views": 1}
        ]


def test_missing_recipe(client: TestClient) -> None:
    response = client.get("/recipes/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Рецепт не найден"}


@pytest.mark.parametrize("recipe_id", ["0", "-1", "abc", str(2**63)])
def test_invalid_recipe_id(client: TestClient, recipe_id: str) -> None:
    assert client.get(f"/recipes/{recipe_id}").status_code == 422


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", " "),
        ("description", ""),
        ("ingredients", []),
        ("ingredients", [" "]),
        ("cooking_time", 0),
        ("cooking_time", True),
        ("cooking_time", 2**63),
        ("views", 100),
    ],
)
def test_invalid_recipe_data(client: TestClient, field: str, value: object) -> None:
    response = client.post("/recipes", json={**RECIPE, field: value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][:2] == ["body", field]
    assert client.get("/recipes").json() == []


def test_openapi_contract(client: TestClient) -> None:
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "/openapi.json" in docs.text

    response = client.get("/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    assert spec["openapi"].startswith("3.")
    paths = spec["paths"]
    list_op = paths["/recipes"]["get"]
    create_op = paths["/recipes"]["post"]
    detail_op = paths["/recipes/{recipe_id}"]["get"]
    assert set(list_op["responses"]) == {"200"}
    assert set(create_op["responses"]) == {"201", "422"}
    assert set(detail_op["responses"]) == {"200", "404", "422"}
    assert detail_op["parameters"][0]["name"] == "recipe_id"
    assert detail_op["parameters"][0]["required"]
    assert create_op["requestBody"]["required"]

    schemas = spec["components"]["schemas"]
    assert set(schemas["RecipeSummary"]["properties"]) == {
        "id",
        "title",
        "cooking_time",
        "views",
    }
    assert set(schemas["RecipeDetail"]["properties"]) == {"id", *RECIPE}
    assert set(schemas["RecipeCreate"]["required"]) == set(RECIPE)
    for name in ("RecipeSummary", "RecipeDetail", "RecipeCreate", "ErrorResponse"):
        properties = schemas[name]["properties"]
        assert all(field["description"] for field in properties.values())
