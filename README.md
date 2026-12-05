# WWK Fast Bots

Два Telegram-бота для логистической компании **WWK Fast** (4logist CRM).

| Бот | Назначение |
|-----|------------|
| **Pezdyuk** | Клиентский: статус заказа, документы, запрос менеджеру |
| **Cerber** | Внутренний: менеджеры / логисты / админы |

## Стек

- Python 3.12 + aiogram 3
- PostgreSQL (asyncpg)
- 4logist CRM (OAuth2 + REST)
- Деплой: **Amvera** (Docker)

## Быстрый старт (локально)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# заполнить токены, CRM, DATABASE_URL

# PostgreSQL должен быть доступен
python -m pezdyuk.main
# или
python -m cerber.main
```

## Amvera

1. Создай **два** проекта (или один + два сервиса):
   - `wwkfast-pezdyuk`
   - `wwkfast-cerber`
2. Подключи PostgreSQL (Amvera Database → скопируй `DATABASE_URL`).
3. В Environment Variables добавь все ключи из `.env.example`.
4. Build: Docker / `amvera.yml`.
5. Для Cerber поменяй `CMD` на `python -m cerber.main`.

## Структура

```
wwkfast-bots/
├── pezdyuk/          # клиентский бот
├── cerber/           # внутренний бот
├── shared/           # config, CRM client, DB
├── .env.example
├── requirements.txt
├── Dockerfile
└── amvera.yml
```

## Безопасность

- Секреты **только** в env (Amvera / `.env` локально).
- В репозиторий секреты не коммитятся.
- Клиентский доступ: номер заказа + последние 4 цифры ИНН + лимит попыток.
