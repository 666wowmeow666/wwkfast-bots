# Восстановление оригинальных ботов

`config.py`, `run_both.py`, `requirements.txt` уже на GitHub.

Оригиналы **pezdyuk** и **cerber** слишком большие для push через API — залей вручную.

## Что положить

1. `pezdyuk/main.py` — содержимое твоего `pezdyuk__5_fixed.py`
2. `cerber/main.py` — содержимое твоего `cerber-2.py`

В **начало** каждого файла (перед `import config`) вставь:

```python
import sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
```

В **cerber** замени:
```python
import groq
from groq import AsyncGroq
```
на:
```python
try:
    import groq
    from groq import AsyncGroq
except ImportError:
    groq = None
    AsyncGroq = None
```

## Как залить

```bash
git clone https://github.com/666wowmeow666/wwkfast-bots.git
cd wwkfast-bots
# вставь файлы
git add pezdyuk/main.py cerber/main.py
git commit -m "restore original bots"
git push
```

Или через Amvera:
```bash
git remote add amvera git@git.waw0.amvera.ru:666wowmeow666/wwkfast-bots
git push amvera main
```

## Env (уже должны быть)

- PEZDYUK_BOT_TOKEN, CERBER_BOT_TOKEN
- CRM_BASE_URL, CRM_CLIENT_ID, CRM_CLIENT_SECRET, CRM_USERNAME, CRM_PASSWORD
- ADMIN_IDS=8923921523
- MANAGER_IDS (опционально, иначе = ADMIN_IDS)
- DATA_DIR=/data (для sqlite)

PostgreSQL (DATABASE_URL) для этих оригиналов **не обязателен** — они на SQLite.

После деплоя: `/start` в Pezdyuk — полное меню и рабочий поиск заказа.
