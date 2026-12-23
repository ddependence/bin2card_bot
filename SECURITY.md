# Security Policy

## Supported Versions

| Version | Supported          |
|---------|--------------------|
| 1.x     | :white_check_mark: |

## Reporting a Vulnerability

Если вы обнаружили уязвимость в BIN2Card Bot, пожалуйста, **не создавайте публичный issue**.

Вместо этого:

1. Напишите на email: **your.email@example.com** (замените на свой)
2. Или создайте [private security advisory](https://github.com/ВАШ_USERNAME/bin2card_bot/security/advisories/new) на GitHub
3. Опишите:
   - Версию проекта
   - Шаги для воспроизведения
   - Ожидаемое и фактическое поведение
   - Возможное влияние

Я постараюсь ответить в течение **48 часов** и выпустить патч в течение **7 дней** (в зависимости от серьёзности).

## Security Measures

- API защищён `X-API-Key`
- Rate limiting (60 запросов/минуту)
- SQL-инъекции исключены (параметризованные запросы)
- База BIN открывается в read-only режиме
- Секреты хранятся в `.env` (не коммитятся)
- Security headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`
- Версия сервера скрыта (`server_header=False`)

## Known Issues

- Rate limiting in-memory (сбрасывается при перезапуске)
- Нет шифрования `bot_database.db`
- Нет мониторинга доступности API

## Acknowledgments

Спасибо всем, кто ответственно сообщает об уязвимостях.