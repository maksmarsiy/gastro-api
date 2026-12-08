# gastro-api

REST API для рецептов на FastAPI и SQLAlchemy. Требуются Python 3.14 и SQLite 3.35 или новее.

## Запуск

Выполните из корня репозитория в виртуальном окружении.

```bash
python -m pip install -r requirements.txt
python -m uvicorn gastro_api.main:app --reload
```

После запуска доступны [Swagger UI](http://127.0.0.1:8000/docs) и [схема OpenAPI](http://127.0.0.1:8000/openapi.json). Приложение создаёт базу `gastro_api/recipes.db` при первом запуске.

- `POST /recipes` создаёт рецепт по полям `title`, `cooking_time` (в минутах), `ingredients` и `description`.
- `GET /recipes` возвращает список рецептов по убыванию просмотров, затем по возрастанию времени приготовления и ID.
- `GET /recipes/{recipe_id}` возвращает карточку рецепта и увеличивает счётчик просмотров.

## Тесты

```bash
python -m pytest -q
```

Тесты используют временные базы SQLite и запускаются без отдельного сервера.

## Проверки качества

GitHub Actions запускает задачу `Lint and test` при каждом push в любую ветку,
а также при открытии, обновлении и повторном открытии pull request.
Локально те же проверки можно выполнить из корня проекта.

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
python -m flake8 gastro_api
python -m isort --check-only --diff gastro_api
python -m black --check gastro_api
python -m mypy gastro_api
python -m pytest -q
```

Чтобы GitHub блокировал слияние при провале проверок, после первого запуска
укажите `Lint and test` как обязательную проверку в правиле защиты ветки `main`.
[Документация GitHub о защите веток](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).
[![CI](https://github.com/maksmarsiy/gastro-api/actions/workflows/ci.yml/badge.svg)](https://github.com/maksmarsiy/gastro-api/actions/workflows/ci.yml)

