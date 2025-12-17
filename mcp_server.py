import json
import os
from typing import Any, Dict, Optional

import anyio
import requests
from dotenv import load_dotenv
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool


API_BASE_URL = "https://kinopoiskapiunofficial.tech/api"
# v2.2 используется для получения деталей фильма по ID,
# а поиск по ключевому слову доступен только в v2.1.
API_VERSION = "v2.2"
API_SEARCH_VERSION = "v2.1"
API_KEY_ENV_VAR = "KINOPOISK_API_KEY"

# Загружаем переменные окружения из .env в корне проекта (если он есть).
load_dotenv()


class KinopoiskClient:
    """Простой HTTP‑клиент для неофициального API Кинопоиска."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ValueError(
                f"API key is empty. Set environment variable {API_KEY_ENV_VAR}."
            )
        self.api_key = api_key

    @property
    def _headers(self) -> Dict[str, str]:
        return {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json",
        }

    def search_movie(self, keyword: str, page: int = 1) -> Dict[str, Any]:
        """
        Поиск фильмов по ключевому слову.

        Документация Kinopoisk API:
        https://kinopoiskapiunofficial.tech/documentation/api/
        """
        if not keyword:
            raise ValueError("keyword must be a non-empty string")

        # Для поиска по ключевому слову используем версию v2.1,
        # как требует неофициальное Kinopoisk API.
        url = f"{API_BASE_URL}/{API_SEARCH_VERSION}/films/search-by-keyword"
        params = {"keyword": keyword, "page": page}
        response = requests.get(
            url, headers=self._headers, params=params, timeout=10
        )
        response.raise_for_status()
        return response.json()

    def get_movie_details(self, film_id: int) -> Dict[str, Any]:
        """
        Получение детальной информации о фильме по ID.

        Документация Kinopoisk API:
        https://kinopoiskapiunofficial.tech/documentation/api/
        """
        if film_id is None:
            raise ValueError("film_id must not be None")

        url = f"{API_BASE_URL}/{API_VERSION}/films/{film_id}"
        response = requests.get(url, headers=self._headers, timeout=10)
        response.raise_for_status()
        return response.json()


# --- MCP server setup ---

server = Server("kinopoisk")
_client: Optional[KinopoiskClient] = None


@server.list_tools()
async def list_tools() -> list[Tool]:
    """Описания доступных MCP‑tools."""
    return [
        Tool(
            name="search_movie",
            description=(
                "Поиск фильмов на Кинопоиске по ключевому слову (русское или "
                "английское название). Возвращает «сырые» данные API."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "Ключевое слово для поиска по названию фильма.",
                    },
                    "page": {
                        "type": "integer",
                        "description": "Номер страницы (1..N). По умолчанию 1.",
                        "minimum": 1,
                        "default": 1,
                    },
                },
                "required": ["keyword"],
            },
        ),
        Tool(
            name="recommend_movies_by_theme",
            description=(
                "Подборка фильмов по текстовому описанию темы/настроения, "
                'например: "новогодние фильмы", "фильмы про космос". '
                "Под капотом использует поиск по ключевому слову."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "theme": {
                        "type": "string",
                        "description": (
                            "Текстовое описание тематики/настроения подборки, "
                            'например: "Новогодние фильмы".'
                        ),
                    },
                    "page": {
                        "type": "integer",
                        "description": "Номер страницы (1..N). По умолчанию 1.",
                        "minimum": 1,
                        "default": 1,
                    },
                },
                "required": ["theme"],
            },
        ),
        Tool(
            name="get_movie_details",
            description=(
                "Получить подробную информацию о фильме по его ID на Кинопоиске."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "film_id": {
                        "type": "integer",
                        "description": "Идентификатор фильма на Кинопоиске.",
                    },
                },
                "required": ["film_id"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Обработка вызовов MCP‑tools."""
    if _client is None:
        # Это программная ошибка конфигурации, а не ошибка пользователя.
        raise RuntimeError(
            f"Kinopoisk client is not initialized. "
            f"Make sure {API_KEY_ENV_VAR} is set and main() was executed."
        )

    try:
        if name == "search_movie":
            keyword = arguments.get("keyword")
            page_raw = arguments.get("page", 1)
            try:
                page = int(page_raw)
            except (TypeError, ValueError):
                page = 1

            result = _client.search_movie(keyword=keyword, page=page)
            return [
                TextContent(
                    type="text",
                    text=json.dumps(result, ensure_ascii=False),
                )
            ]

        if name == "recommend_movies_by_theme":
            theme = arguments.get("theme")
            page_raw = arguments.get("page", 1)
            try:
                page = int(page_raw)
            except (TypeError, ValueError):
                page = 1

            # Используем текст тематики как ключевую фразу для поиска.
            result = _client.search_movie(keyword=str(theme), page=page)
            return [
                TextContent(
                    type="text",
                    text=json.dumps(result, ensure_ascii=False),
                )
            ]

        if name == "get_movie_details":
            film_id_raw = arguments.get("film_id")
            if film_id_raw is None:
                raise ValueError("Argument 'film_id' is required.")

            try:
                film_id = int(film_id_raw)
            except (TypeError, ValueError):
                raise ValueError("Argument 'film_id' must be an integer.")  # noqa: B904

            result = _client.get_movie_details(film_id=film_id)
            return [
                TextContent(
                    type="text",
                    text=json.dumps(result, ensure_ascii=False),
                )
            ]

        raise ValueError(f"Unknown tool '{name}'")

    except requests.HTTPError as exc:
        response = exc.response
        error_payload = {
            "error": "HTTP error from Kinopoisk API",
            "status_code": response.status_code if response is not None else None,
            "body": response.text if response is not None else None,
        }
        return [
            TextContent(
                type="text",
                text=json.dumps(error_payload, ensure_ascii=False),
            )
        ]
    except Exception as exc:  # noqa: BLE001
        error_payload = {
            "error": "Internal error while processing tool call",
            "detail": str(exc),
        }
        return [
            TextContent(
                type="text",
                text=json.dumps(error_payload, ensure_ascii=False),
            )
        ]


async def main() -> None:
    """Точка входа MCP‑сервера (stdio)."""
    global _client  # noqa: PLW0603

    api_key = os.getenv(API_KEY_ENV_VAR)
    if not api_key:
        raise RuntimeError(
            "Missing Kinopoisk API key. "
            f"Set environment variable {API_KEY_ENV_VAR} with your API key "
            "from https://kinopoiskapiunofficial.tech/documentation/api/."
        )

    _client = KinopoiskClient(api_key=api_key)

    # Для текущей версии библиотеки mcp метод server.run требует объект
    # initialization_options с как минимум полями capabilities и server_name.
    # Определяем простой класс-обёртку с этими полями.

    class _InitOptions:
        def __init__(self) -> None:
            # Словарь возможностей сервера (можно расширять при необходимости)
            self.capabilities: dict[str, Any] = {}
            # Имя сервера для логирования/идентификации
            self.server_name: str = "kinopoisk-mcp"
            # Версия сервера (строка, которую ожидает библиотека)
            self.server_version: str = "1.0.0"

    initialization_options = _InitOptions()

    async with stdio_server() as (read, write):
        await server.run(read, write, initialization_options)


if __name__ == "__main__":
    anyio.run(main)

