from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi import Path as PathParam
from fastapi import Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only

from .database import DEFAULT_DB_PATH, get_session, open_database
from .models import Recipe
from .schemas import (
    SQLITE_MAX_INTEGER,
    ErrorResponse,
    RecipeCreate,
    RecipeDetail,
    RecipeSummary,
)

router = APIRouter(prefix="/recipes", tags=["Рецепты"])
Session = Annotated[AsyncSession, Depends(get_session)]
RecipeId = Annotated[
    int, PathParam(gt=0, le=SQLITE_MAX_INTEGER, description="Идентификатор рецепта")
]


@router.get(
    "", summary="Получить список рецептов", response_description="Список рецептов"
)
async def list_recipes(session: Session) -> list[RecipeSummary]:
    """Сортировка по убыванию просмотров, затем по возрастанию времени готовки и ID.
    Если рецептов пока нет, возвращается пустой массив. Запрос не увеличивает просмотры.
    """
    query = (
        select(Recipe)
        .options(load_only(Recipe.id, Recipe.title, Recipe.cooking_time, Recipe.views))
        .order_by(Recipe.views.desc(), Recipe.cooking_time, Recipe.id)
    )
    recipes = await session.scalars(query)
    return [RecipeSummary.model_validate(recipe) for recipe in recipes]


@router.get(
    "/{recipe_id}",
    summary="Открыть рецепт",
    response_description="Карточка рецепта",
    responses={
        200: {
            "headers": {
                "Cache-Control": {
                    "description": "Карточка запрашивается заново для учёта просмотра.",
                    "schema": {"type": "string", "example": "no-store"},
                }
            },
        },
        404: {"model": ErrorResponse, "description": "Рецепт не найден"},
    },
)
async def get_recipe(
    recipe_id: RecipeId, session: Session, response: Response
) -> RecipeDetail:
    """Каждое успешное открытие карточки увеличивает счётчик просмотров на один."""
    query = (
        update(Recipe)
        .where(Recipe.id == recipe_id)
        .values(views=Recipe.views + 1)
        .returning(Recipe)
    )
    async with session.begin():
        recipe = (await session.scalars(query)).one_or_none()
        if recipe is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Рецепт не найден")
        detail = RecipeDetail.model_validate(recipe)
    response.headers["Cache-Control"] = "no-store"
    return detail


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Создать рецепт",
    response_description="Карточка созданного рецепта",
)
async def create_recipe(data: RecipeCreate, session: Session) -> RecipeDetail:
    """Сохраняет рецепт и присваивает ему ID. Начальное число просмотров равно нулю."""
    recipe = Recipe(**data.model_dump())
    async with session.begin():
        session.add(recipe)
        await session.flush()
        detail = RecipeDetail.model_validate(recipe)
    return detail


def create_app(db_path: Path = DEFAULT_DB_PATH) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with open_database(app, db_path):
            yield

    app = FastAPI(
        title="Кулинарная книга",
        description=(
            "API для создания рецептов, просмотра карточек и списка по популярности."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )
    app.include_router(router)
    return app


app = create_app()
