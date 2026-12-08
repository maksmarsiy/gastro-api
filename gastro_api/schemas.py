from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SQLITE_MAX_INTEGER = 2**63 - 1
NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class RecipeBasics(BaseModel):
    title: NonEmptyText = Field(description="Название рецепта", examples=["Омлет"])
    cooking_time: int = Field(
        gt=0,
        le=SQLITE_MAX_INTEGER,
        strict=True,
        description="Время приготовления в минутах",
        examples=[10],
    )


class RecipeSummary(RecipeBasics):
    """Рецепт в списке."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор для открытия карточки", examples=[1])
    views: int = Field(ge=0, description="Число открытий карточки", examples=[0])


class RecipeCreate(RecipeBasics):
    """Данные для создания рецепта."""

    model_config = ConfigDict(extra="forbid")

    ingredients: list[NonEmptyText] = Field(
        min_length=1,
        description="Список ингредиентов. Количество можно указать в каждой строке.",
        examples=[["2 яйца", "50 мл молока"]],
    )
    description: NonEmptyText = Field(
        description="Инструкция по приготовлению",
        examples=["Взбейте яйца с молоком и обжарьте смесь на сковороде."],
    )


class RecipeDetail(RecipeCreate):
    """Карточка рецепта."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор рецепта", examples=[1])


class ErrorResponse(BaseModel):
    """Сообщение об ошибке запроса."""

    detail: str = Field(description="Причина ошибки", examples=["Рецепт не найден"])
