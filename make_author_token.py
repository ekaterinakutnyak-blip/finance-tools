# -*- coding: utf-8 -*-
"""
Выписывает Екатерине собственный токен — чтобы заходить в курилку как человек,
а не по мастер-паролю.

Почему не пароль: gate.js хранит в браузере не пароль, а его отпечаток,
и этот отпечаток лежит открытым текстом в самом gate.js на сайте. Принимать
его как удостоверение личности нельзя — им воспользуется кто угодно.

Запуск:
    wget -qO /tmp/mk.py <ссылка> && python3 /tmp/mk.py

Запускать можно сколько угодно раз: если токен уже выписан, он просто покажется
снова, нового не появится.
"""

import sqlite3
import secrets
from datetime import datetime, timedelta

DB = "/opt/finance-api/db.sqlite"
USER_ID = 900001          # зарезервирован за хозяйкой сайта
YEARS = 10

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
try:
    row = con.execute(
        "SELECT token, expires_at FROM tokens WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
        (USER_ID,)).fetchone()
    if row and datetime.fromisoformat(row["expires_at"]) > datetime.utcnow():
        print("Токен уже был выписан раньше:")
        print()
        print("    " + row["token"])
        print()
        print("Действует до " + row["expires_at"][:10] + ".")
    else:
        token = "pro_" + secrets.token_hex(16)
        now = datetime.utcnow()
        con.execute(
            "INSERT INTO tokens (token, user_id, payment_id, created_at, expires_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (token, USER_ID, "author", now.isoformat(),
             (now + timedelta(days=365 * YEARS)).isoformat()))
        con.commit()
        print("Готово. Вот ваш токен:")
        print()
        print("    " + token)
        print()
        print("Действует " + str(YEARS) + " лет. Сохраните его там же, где храните пароль.")
    print("Дальше: откройте investtools.pro, введите этот токен там,")
    print("где обычно вводите пароль, и зайдите в курилку.")
finally:
    con.close()
