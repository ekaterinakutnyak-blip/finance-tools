# -*- coding: utf-8 -*-
"""
Прокси к ISS Московской биржи.

Зачем. 18.11.2026 биржа перешла на сертификаты НУЦ Минцифры. Браузер читателя,
у которого этих сертификатов нет, обрывает TLS-соединение ещё до запроса —
и все калькуляторы остаются без котировок, молча. На сервере сертификаты
установлены, поэтому он ходит на биржу за всех: браузер обращается только
к investtools.pro.

Побочная польза: перестают мешать блокировщики рекламы, корпоративные сети
и встроенные браузеры мессенджеров.

БЕЗОПАСНОСТЬ. Проксируем только https://iss.moex.com и только пути, начинающиеся
на /iss/. Без этой проверки эндпоинт стал бы открытым релеем: через него можно
было бы ходить куда угодно от имени сервера, включая внутреннюю сеть и localhost.
Разрешён только GET — ISS других методов и не требует.
"""

import urllib.request
import urllib.error

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

router = APIRouter()

BASE = "https://iss.moex.com"
TIMEOUT = 20
MAX_PATH = 300


@router.get("/api/moex/{path:path}")
def moex_proxy(path: str, request: Request):
    full = "/" + path.lstrip("/")

    if len(full) > MAX_PATH:
        raise HTTPException(status_code=400, detail="Слишком длинный путь")
    if not full.startswith("/iss/") or ".." in full:
        raise HTTPException(status_code=400, detail="Разрешены только пути /iss/")

    url = BASE + full
    query = str(request.url.query)
    if query:
        url += "?" + query

    req = urllib.request.Request(url, headers={"User-Agent": "investtools.pro"})

    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read()
            ctype = r.headers.get("Content-Type", "application/json")
            code = r.status
    except urllib.error.HTTPError as e:
        # Биржа ответила ошибкой — отдаём её как есть, страница разберётся сама.
        body = e.read()
        ctype = e.headers.get("Content-Type", "application/json")
        code = e.code
    except Exception:
        raise HTTPException(status_code=502, detail="Мосбиржа сейчас недоступна")

    return Response(
        content=body,
        status_code=code,
        media_type=ctype,
        headers={"Cache-Control": "public, max-age=60"},
    )
