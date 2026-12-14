"""investtools.pro — журнал согласий на веб-аналитику.

Хранит только то, что нужно для доказательства факта согласия:
случайный идентификатор, время, версию текста согласия и выбор.
Ни IP-адреса, ни сведений о браузере, ни адреса страницы здесь нет —
иначе ради доказательства согласия завелась бы новая обработка данных.

Журнал только дописывается: разрешение и последующий отзыв — отдельные строки,
поэтому по нему видна вся история выбора одного посетителя.
"""

import re
import sqlite3
from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel

DB_PATH = "/opt/finance-api/db.sqlite"

router = APIRouter()


def _init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS analytics_consent (
            id      TEXT NOT NULL,
            ts      TEXT NOT NULL,
            version TEXT NOT NULL,
            value   TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_analytics_consent_id "
        "ON analytics_consent (id)"
    )
    conn.commit()
    conn.close()


_init_db()

_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_VERSION = re.compile(r"^[0-9-]{4,16}$")


class ConsentIn(BaseModel):
    id: str
    version: str
    value: str


@router.post("/api/consent")
def save_consent(data: ConsentIn):
    """Записывает выбор посетителя. Возвращает только признак успеха."""
    if not _ID.match(data.id or ""):
        return {"ok": False}
    if not _VERSION.match(data.version or ""):
        return {"ok": False}
    if data.value not in ("yes", "no"):
        return {"ok": False}

    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO analytics_consent (id, ts, version, value) VALUES (?, ?, ?, ?)",
        (data.id, ts, data.version, data.value),
    )
    conn.commit()
    conn.close()
    return {"ok": True}
