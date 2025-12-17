## MCP‑сервер (Anthropic Model Context Protocol) для неофициального API Кинопоиска

Полноценный MCP‑сервер на Python, совместимый с Anthropic Model Context Protocol (работает по stdio)
и обращающийся к неофициальному API Кинопоиска.
Документация по API и получению ключа:  
[`https://kinopoiskapiunofficial.tech/documentation/api/`](https://kinopoiskapiunofficial.tech/documentation/api/)

### Установка

- **Установить зависимости** (глобально или в любом удобном окружении):

```bash
pip install -r requirements.txt
```

### Настройка API‑ключа

1. Получите API‑ключ на сайте Кинопоиска (см. документацию:  
   [`https://kinopoiskapiunofficial.tech/documentation/api/`](https://kinopoiskapiunofficial.tech/documentation/api/)).
2. Создайте в корне проекта файл `.env` со строкой:

```bash
KINOPOISK_API_KEY=ВАШ_API_КЛЮЧ
```

### Запуск сервера

```bash
python mcp_server.py
```

Сервер реализует MCP‑протокол поверх stdin/stdout (использует `mcp.server.stdio`), поэтому его
нужно регистрировать как MCP‑сервер в клиенте (например, в Cursor/Claude Desktop) с командой:

```bash
python mcp_server.py
```

### Доступные MCP‑tools

- **search_movie**
  - **Назначение**: поиск фильмов по ключевому слову (русское/английское название).
  - **Схема входа (JSON Schema)**:
    - `keyword` (string, required) — текст для поиска.
    - `page` (integer, optional, default: 1) — номер страницы.

- **recommend_movies_by_theme**
  - **Назначение**: получить подборку фильмов по текстовой тематике/настроению, например:
    `"Новогодние фильмы"`, `"фильмы про космос"`, `"семейные комедии"`.
  - **Схема входа (JSON Schema)**:
    - `theme` (string, required) — описание тематики.
    - `page` (integer, optional, default: 1) — номер страницы.

- **get_movie_details**
  - **Назначение**: получить подробную информацию о фильме по его ID на Кинопоиске.
  - **Схема входа (JSON Schema)**:
    - `film_id` (integer, required) — идентификатор фильма.

Оба инструмента возвращают содержимое как текст (`TextContent` MCP) с сериализованным JSON,
который является «сырым» ответом API Кинопоиска.


