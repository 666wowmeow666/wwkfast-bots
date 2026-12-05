# WWK Fast Bots

Два Telegram-бота для **WWK Fast** + CRM **4logist**.

| Бот | Назначение |
|-----|------------|
| **Pezdyuk** | Клиент: статус, документы, ИНН-проверка, подписки, сообщение менеджеру |
| **Cerber** | Внутренний: менеджеры / логисты / админы |

**Репо:** https://github.com/666wowmeow666/wwkfast-bots

## Стек
- Python 3.12 + aiogram 3
- PostgreSQL (asyncpg)
- 4logist CRM (OAuth2)
- Amvera (Docker)

## Amvera — переменные окружения

Создай **два** приложения (или два сервиса), оба из этого репо.

### Общие (оба бота)
```
CRM_BASE_URL=https://wwkfast.4logist.com
CRM_CLIENT_ID=<из сообщения>
CRM_CLIENT_SECRET=<из сообщения>
CRM_USERNAME=wwkfast@gmail.com
CRM_PASSWORD=<из сообщения>
DATABASE_URL=<строка из Amvera PostgreSQL>
ADMIN_IDS=8923921523
ENVIRONMENT=production
LOG_LEVEL=INFO
TZ=Europe/Warsaw
```

### Только Pezdyuk
```
PEZDYUK_BOT_TOKEN=<токен>
```
**Run command:** `python -m pezdyuk.main`

### Только Cerber
```
CERBER_BOT_TOKEN=<токен>
```
**Run command:** `python -m cerber.main`

> Секреты **не** клади в Git. Только в Amvera → Environment.

## Локально
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # заполни
python -m pezdyuk.main
```

## Что уже работает (Pezdyuk)
- `/start`, `/help`, `/status <номер>`, `/docs <номер>`
- Ввод номера заказа → запрос последних 4 цифр ИНН/УНП
- Проверка ИНН против клиента в 4logist
- Карточка статуса (груз, вес, маршрут, статус)
- Подписка / отписка
- «Написать менеджеру» → сообщение админам
- `/ping` (только ADMIN_IDS) — health CRM + PostgreSQL

## Дальше
- Скачивание документов
- Поллер статусов → пуши клиентам
- Полный Cerber (карточки, этапы, назначение)
- Мост менеджер → клиент (запрос документа)
