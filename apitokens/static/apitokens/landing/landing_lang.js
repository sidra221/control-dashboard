/* PEPLO landing — تبديل اللغة عربي/إنجليزي. العربي هو الأصل بالـHTML، والإنجليزي من landing_i18n.js. */
(function () {
  "use strict";
  var KEY = "peplo_lang";
  var root = document.documentElement;
  var EN = window.PEPLO_EN || {};
  var URLS = window.PEPLO_URLS || {};
  var $$ = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };

  var meta = {
    title: document.title,
    desc: (document.querySelector('meta[name="description"]') || {}).content,
    ogTitle: (document.querySelector('meta[property="og:title"]') || {}).content,
    ogDesc: (document.querySelector('meta[property="og:description"]') || {}).content
  };
  var metaEn = {
    title: "PEPLO — a smart sales assistant for your online store",
    desc: "PEPLO is a smart assistant you add to your store with one line: it talks to customers in their language and dialect, recommends from your real catalog, and lets them try products on their own photo before buying.",
    ogDesc: "It talks to your customers, convinces them, and lets them see themselves in the product. One-line install."
  };
  function setMeta(sel, attr, v) { var m = document.querySelector(sel); if (m && v) m.setAttribute(attr, v); }

  var nodes = $$("[data-i18n]");
  nodes.forEach(function (el) { el._ar = el.innerHTML; });
  var attrNodes = [];
  ["aria", "alt"].forEach(function (k) {
    $$("[data-i18n-" + k + "]").forEach(function (el) {
      var name = k === "aria" ? "aria-label" : "alt";
      attrNodes.push({ el: el, name: name, key: el.getAttribute("data-i18n-" + k), ar: el.getAttribute(name) });
    });
  });

  function fill(html) { return html.replace("{privacy}", URLS.privacy || "#"); }

  function apply(lang) {
    var en = lang === "en";
    root.lang = en ? "en" : "ar";
    root.dir = en ? "ltr" : "rtl";
    nodes.forEach(function (el) {
      var k = el.getAttribute("data-i18n");
      el.innerHTML = en && EN[k] != null ? fill(EN[k]) : el._ar;
    });
    attrNodes.forEach(function (o) { o.el.setAttribute(o.name, en && EN[o.key] != null ? EN[o.key] : o.ar); });
    /* عناصر ثابتة الاتجاه rtl بالنسخة العربية */
    $$(".arc-lbl, .code-live").forEach(function (el) { el.dir = en ? "ltr" : "rtl"; });
    document.title = en ? metaEn.title : meta.title;
    setMeta('meta[name="description"]', "content", en ? metaEn.desc : meta.desc);
    setMeta('meta[property="og:title"]', "content", en ? metaEn.title : meta.ogTitle);
    setMeta('meta[property="og:description"]', "content", en ? metaEn.ogDesc : meta.ogDesc);
    setMeta('meta[property="og:locale"]', "content", en ? "en_US" : "ar_AR");
    $$("[data-lang-toggle]").forEach(function (b) { b.textContent = en ? "عربي" : "EN"; });
    root.classList.remove("i18n-pending");
  }

  function initial() {
    var q = new URLSearchParams(location.search).get("lang");
    if (q === "en" || q === "ar") { try { localStorage.setItem(KEY, q); } catch (e) {} return q; }
    try { var s = localStorage.getItem(KEY); if (s === "en" || s === "ar") return s; } catch (e) {}
    return "ar";
  }

  var current = initial();
  if (current === "en") apply("en"); else root.classList.remove("i18n-pending");

  $$("[data-lang-toggle]").forEach(function (b) {
    b.addEventListener("click", function () {
      current = current === "en" ? "ar" : "en";
      try { localStorage.setItem(KEY, current); } catch (e) {}
      apply(current);
      window.dispatchEvent(new Event("resize"));
    });
  });
})();
