# -*- coding: utf-8 -*-
"""
Курилка — закрытый чат для подписчиков investtools.pro.

Устройство, коротко:

  Токен — это пропуск. Он живёт столько, сколько оплачено, и при каждом
  продлении выдаётся новый. Привязывать к нему имя нельзя.

  user_id — это человек. Его проставляет и бот, и оплата с сайта
  (см. _user_id_for в pay_site.py), и при продлении он сохраняется.

  Личность — это имя. Она живёт годами и может держать несколько user_id:
  человек покупал с ноутбука, потом с телефона, потом через бота — это он.
  Если цепочка user_id оборвалась, личность возвращают кодом восстановления.

  Сообщения хранят номер личности и замороженное имя на момент написания.
  Поэтому освобождение ника через три года не переписывает чужую историю.

Чего здесь нет намеренно: личных сообщений между людьми. Только общая лента,
видимая всем подписчикам. И никакого публичного чтения — вход только
по действующему или недавно истёкшему токену.

Выключается одной командой, без перезапуска службы:
    touch /opt/finance-api/CHAT_OFF      # закрыть курилку
    rm /opt/finance-api/CHAT_OFF         # открыть обратно
"""

import os
import re
import sqlite3
import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()

DB_PATH   = os.environ.get("CHAT_DB", "/opt/finance-api/db.sqlite")
OFF_FLAG  = os.environ.get("CHAT_OFF_FLAG", "/opt/finance-api/CHAT_OFF")

MAX_LEN        = 1000   # знаков в сообщении
MIN_SECONDS    = 10     # не чаще одного сообщения в 10 секунд
FEED_LIMIT     = 200    # сколько сообщений отдаём за раз
GRACE_DAYS     = 30     # сколько дней после окончания подписки оставляем чтение
NICK_MIN       = 2
NICK_MAX       = 20

# Имена, которые нельзя занимать: под ними человека приняли бы за хозяйку
# сайта или за служебный аккаунт.
RESERVED = {
    "автор", "админ", "администратор", "модератор", "系统", "system",
    "екатерина", "кутняк", "екатерина кутняк", "investtools", "support",
    "поддержка", "бот", "bot",
}
NICK_RE = re.compile(r"^[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9 _-]*$")


# ---------------------------------------------------------------- инфраструктура

def _now():
    return datetime.utcnow()


def _iso(dt):
    return dt.isoformat()


def _conn():
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=10000")
    return con


def init_chat_db():
    """Создаёт таблицы курилки. Вызывается при подключении роутера."""
    con = _conn()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS chat_personas(
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                nick          TEXT    NOT NULL,
                nick_lower    TEXT    NOT NULL UNIQUE,
                recovery_hash TEXT    NOT NULL,
                created_at    TEXT    NOT NULL,
                last_seen     TEXT,
                banned        INTEGER NOT NULL DEFAULT 0,
                is_author     INTEGER NOT NULL DEFAULT 0
            )""")
        # Один user_id принадлежит ровно одной личности: иначе один оплаченный
        # период превратился бы в несколько голосов.
        con.execute("""
            CREATE TABLE IF NOT EXISTS chat_persona_users(
                user_id    INTEGER PRIMARY KEY,
                persona_id INTEGER NOT NULL,
                linked_at  TEXT    NOT NULL
            )""")
        con.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages(
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                persona_id    INTEGER NOT NULL,
                nick_snapshot TEXT    NOT NULL,
                text          TEXT    NOT NULL,
                created_at    TEXT    NOT NULL,
                deleted       INTEGER NOT NULL DEFAULT 0
            )""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_chat_msg_id ON chat_messages(id)")
        con.commit()
    finally:
        con.close()


def _chat_is_off():
    return os.path.exists(OFF_FLAG)


def _guard_off():
    if _chat_is_off():
        raise HTTPException(status_code=503, detail="Курилка временно закрыта")


# ---------------------------------------------------------------- доступ

def _access(token):
    """
    Кто пришёл. Возвращает (user_id, can_write).

    Токен действует — пишет и читает. Токен истёк недавно — только читает:
    пусть видит, что жизнь идёт, и у него будет повод вернуться.
    Токена нет совсем — 403.
    """
    if not token or len(token) > 200:
        raise HTTPException(status_code=403, detail="Нужна подписка")
    con = _conn()
    try:
        row = con.execute(
            "SELECT user_id, expires_at FROM tokens WHERE token = ?", (token,)
        ).fetchone()
    finally:
        con.close()
    if row is None:
        raise HTTPException(status_code=403, detail="Токен не найден")
    try:
        exp = datetime.fromisoformat(row["expires_at"])
    except Exception:
        raise HTTPException(status_code=403, detail="Токен не найден")
    now = _now()
    if exp >= now:
        return int(row["user_id"]), True
    if exp + timedelta(days=GRACE_DAYS) >= now:
        return int(row["user_id"]), False
    raise HTTPException(status_code=403, detail="Срок подписки истёк")


def _persona_by_user(con, user_id):
    return con.execute("""
        SELECT p.* FROM chat_personas p
        JOIN chat_persona_users u ON u.persona_id = p.id
        WHERE u.user_id = ?""", (user_id,)).fetchone()


def _touch(con, persona_id):
    con.execute("UPDATE chat_personas SET last_seen = ? WHERE id = ?",
                (_iso(_now()), persona_id))


def _public(p):
    return {
        "nick": p["nick"],
        "since": (p["created_at"] or "")[:10],
        "is_author": bool(p["is_author"]),
    }


# ---------------------------------------------------------------- ники

def _nick_error(nick):
    # Пробелы по краям обрезаются до вызова: человек вставил имя
    # с пробелом — это не повод его отчитывать.
    if not nick or len(nick) < NICK_MIN or len(nick) > NICK_MAX:
        return "Имя должно быть от %d до %d знаков" % (NICK_MIN, NICK_MAX)
    if "  " in nick:
        return "Два пробела подряд"
    if not NICK_RE.match(nick):
        return "Только буквы, цифры, пробел, дефис и подчёркивание"
    if nick.strip().lower() in RESERVED:
        return "Это имя занять нельзя"
    return None


def _make_recovery():
    """Код вида NIK-4K2M-9XQ7. Без похожих друг на друга знаков."""
    abc = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    part = lambda: "".join(secrets.choice(abc) for _ in range(4))
    return "NIK-%s-%s" % (part(), part())


def _hash(code):
    return hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- ручки

class TokenIn(BaseModel):
    token: str = ""


class FeedIn(TokenIn):
    after: int = 0


class NickIn(TokenIn):
    nick: str = ""


class CodeIn(TokenIn):
    code: str = ""


class SendIn(TokenIn):
    text: str = ""


class IdIn(TokenIn):
    id: int = 0


# ---------------------------------------------------------- вход хозяйки

# Отпечаток мастер-пароля. Он же напечатан в gate.js на сайте — и это не секрет:
# обратно пароль из отпечатка не достать. Ручка ниже требует САМ пароль, поэтому
# тот, кто прочитал gate.js, хозяйкой войти не сможет.
AUTHOR_PASS_HASH = os.environ.get(
    "AUTHOR_PASS_HASH",
    "cadfe76d8624764d43fde9e741030aedb945ed221a928854dc4babda1c6eea89")
AUTHOR_USER_ID = 900001


class AuthorIn(BaseModel):
    password: str = ""


@router.post("/api/chat/author-login")
def chat_author_login(body: AuthorIn):
    """
    Хозяйка входит своим паролем, а браузер получает её токен.

    Зачем так. Курилка узнаёт человека по токену (см. _access). При входе
    по паролю браузер хранил отпечаток пароля, а он лежит открытым текстом
    в gate.js — принимать его как удостоверение нельзя, им воспользуется любой,
    кто открыл исходник. Здесь проверяется сам пароль, которого в открытом
    виде нигде нет, и в обмен отдаётся уже выписанный авторский токен.
    Нового токена не создаём: если его нет, пусть это будет видно.
    """
    pwd = (body.password or "").strip()
    if not pwd or len(pwd) > 200:
        raise HTTPException(status_code=403, detail="Неверный пароль")
    if hashlib.sha256(pwd.encode("utf-8")).hexdigest() != AUTHOR_PASS_HASH:
        raise HTTPException(status_code=403, detail="Неверный пароль")
    con = _conn()
    try:
        row = con.execute(
            "SELECT token, expires_at FROM tokens WHERE user_id = ?"
            " ORDER BY created_at DESC LIMIT 1", (AUTHOR_USER_ID,)).fetchone()
    finally:
        con.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Авторский токен не выписан")
    return {"token": row["token"], "expires_at": row["expires_at"]}


@router.post("/api/chat/whoami")
def chat_whoami(inp: TokenIn):
    """Кто я и что мне можно. Страница спрашивает это первой."""
    if _chat_is_off():
        return {"enabled": False}
    user_id, can_write = _access(inp.token)
    con = _conn()
    try:
        p = _persona_by_user(con, user_id)
        if p is None:
            return {"enabled": True, "persona": None, "can_write": can_write}
        if p["banned"]:
            raise HTTPException(status_code=403, detail="Доступ в курилку закрыт")
        _touch(con, p["id"])
        con.commit()
        return {"enabled": True, "persona": _public(p), "can_write": can_write}
    finally:
        con.close()


@router.post("/api/chat/register")
def chat_register(inp: NickIn):
    """Выбрать имя в первый раз. Код восстановления показывается один раз."""
    _guard_off()
    user_id, can_write = _access(inp.token)
    if not can_write:
        raise HTTPException(status_code=403, detail="Для этого нужна действующая подписка")
    nick = (inp.nick or "").strip()
    err = _nick_error(nick)
    if err:
        raise HTTPException(status_code=400, detail=err)
    code = _make_recovery()
    con = _conn()
    try:
        if _persona_by_user(con, user_id) is not None:
            raise HTTPException(status_code=400, detail="У вас уже есть имя")
        taken = con.execute("SELECT 1 FROM chat_personas WHERE nick_lower = ?",
                            (nick.lower(),)).fetchone()
        if taken:
            raise HTTPException(status_code=409, detail="Это имя уже занято")
        cur = con.execute(
            "INSERT INTO chat_personas(nick, nick_lower, recovery_hash, created_at, last_seen)"
            " VALUES(?,?,?,?,?)",
            (nick, nick.lower(), _hash(code), _iso(_now()), _iso(_now())))
        pid = cur.lastrowid
        con.execute(
            "INSERT INTO chat_persona_users(user_id, persona_id, linked_at) VALUES(?,?,?)",
            (user_id, pid, _iso(_now())))
        con.commit()
        p = con.execute("SELECT * FROM chat_personas WHERE id = ?", (pid,)).fetchone()
        return {"persona": _public(p), "recovery_code": code}
    finally:
        con.close()


@router.post("/api/chat/recover")
def chat_recover(inp: CodeIn):
    """
    Вернуть прежнее имя после смены устройства.

    Намеренно не делаем восстановление по старому токену: токен могли
    переслать или показать на скриншоте, и чужой человек забрал бы имя
    вместе с историей. Код знает только владелец.
    """
    _guard_off()
    user_id, can_write = _access(inp.token)
    if not can_write:
        raise HTTPException(status_code=403, detail="Для этого нужна действующая подписка")
    code = (inp.code or "").strip().upper()
    if len(code) < 8:
        raise HTTPException(status_code=400, detail="Код введён не полностью")
    con = _conn()
    try:
        if _persona_by_user(con, user_id) is not None:
            raise HTTPException(status_code=400, detail="К этой подписке уже привязано имя")
        p = con.execute("SELECT * FROM chat_personas WHERE recovery_hash = ?",
                        (_hash(code),)).fetchone()
        if p is None:
            raise HTTPException(status_code=404, detail="Код не подошёл")
        if p["banned"]:
            raise HTTPException(status_code=403, detail="Доступ в курилку закрыт")
        con.execute(
            "INSERT INTO chat_persona_users(user_id, persona_id, linked_at) VALUES(?,?,?)",
            (user_id, p["id"], _iso(_now())))
        _touch(con, p["id"])
        con.commit()
        return {"persona": _public(p)}
    finally:
        con.close()


@router.post("/api/chat/feed")
def chat_feed(inp: FeedIn):
    """Лента. after=0 — последние сообщения, after=N — всё, что новее N."""
    if _chat_is_off():
        return {"enabled": False, "messages": []}
    user_id, can_write = _access(inp.token)
    con = _conn()
    try:
        me = _persona_by_user(con, user_id)
        my_id = me["id"] if me else 0
        i_am_author = bool(me["is_author"]) if me else False
        if inp.after and inp.after > 0:
            rows = con.execute(
                "SELECT id, nick_snapshot, text, created_at, persona_id"
                " FROM chat_messages WHERE id > ? AND deleted = 0"
                " ORDER BY id LIMIT ?", (int(inp.after), FEED_LIMIT)).fetchall()
        else:
            rows = con.execute(
                "SELECT id, nick_snapshot, text, created_at, persona_id"
                " FROM chat_messages WHERE deleted = 0"
                " ORDER BY id DESC LIMIT ?", (FEED_LIMIT,)).fetchall()
            rows = list(reversed(rows))
        authors = set(r["persona_id"] for r in rows)
        flags = {}
        if authors:
            q = "SELECT id, is_author FROM chat_personas WHERE id IN (%s)" % \
                ",".join("?" * len(authors))
            for r in con.execute(q, tuple(authors)):
                flags[r["id"]] = bool(r["is_author"])
        return {"enabled": True, "can_write": can_write,
                "can_delete_any": i_am_author,
                "messages": [{
            "id": r["id"],
            "nick": r["nick_snapshot"],
            "text": r["text"],
            "at": r["created_at"],
            "is_author": flags.get(r["persona_id"], False),
            "mine": r["persona_id"] == my_id,
        } for r in rows]}
    finally:
        con.close()


@router.post("/api/chat/send")
def chat_send(inp: SendIn):
    _guard_off()
    user_id, can_write = _access(inp.token)
    if not can_write:
        raise HTTPException(status_code=403,
                            detail="Подписка закончилась — читать можно, писать нет")
    text = (inp.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Пустое сообщение")
    if len(text) > MAX_LEN:
        raise HTTPException(status_code=400,
                            detail="Слишком длинно: %d знаков из %d" % (len(text), MAX_LEN))
    con = _conn()
    try:
        p = _persona_by_user(con, user_id)
        if p is None:
            raise HTTPException(status_code=400, detail="Сначала выберите имя")
        if p["banned"]:
            raise HTTPException(status_code=403, detail="Доступ в курилку закрыт")
        last = con.execute(
            "SELECT created_at FROM chat_messages WHERE persona_id = ?"
            " ORDER BY id DESC LIMIT 1", (p["id"],)).fetchone()
        if last:
            try:
                prev = datetime.fromisoformat(last["created_at"])
                left = MIN_SECONDS - (_now() - prev).total_seconds()
                if left > 0:
                    raise HTTPException(status_code=429,
                                        detail="Не так быстро — подождите %d с" % (int(left) + 1))
            except HTTPException:
                raise
            except Exception:
                pass
        cur = con.execute(
            "INSERT INTO chat_messages(persona_id, nick_snapshot, text, created_at)"
            " VALUES(?,?,?,?)", (p["id"], p["nick"], text, _iso(_now())))
        _touch(con, p["id"])
        con.commit()
        return {"id": cur.lastrowid}
    finally:
        con.close()


@router.post("/api/chat/delete")
def chat_delete(inp: IdIn):
    """Своё сообщение может убрать автор сообщения, любое — хозяйка сайта."""
    _guard_off()
    user_id, _ = _access(inp.token)
    con = _conn()
    try:
        p = _persona_by_user(con, user_id)
        if p is None:
            raise HTTPException(status_code=403, detail="Нет доступа")
        m = con.execute("SELECT * FROM chat_messages WHERE id = ?", (int(inp.id),)).fetchone()
        if m is None:
            raise HTTPException(status_code=404, detail="Сообщение не найдено")
        if not p["is_author"] and m["persona_id"] != p["id"]:
            raise HTTPException(status_code=403, detail="Это чужое сообщение")
        con.execute("UPDATE chat_messages SET deleted = 1 WHERE id = ?", (int(inp.id),))
        con.commit()
        return {"ok": True}
    finally:
        con.close()


# ---------------------------------------------------------------- для консоли

def make_author(nick):
    """
    Пометить личность хозяйкой сайта:
        cd /opt/finance-api && python3 -c "import chat; chat.make_author('Екатерина')"
    """
    con = _conn()
    try:
        cur = con.execute("UPDATE chat_personas SET is_author = 1 WHERE nick_lower = ?",
                          (nick.strip().lower(),))
        con.commit()
        return "обновлено строк: %d" % cur.rowcount
    finally:
        con.close()


def ban(nick, on=True):
    """Закрыть или открыть человеку вход: chat.ban('Ник') / chat.ban('Ник', False)"""
    con = _conn()
    try:
        cur = con.execute("UPDATE chat_personas SET banned = ? WHERE nick_lower = ?",
                          (1 if on else 0, nick.strip().lower()))
        con.commit()
        return "обновлено строк: %d" % cur.rowcount
    finally:
        con.close()


def release_old_nicks(years=3):
    """
    Освободить ники тех, кто не заходил три года (решение от 11.12.2026).

    Старые сообщения при этом не должны «переехать» к новому владельцу имени,
    поэтому замораживаем в них прежнее имя с пометкой.
    """
    edge = _iso(_now() - timedelta(days=int(365.25 * years)))
    con = _conn()
    try:
        rows = con.execute(
            "SELECT id, nick FROM chat_personas"
            " WHERE banned = 0 AND COALESCE(last_seen, created_at) < ?", (edge,)).fetchall()
        for r in rows:
            con.execute("UPDATE chat_messages SET nick_snapshot = ?"
                        " WHERE persona_id = ? AND nick_snapshot NOT LIKE '%(ушёл)'",
                        (r["nick"] + " (ушёл)", r["id"]))
            con.execute("UPDATE chat_personas SET nick_lower = ? WHERE id = ?",
                        ("released:%d:%s" % (r["id"], r["nick"].lower()), r["id"]))
        con.commit()
        return "освобождено имён: %d" % len(rows)
    finally:
        con.close()


# Таблицы создаём при подключении роутера. Если здесь что-то пойдёт не так,
# упасть должна курилка, а не весь API: на нём висят оплата и доступ к PRO.
try:
    init_chat_db()
except Exception as _e:
    print("Курилка: не удалось создать таблицы:", _e)
