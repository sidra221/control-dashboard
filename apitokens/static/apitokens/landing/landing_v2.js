/* PEPLO landing — حركات خفيفة (تحسين تدريجي: الصفحة كاملة بدون JS، وبدون حركة مع prefers-reduced-motion). */
(function () {
  "use strict";
  var root = document.documentElement;
  var reduce = root.classList.contains("rm");
  if (reduce) { Array.prototype.forEach.call(document.querySelectorAll(".hero-waves animate, .cta-waves animate"), function (a) { a.parentNode.removeChild(a); }); }
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
  var supportsIO = "IntersectionObserver" in window;

  function once(els, cb, opts) {
    if (!supportsIO) { els.forEach(function (e) { cb(e); }); return; }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { io.unobserve(en.target); cb(en.target); }
      });
    }, opts || { threshold: 0.18, rootMargin: "0px 0px -6% 0px" });
    els.forEach(function (e) { io.observe(e); });
  }

  /* ---------- قسم المحادثة: تصغير تلقائي على الشاشات المتوسطة حتى ما ينقص أو يطلع برا الصفحة ---------- */
  var stage = $(".stage");
  function fitStage() {
    if (!stage) return;
    var wrap = stage.parentElement;
    var cs = getComputedStyle(wrap);
    var avail = wrap.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    var scale = window.innerWidth > 1100 ? Math.min(1, avail / 840) : 1;
    stage.style.zoom = scale < 0.999 ? scale.toFixed(3) : "";
  }
  fitStage();
  window.addEventListener("resize", fitStage);

  /* ---------- شريط التقدّم + حالة الـ nav ---------- */
  var nav = $(".nav");
  var bar = $(".progress");
  var ticking = false;
  function onScroll() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(function () {
      var y = window.scrollY || 0;
      var max = root.scrollHeight - window.innerHeight;
      if (nav) nav.classList.toggle("is-scrolled", y > 8);
      if (bar && max > 0) bar.style.transform = "scaleX(" + Math.min(1, y / max).toFixed(4) + ")";
      ticking = false;
    });
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* ---------- الرابط النشط بالـ nav ---------- */
  if (supportsIO) {
    var links = {};
    $$(".nav-links a").forEach(function (a) { links[a.getAttribute("href").slice(1)] = a; });
    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        var a = links[en.target.id];
        if (a && en.isIntersecting) {
          Object.keys(links).forEach(function (k) { links[k].classList.remove("is-active"); });
          a.classList.add("is-active");
        }
      });
    }, { rootMargin: "-45% 0px -50% 0px" });
    Object.keys(links).forEach(function (id) { var s = document.getElementById(id); if (s) spy.observe(s); });
  }

  /* ---------- مقارنة قبل/بعد: تشتغل دائماً، والجولة التلقائية بس بدون reduced-motion ---------- */
  $$("[data-ba]").forEach(function (ba) {
    var range = $(".ba-range", ba);
    var touched = false;
    function set(v) { ba.style.setProperty("--p", v + "%"); }
    range.addEventListener("input", function () { touched = true; set(range.value); });
    ba.addEventListener("pointerdown", function () { touched = true; });
    if (reduce || !supportsIO) return;
    once([ba], function () {
      var t0 = null, dur = 3800;
      function frame(ts) {
        if (touched) return;
        if (t0 === null) t0 = ts;
        var p = Math.min(1, (ts - t0) / dur);
        var v = 50 + 32 * Math.sin(p * Math.PI * 2);
        set(v.toFixed(1)); range.value = v;
        if (p < 1) requestAnimationFrame(frame);
      }
      setTimeout(function () { requestAnimationFrame(frame); }, 700);
    }, { threshold: 0.55 });
  });

  if (reduce) { return; }

  /* ---------- ظهور العناصر عند السكرول (مع تدرّج بالتأخير) ---------- */
  var revealSel = ".section h2, .section .lead, .section .fine, .eyebrow, .card, .steps li, .snippet, .ticks li, " +
                  ".chips li, .kpi, .faq details, .caption, .ba, .ba-product, .cta h2, .cta .hero-actions, .rv";
  var groups = new Map();
  $$(revealSel).forEach(function (el) {
    var p = el.parentElement;
    var i = groups.get(p) || 0;
    groups.set(p, i + 1);
    el.style.setProperty("--d", Math.min(i, 6) * 90 + "ms");
  });
  once($$(revealSel), function (el) { el.classList.add("is-in"); });
  once($$(".meander"), function (el) { el.classList.add("is-in"); }, { threshold: 0.3 });

  /* ---------- محادثة: كتابة ثم رد ---------- */
  function playChat(chat) {
    var items = $$(".msg, .pcard", chat);
    var t = 350;
    items.forEach(function (it) {
      var isBot = it.classList.contains("msg--bot");
      if (isBot) {
        var typing = document.createElement("div");
        typing.className = "typing";
        typing.setAttribute("aria-hidden", "true");
        typing.innerHTML = "<i></i><i></i><i></i>";
        (function (tp, ref, at) {
          setTimeout(function () { ref.parentNode.insertBefore(tp, ref); tp.classList.add("is-shown"); }, at);
          setTimeout(function () { tp.remove(); }, at + 1050);
        })(typing, it, t);
        t += 1050;
      }
      (function (el, at) { setTimeout(function () { el.classList.add("is-shown"); }, at); })(it, t);
      t += it.classList.contains("pcard") ? 450 : 700;
    });
  }
  var heroChat = $(".hero .chat");
  if (heroChat) setTimeout(function () { playChat(heroChat); }, 900);
  once($$(".chats .chat"), playChat, { threshold: 0.5 });

  /* ---------- عدّاد الأرقام ---------- */
  var nf = new Intl.NumberFormat("ar-EG");
  once($$(".kpi b"), function (el) {
    var target = parseInt(el.getAttribute("data-count"), 10);
    if (isNaN(target)) return;
    var start = null, dur = 1400;
    function step(ts) {
      if (start === null) start = ts;
      var p = Math.min(1, (ts - start) / dur);
      var eased = 1 - Math.pow(1 - p, 3);
      el.textContent = nf.format(Math.round(target * eased));
      if (p < 1) requestAnimationFrame(step);
    }
    el.textContent = nf.format(0);
    requestAnimationFrame(step);
  }, { threshold: 0.6 });

  /* ---------- ميلان بسيط للمحادثة العائمة مع حركة الماوس ---------- */
  var visual = $(".hero-visual");
  var floatChat = $(".chat--float");
  if (visual && floatChat && window.matchMedia("(pointer: fine)").matches) {
    visual.addEventListener("mousemove", function (e) {
      var r = visual.getBoundingClientRect();
      var x = (e.clientX - r.left) / r.width - 0.5;
      var y = (e.clientY - r.top) / r.height - 0.5;
      floatChat.style.transform = "rotate(-1.2deg) translate(" + (x * -10).toFixed(1) + "px," + (y * -8).toFixed(1) + "px)";
    });
    visual.addEventListener("mouseleave", function () { floatChat.style.transform = ""; });
  }
})();

/* نسخ سطر التركيب */
(function () {
  var btn = document.querySelector(".code-copy");
  if (!btn || !navigator.clipboard) { if (btn) btn.hidden = true; return; }
  btn.addEventListener("click", function () {
    navigator.clipboard.writeText(btn.getAttribute("data-copy")).then(function () {
      btn.textContent = "Copied";
      btn.classList.add("is-copied");
      setTimeout(function () { btn.textContent = "Copy"; btn.classList.remove("is-copied"); }, 1600);
    });
  });
})();


/* ====== الباقة الغنية: حركات إضافية (كلها تتوقف مع prefers-reduced-motion ومع غياب JS) ====== */
(function () {
  "use strict";
  var root = document.documentElement;
  if (root.classList.contains("rm")) return;
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
  var supportsIO = "IntersectionObserver" in window;
  var fine = window.matchMedia && window.matchMedia("(pointer: fine)").matches;

  function once(els, cb, opts) {
    if (!supportsIO) { els.forEach(cb); return; }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { io.unobserve(en.target); cb(en.target); } });
    }, opts || { threshold: 0.3 });
    els.forEach(function (e) { io.observe(e); });
  }
  /* حلقة تتشغّل فقط وهي ظاهرة بالشاشة */
  function runLoop(el, build, period) {
    if (!el) return;
    var timers = [], on = false;
    function clear() { timers.forEach(clearTimeout); timers = []; }
    function cycle() {
      clear();
      build(function (at, fn) { timers.push(setTimeout(fn, at)); });
      timers.push(setTimeout(cycle, period));
    }
    if (!supportsIO) { cycle(); return; }
    new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting && !on) { on = true; cycle(); }
        else if (!e.isIntersecting && on) { on = false; clear(); }
      });
    }, { threshold: 0.35 }).observe(el);
  }

  /* 1) الهايلايت يترسم عند ظهور العنوان */
  once($$(".hl"), function (el) { el.classList.add("is-in"); }, { threshold: 0.6 });

  /* 2) الأسئلة الشائعة: فتح وإغلاق بنعومة */
  $$(".faq details").forEach(function (d) {
    var s = d.querySelector("summary");
    if (!s || !d.animate) return;
    var anim = null;
    s.addEventListener("click", function (e) {
      e.preventDefault();
      if (anim) anim.cancel();
      var startH = d.offsetHeight;
      d.style.overflow = "hidden";
      var opening = !d.open;
      if (opening) d.open = true;
      var endH = opening ? d.scrollHeight : s.offsetHeight + 2;
      anim = d.animate({ height: [startH + "px", endH + "px"] }, { duration: 380, easing: "cubic-bezier(.2,.7,.2,1)" });
      anim.onfinish = function () { if (!opening) d.open = false; d.style.overflow = ""; anim = null; };
      anim.oncancel = function () { d.style.overflow = ""; };
    });
  });

  /* 3) محادثة الموبايل: رسالة ← عم يكتب ← رد ← بطاقة، وتعيد الدورة */
  var phone = $(".stage .device");
  var body = phone && $(".dev-body", phone);
  if (body) {
    var user = $(".msg--user", body), bot = $(".msg--bot", body), card = $(".pcard", body);
    var tp = document.createElement("div");
    tp.className = "how-typing dev-typing"; tp.setAttribute("aria-hidden", "true"); tp.innerHTML = "<i></i><i></i><i></i>";
    var allDev = [user, bot, card];
    runLoop(phone, function (add) {
      add(0, function () { allDev.forEach(function (n) { n.classList.remove("is-on"); }); tp.classList.remove("is-on"); if (tp.parentNode) tp.parentNode.removeChild(tp); });
      add(500, function () { user.classList.add("is-on"); });
      add(1500, function () { body.insertBefore(tp, bot); void tp.offsetWidth; tp.classList.add("is-on"); });
      add(3100, function () { tp.classList.remove("is-on"); if (tp.parentNode) tp.parentNode.removeChild(tp); bot.classList.add("is-on"); });
      add(4200, function () { card.classList.add("is-on"); });
    }, 12500);
  }

  /* 5) مشهد "يسأل" بكيف يعمل: نفس التسلسل */
  var scene = $(".how-vis--chat");
  if (scene) {
    var su = $(".msg--user", scene), sb = $(".msg--bot", scene), st = $(".how-typing", scene);
    runLoop(scene, function (add) {
      add(0, function () { su.classList.remove("is-on"); st.classList.remove("is-on"); sb.classList.remove("is-on"); });
      add(400, function () { su.classList.add("is-on"); });
      add(1400, function () { st.classList.add("is-on"); });
      add(2800, function () { st.classList.remove("is-on"); sb.classList.add("is-on"); });
    }, 8200);
  }

  /* 4) سطر الكود يتكتب حرف حرف */
  var codeEl = $(".code pre code");
  if (codeEl) {
    var pre = codeEl.parentNode;
    pre.style.minHeight = pre.offsetHeight + "px";
    var nodes = [], walker = document.createTreeWalker(codeEl, NodeFilter.SHOW_TEXT), n;
    while ((n = walker.nextNode())) { nodes.push({ n: n, t: n.nodeValue }); n.nodeValue = ""; }
    var caret = document.createElement("span"); caret.className = "code-caret"; caret.setAttribute("aria-hidden", "true");
    codeEl.appendChild(caret);
    once([codeEl.closest(".code")], function () {
      var i = 0, j = 0;
      (function tick() {
        if (i >= nodes.length) return;
        var o = nodes[i];
        if (j < o.t.length) {
          o.n.nodeValue = o.t.slice(0, ++j);
          setTimeout(tick, o.t.charAt(j - 1) === "\n" ? 110 : 24);
        } else { i++; j = 0; tick(); }
      })();
    }, { threshold: 0.55 });
  }

  /* 6) بارالاكس: هيرو مع الماوس، وميلان الموبايل مع التمرير */
  var hero = $(".hero"), astage = $(".arch-stage");
  if (hero && astage && fine) {
    var hx = 0, hy = 0, hraf = false;
    hero.addEventListener("mousemove", function (e) {
      var r = hero.getBoundingClientRect();
      hx = ((e.clientX - r.left) / r.width - 0.5) * 2; hy = ((e.clientY - r.top) / r.height - 0.5) * 2;
      if (!hraf) { hraf = true; requestAnimationFrame(function () { astage.style.setProperty("--mx", hx.toFixed(3)); astage.style.setProperty("--my", hy.toFixed(3)); hraf = false; }); }
    }, { passive: true });
    hero.addEventListener("mouseleave", function () { astage.style.setProperty("--mx", 0); astage.style.setProperty("--my", 0); });
  }
  var stage = $(".stage");
  if (stage) {
    var sraf = false;
    function sc() {
      sraf = false;
      var r = stage.getBoundingClientRect();
      var c = (r.top + r.height / 2 - window.innerHeight / 2) / window.innerHeight;
      stage.style.setProperty("--ds", Math.max(-1, Math.min(1, c)).toFixed(3));
    }
    window.addEventListener("scroll", function () { if (!sraf) { sraf = true; requestAnimationFrame(sc); } }, { passive: true });
    sc();
  }

  /* 9) زر مغناطيسي خفيف */
  if (fine) {
    $$(".btn-wine").forEach(function (b) {
      b.addEventListener("mousemove", function (e) {
        var r = b.getBoundingClientRect();
        var dx = ((e.clientX - r.left) / r.width - 0.5) * 10, dy = ((e.clientY - r.top) / r.height - 0.5) * 8;
        b.style.translate = dx.toFixed(1) + "px " + dy.toFixed(1) + "px";
      });
      b.addEventListener("mouseleave", function () { b.style.translate = ""; });
    });
  }
})();
