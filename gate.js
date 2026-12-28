(function(){
  var PASS_HASH = 'cadfe76d8624764d43fde9e741030aedb945ed221a928854dc4babda1c6eea89';
  var KEY = 'pro_access_token';
  var EXPIRY_KEY = 'pro_access_expiry';
  var TYPE_KEY = 'pro_access_type';
  var CHECK_KEY = 'pro_access_lastcheck';
  var API_URL = 'https://investtools.pro/api/check';
  var AUTHOR_API = 'https://investtools.pro/api/chat/author-login';
  var RECHECK_MS = 60 * 60 * 1000; // токен перепроверяется на сервере не чаще раза в час

  function sha256(str) {
    return crypto.subtle.digest('SHA-256', new TextEncoder().encode(str)).then(function(buf) {
      return Array.from(new Uint8Array(buf)).map(function(b) { return b.toString(16).padStart(2, '0'); }).join('');
    });
  }

  function localStillValid() {
    var token = localStorage.getItem(KEY);
    var expiry = localStorage.getItem(EXPIRY_KEY);
    return !!(token && expiry && new Date(expiry) > new Date());
  }

  function clearAccess() {
    localStorage.removeItem(KEY);
    localStorage.removeItem(EXPIRY_KEY);
    localStorage.removeItem(TYPE_KEY);
    localStorage.removeItem(CHECK_KEY);
  }

  // Возвращает Promise<boolean>. Пароль — чисто локально (ключ Екатерины).
  // Токен — перепроверяется на сервере не чаще раза в час; если сервер сказал «истёк/нет» — доступ снимается.
  function checkAccess() {
    if (!localStillValid()) return Promise.resolve(false);

    var type = localStorage.getItem(TYPE_KEY);
    if (type !== 'token') {
      // парольная сессия живёт, только пока её хеш совпадает с текущим паролем;
      // после смены пароля все старые парольные входы аннулируются мгновенно
      if (localStorage.getItem(KEY) !== PASS_HASH) {
        clearAccess();
        return Promise.resolve(false);
      }
      return Promise.resolve(true);
    }

    var last = parseInt(localStorage.getItem(CHECK_KEY) || '0', 10);
    if (Date.now() - last < RECHECK_MS) {
      // недавно проверяли — пускаем без обращения к серверу
      return Promise.resolve(true);
    }

    // пора перепроверить токен на сервере
    var token = localStorage.getItem(KEY);
    return verifyToken(token).then(function(res) {
      if (res.valid) {
        localStorage.setItem(EXPIRY_KEY, res.expires_at);
        localStorage.setItem(CHECK_KEY, String(Date.now()));
        return true;
      }
      // токен истёк или отозван на сервере — снимаем доступ
      clearAccess();
      return false;
    }).catch(function() {
      // сервер недоступен — не выкидываем человека, доверяем локальному сроку
      return true;
    });
  }

  function verifyToken(token) {
    return fetch(API_URL + '?token=' + encodeURIComponent(token))
      .then(function(r) { return r.json(); })
      .catch(function() { return { valid: false }; });
  }

  function showGate() {
    document.body.style.display = 'none';
    var overlay = document.createElement('div');
    overlay.id = 'proGate';
    overlay.innerHTML =
      '<div style="font-family:DM Sans,system-ui,sans-serif;max-width:400px;margin:80px auto;padding:2rem;background:#fff;border-radius:14px;border:1px solid #E5E4DF;text-align:center">' +
      '<h2 style="font-size:1.2rem;margin-bottom:0.5rem">PRO-доступ</h2>' +
      '<p style="font-size:0.85rem;color:#6B6A65;margin-bottom:1.5rem">Введите токен или пароль</p>' +
      '<input type="text" id="proPass" placeholder="Токен или пароль" style="font-family:JetBrains Mono,monospace;font-size:0.95rem;padding:0.6rem 1rem;border:1px solid #E5E4DF;border-radius:10px;width:100%;margin-bottom:0.75rem;outline:none;text-align:center">' +
      '<br><button id="proBtn" style="font-family:DM Sans,sans-serif;font-size:0.9rem;font-weight:500;padding:0.6rem 2rem;border:none;border-radius:10px;background:#2D5A3D;color:#fff;cursor:pointer;margin-bottom:1rem">Войти</button>' +
      '<div id="proErr" style="font-size:0.78rem;color:#B44040;min-height:1.2em"></div>' +
      '<div style="margin-top:1.5rem;padding-top:1rem;border-top:1px solid #F3F2EE">' +
      '<p style="font-size:0.82rem;color:#6B6A65;margin-bottom:0.75rem">Нет доступа?</p>' +
      '<a href="/oplata.html" style="display:block;font-family:DM Sans,sans-serif;font-size:0.9rem;font-weight:600;padding:0.6rem 1rem;border-radius:10px;background:#2D5A3D;color:#fff;text-decoration:none;margin-bottom:0.5rem">Оплатить на сайте</a>' +
      '<a href="https://t.me/k_invest_channel_bot" target="_blank" rel="noopener" style="display:block;font-family:DM Sans,sans-serif;font-size:0.9rem;font-weight:500;padding:0.6rem 1rem;border-radius:10px;border:1px solid #E5E4DF;color:#2D5A3D;text-decoration:none">Оплатить через Telegram</a>' +
      '</div></div>';
    overlay.style.cssText = 'position:fixed;inset:0;background:#FAFAF8;z-index:99999;overflow-y:auto';
    document.documentElement.appendChild(overlay);
    document.getElementById('proBtn').onclick = function() { tryLogin(); };
    document.getElementById('proPass').onkeydown = function(e) { if (e.key === 'Enter') tryLogin(); };
    document.getElementById('proPass').focus();
  }

  function unlock() {
    var gate = document.getElementById('proGate');
    if (gate) gate.remove();
    document.body.style.display = '';
  }

  function tryLogin() {
    var input = document.getElementById('proPass').value.trim();
    if (!input) {
      document.getElementById('proErr').textContent = 'Введите токен или пароль';
      return;
    }
    document.getElementById('proErr').textContent = 'Проверяю...';

    // Try as password first (legacy)
    sha256(input).then(function(hash) {
      if (hash === PASS_HASH) {
        // Пароль верный. Но хранить в браузере его отпечаток нельзя:
        // отпечаток напечатан в этом же файле, и курилка по нему никого
        // не узнаёт. Меняем пароль на собственный токен — для этого отдаём
        // серверу сам пароль, которого в открытом виде нигде нет.
        fetch(AUTHOR_API, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ password: input })
        })
        .then(function(r) { return r.ok ? r.json() : null; })
        .catch(function() { return null; })
        .then(function(res) {
          if (res && res.token) {
            localStorage.setItem(KEY, res.token);
            localStorage.setItem(TYPE_KEY, 'token');
            localStorage.setItem(EXPIRY_KEY, res.expires_at);
            localStorage.setItem(CHECK_KEY, String(Date.now()));
          } else {
            // Сервер не ответил — пускаем как раньше, по отпечатку.
            // Доступ к расчётам важнее, чем курилка: без неё можно жить.
            localStorage.setItem(KEY, hash);
            localStorage.setItem(TYPE_KEY, 'password');
            var exp = new Date();
            exp.setDate(exp.getDate() + 35);
            localStorage.setItem(EXPIRY_KEY, exp.toISOString());
          }
          unlock();
        });
        return;
      }
      // Try as token via API
      // Токены, купленные подписчиками, выдаются заглавными с дефисами (ABCD-EFGH-IJKL),
      // и люди вводят их как придётся — поэтому для них приводим к верхнему регистру.
      // Авторский токен выписывается скриптом в виде pro_ и строчных шестнадцатеричных
      // знаков. Верхний регистр делал из него PRO_…, чего в базе нет: сравнение
      // в SQLite регистр учитывает, и войти таким токеном было невозможно.
      var token = /^pro_/i.test(input) ? input.toLowerCase() : input.toUpperCase();
      verifyToken(token).then(function(res) {
        if (res.valid) {
          localStorage.setItem(KEY, token);
          localStorage.setItem(TYPE_KEY, 'token');
          localStorage.setItem(EXPIRY_KEY, res.expires_at);
          localStorage.setItem(CHECK_KEY, String(Date.now()));
          unlock();
        } else {
          document.getElementById('proErr').textContent = res.reason === 'expired' ? 'Срок действия истёк' : 'Неверный токен или пароль';
          document.getElementById('proPass').value = '';
          document.getElementById('proPass').focus();
        }
      });
    });
  }

  function hideBody() {
    if (document.body) {
      document.body.style.display = 'none';
    } else {
      document.addEventListener('DOMContentLoaded', function(){ document.body.style.display = 'none'; });
    }
  }

  function revealBody() {
    if (document.body) document.body.style.display = '';
    else document.addEventListener('DOMContentLoaded', function(){ document.body.style.display = ''; });
  }

  function boot() {
    hideBody(); // прячем контент сразу, пока идёт проверка — чтобы PRO не мелькнул
    checkAccess().then(function(ok) {
      if (ok) { revealBody(); return; }
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', showGate);
      } else {
        showGate();
      }
    });
  }

  boot();
})();
