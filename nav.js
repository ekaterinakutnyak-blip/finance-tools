/* investtools.pro — единая верхняя навигация. */
(function () {
  try {
    if (document.querySelector('#site-nav, .nav')) return;
    var css =
      '#site-nav{position:sticky;top:0;z-index:9999;display:flex;align-items:center;justify-content:space-between;' +
      'gap:10px;flex-wrap:wrap;background:#FFFFFF;border-bottom:1px solid #E5E4DF;' +
      'padding:8px 16px;font-family:"DM Sans",system-ui,-apple-system,sans-serif;' +
      'box-shadow:0 1px 3px rgba(0,0,0,0.03)}' +
      '#site-nav a{text-decoration:none;font-size:0.82rem;color:#6B6A65;transition:color .15s}' +
      '#site-nav a:hover{color:#2D5A3D}' +
      '#site-nav .sn-home{font-weight:600;color:#2D5A3D}' +
      '#site-nav .sn-links{display:flex;gap:16px;flex-wrap:wrap}' +
      '@media(max-width:480px){#site-nav{padding:7px 12px;gap:6px}#site-nav a{font-size:0.78rem}#site-nav .sn-links{gap:12px}}';
    var style = document.createElement('style');
    style.textContent = css;
    document.head.appendChild(style);
    var bar = document.createElement('nav');
    bar.id = 'site-nav';
    bar.innerHTML =
      '<a class="sn-home" href="/">← На главную</a>' +
      '<span class="sn-links">' +
      '<a href="/index.html">Калькуляторы</a>' +
      '<a href="/articles.html">Статьи</a>' +
      '<a href="/novosti.html">Новости</a>' +
      '</span>';
    document.body.insertBefore(bar, document.body.firstChild);
  } catch (e) {}
})();

/* investtools.pro — трекинг воронки (Яндекс.Метрика 109013741). Не влияет на навигацию. */
(function () {
  try {
    var YM = 109013741;
    document.addEventListener('click', function (ev) {
      try {
        var a = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
        if (!a) return;
        var href = a.getAttribute('href') || '';
        if (typeof window.ym !== 'function') return;
        if (!window.__analyticsAllowed) return;
        var goal = null;
        if (href.indexOf('t.me/k_invest_channel_bot') !== -1) goal = 'buy_click';
        else if (href.indexOf('oplata.html') !== -1) goal = 'pay_page';
        else if (href.indexOf('#pricing') !== -1) goal = 'pro_pricing';
        else if (href.indexOf('#free') !== -1) goal = 'free_tools';
        else if (href.indexOf('/pro/') !== -1) goal = 'pro_tool';
        if (goal) window.ym(YM, 'reachGoal', goal);
      } catch (e) {}
    }, true);
  } catch (e) {}
})();

/* investtools.pro — согласие на веб-аналитику (Яндекс.Метрика 109013741).
   Счётчик на страницах нейтрализован на уровне nginx: адрес tag.js подменяется
   на пустой /ym-off.js. Настоящий счётчик подключает только этот файл и только
   после того, как посетитель нажал «Разрешить аналитику». Отказ и отсутствие
   выбора равнозначны: аналитика не работает, сайт и оплата работают как обычно.
   Выбор запоминается и меняется ссылкой «Настройки аналитики» внизу страницы. */
(function () {
  var KEY = 'analytics_consent';
  var VER = '2026-12-14';
  var YM = 109013741;

  function read() {
    try { return JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { return null; }
  }
  function write(value) {
    try {
      localStorage.setItem(KEY, JSON.stringify({
        value: value, version: VER, time: new Date().toISOString()
      }));
    } catch (e) {}
  }
  var IDKEY = 'analytics_consent_id';
  function consentId() {
    var v = null;
    try { v = localStorage.getItem(IDKEY); } catch (e) {}
    if (v && /^[A-Za-z0-9_-]{8,64}$/.test(v)) return v;
    v = '';
    try {
      var a = new Uint8Array(16);
      window.crypto.getRandomValues(a);
      for (var i = 0; i < a.length; i++) v += ('0' + a[i].toString(16)).slice(-2);
    } catch (e) {
      v = String(Date.now()) + Math.random().toString(36).slice(2, 10);
    }
    try { localStorage.setItem(IDKEY, v); } catch (e) {}
    return v;
  }
  function logChoice(value) {
    try {
      fetch('/api/consent', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: consentId(), version: VER, value: value }),
        keepalive: true
      })['catch'](function () {});
    } catch (e) {}
  }

  function dropYmCookies() {
    try {
      document.cookie.split(';').forEach(function (c) {
        var name = c.split('=')[0].trim();
        if (name.indexOf('_ym') !== 0) return;
        var past = '=; expires=Thu, 01 Jan 1970 00:00:01 GMT; path=/';
        document.cookie = name + past;
        document.cookie = name + past + '; domain=' + location.hostname;
        document.cookie = name + past + '; domain=.' + location.hostname;
      });
    } catch (e) {}
  }

  function startMetrika() {
    if (window.__ymStarted) return;
    window.__ymStarted = true;
    window.__analyticsAllowed = true;
    if (typeof window.ym !== 'function') {
      window.ym = function () { (window.ym.a = window.ym.a || []).push(arguments); };
      window.ym.l = 1 * new Date();
      window.ym(YM, 'init', {
        ssr: true, webvisor: true, clickmap: true,
        ecommerce: 'dataLayer', accurateTrackBounce: true, trackLinks: true
      });
    }
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://mc.yandex.ru/metrika/tag.js?id=' + YM;
    document.head.appendChild(s);
  }

  function addStyle() {
    if (document.getElementById('ac-style')) return;
    var st = document.createElement('style');
    st.id = 'ac-style';
    st.textContent =
      '#analytics-consent{position:fixed;left:0;right:0;bottom:0;z-index:10000;' +
      'display:flex;align-items:center;justify-content:center;gap:14px;flex-wrap:wrap;' +
      'background:#FFFFFF;border-top:1px solid #E5E4DF;box-shadow:0 -1px 6px rgba(0,0,0,.05);' +
      'padding:12px 16px;font-family:"DM Sans",system-ui,-apple-system,sans-serif;' +
      'font-size:0.8rem;color:#6B6A65;line-height:1.45}' +
      '#analytics-consent span{max-width:62ch}' +
      '#analytics-consent a{color:#2D5A3D;text-decoration:underline}' +
      '#analytics-consent .ac-btns{display:flex;gap:8px;flex:0 0 auto}' +
      '#analytics-consent button{font-family:inherit;font-size:0.8rem;font-weight:600;' +
      'border-radius:8px;padding:8px 18px;cursor:pointer;border:1px solid #2D5A3D}' +
      '#analytics-consent .ac-yes{color:#fff;background:#2D5A3D}' +
      '#analytics-consent .ac-no{color:#2D5A3D;background:#fff}' +
      '#analytics-consent button:hover{filter:brightness(1.06)}' +
      '@media(max-width:560px){#analytics-consent{gap:10px;padding:11px 12px;' +
      'font-size:0.76rem;text-align:center}#analytics-consent .ac-btns{width:100%;' +
      'justify-content:center}}';
    document.head.appendChild(st);
  }

  function showBanner() {
    try {
      if (document.getElementById('analytics-consent')) return;
      addStyle();
      var box = document.createElement('div');
      box.id = 'analytics-consent';
      box.setAttribute('role', 'dialog');
      box.setAttribute('aria-label', 'Согласие на веб-аналитику');
      box.innerHTML =
        '<span>С вашего согласия мы используем Яндекс.Метрику для анализа посещаемости сайта. ' +
        'Сервис обрабатывает файлы cookie, IP-адрес, сведения об устройстве и действиях на сайте. ' +
        'Подробнее — в <a href="/soglasie-analitika.html">согласии на обработку данных</a> и ' +
        '<a href="/personal-data.html">политике</a>. Без согласия сайт работает полностью.</span>' +
        '<span class="ac-btns">' +
        '<button type="button" class="ac-yes">Разрешить аналитику</button>' +
        '<button type="button" class="ac-no">Без аналитики</button></span>';
      box.querySelector('.ac-yes').onclick = function () {
        write('yes'); logChoice('yes'); box.remove(); startMetrika();
      };
      box.querySelector('.ac-no').onclick = function () {
        var had = window.__ymStarted;
        write('no'); logChoice('no'); dropYmCookies(); box.remove();
        if (had) location.reload();
      };
      document.body.appendChild(box);
    } catch (e) {}
  }

  window.analyticsSettings = showBanner;

  var saved = read();
  if (saved && saved.value === 'yes' && saved.version === VER) {
    startMetrika();
  } else if (saved && saved.value === 'no' && saved.version === VER) {
    /* отказ: ничего не запускаем */
  } else {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', showBanner);
    } else {
      showBanner();
    }
  }
})();
/* investtools.pro — строка с правовыми документами внизу каждой страницы. */
(function () {
  function build() {
    try {
      if (document.getElementById('site-legal')) return;
      var css =
        '#site-legal{margin:28px 0 0;padding:12px 16px 16px;border-top:1px solid #E5E4DF;' +
        'text-align:center;font-family:"DM Sans",system-ui,-apple-system,sans-serif;' +
        'font-size:0.74rem;color:#8a8883;line-height:1.5}' +
        '#site-legal a{color:#8a8883;text-decoration:none;border-bottom:1px solid #E5E4DF}' +
        '#site-legal a:hover{color:#2D5A3D}';
      var st = document.createElement('style');
      st.textContent = css;
      document.head.appendChild(st);
      var box = document.createElement('div');
      box.id = 'site-legal';
      box.innerHTML =
        'ИП Кутняк Екатерина Георгиевна · ИНН 503211905008 · ' +
        '<a href="/oferta.html">Оферта</a> · ' +
        '<a href="/personal-data.html">Обработка данных</a>' +
        ' · <a href="#" id="ac-open">Настройки аналитики</a>';
      var open = box.querySelector('#ac-open');
      if (open) open.onclick = function (ev) {
        ev.preventDefault();
        if (typeof window.analyticsSettings === 'function') window.analyticsSettings();
      };
      document.body.appendChild(box);
    } catch (e) {}
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', build);
  } else {
    build();
  }
})();

/* ===== Снег: сезонное украшение, 1 декабря — 15 января ===== */
(function () {
  try {
    var now = new Date(), m = now.getMonth(), d = now.getDate();
    var season = (m === 11) || (m === 0 && d <= 15);
    if (!season) return;
    if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    try { if (localStorage.getItem('snow') === 'off') return; } catch (e) {}

    function start() {
      var cv = document.createElement('canvas');
      cv.setAttribute('aria-hidden', 'true');
      cv.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;' +
        'pointer-events:none;z-index:9998';
      document.body.appendChild(cv);

      var ctx = cv.getContext('2d'), flakes = [], w = 0, h = 0, dpr = 1, raf = 0, last = 0;
      // Сайт светлый, поэтому снежинки не белые, а холодного серо-голубого тона —
      // иначе они сливаются с фоном #FAFAF8.
      var SNOW = '#8FA8C0';

      function resize() {
        dpr = Math.min(window.devicePixelRatio || 1, 2);
        w = cv.clientWidth; h = cv.clientHeight;
        cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        var want = Math.round(Math.min(90, Math.max(25, w / 14)));
        while (flakes.length < want) flakes.push(make(true));
        flakes.length = want;
      }

      function make(anywhere) {
        return {
          x: Math.random() * w,
          y: anywhere ? Math.random() * h : -10,
          r: 1.2 + Math.random() * 2.6,        // радиус снежинки
          vy: 14 + Math.random() * 34,         // падение, пикселей в секунду
          drift: 10 + Math.random() * 22,      // размах покачивания
          ph: Math.random() * Math.PI * 2,     // фаза покачивания
          sp: 0.4 + Math.random() * 0.7        // скорость покачивания
        };
      }

      function frame(t) {
        var dt = last ? Math.min((t - last) / 1000, 0.05) : 0.016;
        last = t;
        ctx.clearRect(0, 0, w, h);
        ctx.fillStyle = SNOW;
        for (var i = 0; i < flakes.length; i++) {
          var f = flakes[i];
          f.y += f.vy * dt;
          f.ph += f.sp * dt;
          var x = f.x + Math.sin(f.ph) * f.drift;
          if (f.y - f.r > h) { flakes[i] = make(false); continue; }
          ctx.globalAlpha = 0.22 + f.r / 12;
          ctx.beginPath();
          ctx.arc(x, f.y, f.r, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.globalAlpha = 1;
        raf = requestAnimationFrame(frame);
      }

      function play() { if (!raf) { last = 0; raf = requestAnimationFrame(frame); } }
      function stop() { if (raf) { cancelAnimationFrame(raf); raf = 0; } }

      resize();
      window.addEventListener('resize', resize);
      document.addEventListener('visibilitychange', function () {
        document.hidden ? stop() : play();      // в фоновой вкладке не тратим батарею
      });
      play();
    }

    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', start);
    } else { start(); }
  } catch (e) {}
})();
