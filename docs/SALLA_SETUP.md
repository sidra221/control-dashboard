# إعداد تطبيق سلة (Easy Mode) — ورقة نسخ ولصق

بوابة الشركاء: https://portal.salla.partners/ (لازم حساب **شريك** مش تاجر).

## 1) معلومات التطبيق
- الاسم: **PEPLO**
- النمط: **Easy Mode**
- الحالة عند الحفظ: **مسودة** (ما نقدّم للمراجعة قبل اختبار التثبيت)

## 2) Webhook
- URL: `https://control.datarecovery-sa.com/webhooks/salla/`
  (بعد ما يشتغل `peplo-ai.com` ويكتمل `docs/DOMAIN_SWITCH.md` نبدّله لـ `https://peplo-ai.com/webhooks/salla/`)
- استراتيجية التحقق: **Signature**، والسر هو `SALLA_WEBHOOK_SECRET` بالسيرفر.
- الأحداث:
  - `app.store.authorize`
  - `app.uninstalled`
  - `product.created`, `product.updated`, `product.deleted`, `product.available`, `product.quantity.low`
  - `order.created`
  - `app.subscription.started`, `app.subscription.renewed`, `app.subscription.expired`, `app.subscription.canceled`
  - `app.trial.started`, `app.trial.expired`, `app.trial.canceled`

## 3) App Snippet
> **انتبهي:** ملف `salla_snippet.js` بالريبو بيشاور على `peplo-ai.com` (الهدف النهائي)، والدومين هذا لسا مش شغّال.
> لحد ما يتحوّل DNS، الصقي النسخة اللي فيها الدومين الحالي. إذا لصقتي النسخة الجديدة بدري، الودجت ما بيظهر بمتاجر سلة.

الصقي هذا بالضبط (JS صافي، بدون HTML):

```js
(function () {
  var API_BASE = "https://control.datarecovery-sa.com";
  var LOADER_ID = "control-shopping-widget";

  function boot() {
    if (document.getElementById(LOADER_ID)) return;
    var storeId = window.salla && salla.config && salla.config.get("store.id", "");
    if (!storeId) return;
    fetch(API_BASE + "/widget/salla-key/" + encodeURIComponent(storeId) + "/")
      .then(function (r) {
        return r.ok ? r.json() : null;
      })
      .then(function (data) {
        if (!data || !data.ok || document.getElementById(LOADER_ID)) return;
        var script = document.createElement("script");
        script.id = LOADER_ID;
        script.src = API_BASE + "/static/apitokens/embed.js";
        script.setAttribute("data-store-key", data.store_key);
        document.body.appendChild(script);
      })
      .catch(function () {});
  }

  if (window.salla && typeof salla.onReady === "function") {
    salla.onReady(boot);
  } else {
    window.addEventListener("load", boot);
  }
})();
```

بعد تحويل الدومين: بدّلي السطر `API_BASE` لـ `https://peplo-ai.com` (أو الصقي `apitokens/static/apitokens/salla_snippet.js` كما هو) وأعيدي الحفظ ببوابة سلة.

## 4) الباقات (Recurring / تسعير)
الأسماء بالضبط (الكود بيحدد الحصة من الاسم): `Free`, `Starter`, `Growth`, `Pro`.

| الباقة | حصة الصور | حصة المحادثات | السعر الشهري (ريال، قبل الضريبة) |
|---|---|---|---|
| Free | 10 | 100 | 0 |
| Starter | 100 | 1000 | يقرره المسؤول (مقترح 55) |
| Growth | 300 | 3000 | يقرره المسؤول (مقترح 95) |
| Pro | 1000 | 10000 | يقرره المسؤول (مقترح 245) |

(المعتمد بالدولار: 0 / 14.99 / 24.99 / 64.99، راجعي `docs/PRICING.md`.)

## 5) القيم اللي بتنسخيها من البوابة لسيرفر الإنتاج
بملف `/opt/control-dashboard/.env` (بدون مسافات حول `=`، ولا تبعتيها بالمحادثة):

```
SALLA_APP_ID=
SALLA_CLIENT_ID=
SALLA_CLIENT_SECRET=
SALLA_WEBHOOK_SECRET=
```

بعدها: `systemctl restart control-dashboard`.

## 6) بعد الحفظ
1. ثبّتي التطبيق على متجر تجريبي (حساب تاجر تجريبي مرتبط بحساب الشريك).
2. تأكدي إن `/webhooks/salla/` ما عاد يرجّع 503 وإن حدث `app.store.authorize` وصل.
3. جرّبي بدء تجربة/اشتراك وشوفي إن الحصة تتغيّر. أول حدث اشتراك حقيقي بنراجع منه شكل `plan_name`، وإذا كان null بنضيف مفاتيح الأسعار بـ `SALLA_PLAN_QUOTAS`.
4. بس بعدها نقدّم للمراجعة.
