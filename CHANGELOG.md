# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Админ-команды: `/stat`, `/top`, `/cards`, `/users`, `/help`
- API-эндпоинты: `/health`, `/bin/{prefix}`, `/country/{country}`, `/countries`, `/count`, `/search`
- Аутентификация по `X-API-Key` с `secrets.compare_digest`
- Rate limiting (`slowapi`, 60/min)
- Security headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`
- Глобальный обработчик исключений с логированием
- Read-only подключение к `bin_database.db` (`mode=ro`)
- Конфигурация через `.env` (`python-dotenv`)
- `import_bins.py` для импорта `bins.csv` в SQLite
- `README.md`, `LICENSE` (MIT), `.env.example`, `.gitignore`

### Changed
- `bot.py`: чтение конфига из `.env` вместо хардкода
- `bot.py`: `api_lookup_bin` возвращает кортеж `(status, data)`
- `api_server.py`: `Path(...)` для path-параметров, `Query(...)` для query
- `api_server.py`: `server_header=False`, `proxy_headers=True`

### Fixed
- `api_server.py`: `AssertionError: Cannot use Query for path param 'country'`
- `bot.py`: ложное предупреждение «API_KEY возможно неверный»

### Security
- Защита от SQL-инъекций (параметризованные запросы)
- Защита от timing-атак на API-ключ (`compare_digest`)
- Защита от DoS через rate limiting
- Защита от утечки внутренностей при 500
- Защита от кликджекинга и MIME-sniffing
- Секреты вынесены в `.env`, исключены из git

## [1.0.0] - 2026-12-22

### Added
- Первая рабочая версия: бот + API + импорт БД
- Проверка формата карты (16 цифр / 4×4)
- Проверка Луна
- BIN-лукап через собственный API
- Базовые админ-команды

[Unreleased]: https://github.com/ВАШ_USERNAME/bin2card_bot/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/ВАШ_USERNAME/bin2card_bot/releases/tag/v1.0.0