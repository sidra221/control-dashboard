# تقييم: embedded vs non-embedded لتطبيق PEPLO على Shopify

تاريخ: 2026-12-18. نطاق: هل `embedded = false` (الحالي بـ `shopify-app/shopify.app.toml`) بيمر بمراجعة App Store؟ ماذا لو لا؟ ما الحد الأدنى للتغيير؟

## 1. الخلاصة (TL;DR)

- **ما لقيت نصاً رسمياً بيمنع التطبيق غير الـ embedded، ولا نصاً بيضمن قبوله.** نصوص المراجعة مكتوبة بصيغة "embedded-first".
- الخطر حقيقي لكن غير مؤكد: ممكن يجي ملاحظة مراجعة على 2.2 / 2.2.2.
- **التوصية: ما نغيّر الكود الآن.** نقدّم بـ `embedded = false` كما هو، ونجهّز (على الورق) خطة B صغيرة: embedded shell. وإذا رفضت المراجعة، ننفذ الـ shell (تقدير 3-5 أيام).

## 2. النتائج مع المصادر

| # | النتيجة | المصدر | الثقة |
| --- | --- | --- | --- |
| 1 | 2.2: التطبيق لازم "يستخدم APIs شوبيفاي ويتكامل مع App Bridge لتقديم تجربة admin مدمجة". 2.2.2: "تجربة embedded متسقة"، وأي ميزة خارج المنصة تُدمج بالـ Admin. | [App Store requirements](https://shopify.dev/docs/apps/launch/shopify-app-store/app-store-requirements) | رسمي (قراءة مباشرة) |
| 2 | 1.1.1: التطبيق الـ embedded لازم يشتغل بدون third-party cookies (incognito) وبـ session tokens. 2.2.3: لازم آخر App Bridge، `app-bridge.js` أول script. هذه بنود "إذا كان embedded". | نفس الصفحة | رسمي |
| 3 | 2.1.3: كل تطبيق لازم يكون "operational through a UI regardless of how the app is launched". | نفس الصفحة | رسمي |
| 4 | 2.3.x: OAuth فوراً بعد التثبيت (وعند إعادة التثبيت)، ممنوع طلب myshopify URL يدوياً، التحويل للـ UI بعد الموافقة. **PEPLO ملتزم (launch → OAuth → portal).** | نفس الصفحة | رسمي |
| 5 | صفحة session tokens: "Apps embedded in the Shopify admin must authenticate with ID tokens"؛ والتطبيقات standalone خارج الـ admin ما تستخدم App Bridge وتأخذ التوكن بـ **authorization code grant** (وهو اللي نستخدمه). | [Session tokens](https://shopify.dev/docs/apps/auth/session-tokens) | رسمي: يعترف بوجود مسار non-embedded |
| 6 | Built for Shopify (BFS): embedded بـ App Bridge "should"، وأساسي للـ workflows، مع استثناء لتطبيقات الموقع المستقل. **BFS اختياري وغير مطلوب للنشر.** | [BFS requirements](https://shopify.dev/docs/apps/launch/built-for-shopify/requirements) | رسمي (ملخص fetch) |
| 7 | الـ pre-submission "embedded app checks" (App Bridge من CDN + session token على الـ backend) بتنطبق على التطبيقات المضبوطة embedded. منتدى: `embedded = false` بيتجنبها. | [Forum: embedded app checks](https://community.shopify.dev/t/shopify-app-submission-embedded-app-checks/29323) | **غير رسمي** |
| 8 | منتدى: App Review قال لمطوّر إن الخيارين المقبولين: embedded كامل أو non-embedded كامل (popup/تبويب خارجي مع embedded مرفوض). | [Forum 37163](https://community.shopify.dev/t/oauth-popup-rejected-iframe-blocked-what-flow-does-shopify-expect-under-2-2-2/37163) | **غير رسمي، ثانوي، ما قدرت أفتح الصفحة نفسها (timeout)**: من ملخص بحث فقط |

لم أجد نصاً رسمياً "التطبيقات غير الـ embedded مقبولة في الـ App Store" ولا "ممنوعة". الاستثناء الصريح الوحيد المكتوب: payment apps (5.2.5) ممنوع تكون embedded (يعني الـ non-embedded مسار معروف عند المراجعين).

## 3. الوضع الحالي بالكود

- `apitokens/shopify_views.py::launch` (App URL): يتحقق HMAC لرابط الإطلاق، وإذا التاجر مثبّت يحوّل لـ `portal_entry` وإلا OAuth (authorization code، `expiring=1`). التحقق من الهوية = HMAC + state بالـ session cookie (first-party، فيفتح بتبويب كامل).
- `portal_entry` ← `portal:login` أو `portal:enter` (دعوة بمفتاح)، أي لوحة PEPLO الخارجية بـ session مستقل.
- Webhooks (`shopify_webhooks.app_webhook`) والـ billing ما بيعتمدوا على embedded.
- لا يوجد App Bridge، لا endpoint لـ session token/token exchange.
- ملاحظة: بالـ non-embedded، فتح التطبيق من الـ admin بيعمل redirect كامل لـ top-level (لا iframe) فما في مشكلة `X-Frame-Options`/cookies. وهذا كافي لـ 2.1.3 و2.3.3.

## 4. خيارات

### A. إبقاء `embedded = false` (الحالي)
- تغيير: لا شيء بالكود. (اختياري: صفحة launch تبيّن "جاري فتح لوحة PEPLO" وزر، بدل redirect فوري.)
- جهد: 0.
- خطر: ملاحظة مراجعة على 2.2/2.2.2 (احتمال غير معروف) = جولة مراجعة إضافية (أيام)، ليس رفضاً نهائياً.

### B. Embedded shell صغير (App Bridge + ID token + token exchange)
- صفحة `/shopify/app/` تُعرض داخل iframe بـ `<meta name="shopify-api-key">` وأول script `app-bridge.js` من CDN شوبيفاي، `embedded = true`.
- endpoint يتحقق من الـ ID token (JWT HS256 بـ client secret: `aud`=client_id، `iss`/`dest` للمتجر، `exp`/`nbf`)، ويطابقه لـ `ShopifyConnection`، ثم **يعطي رابط دخول للبوابة** (portal key) ويفتحه بـ `open(url, '_top')`/`target=_blank`.
- المشكلة الجوهرية: لوحة PEPLO نفسها خارج الـ iframe (portal cookie first-party)، وشوبيفاي حسب 2.2.2 + منتدى (#8) تقول "اللي خارج المنصة يندمج بالـ admin". فالـ shell بدون لوحة مدمجة فعلياً هو **embedded شكلي**، وفيه خطر رفض أيضاً (منشور منتدى 33847 بعنوان "minimal embedded acceptable for standalone SaaS؟" ما قدرت أقرأه).
- جهد: shell + JWT verify + اختبارات = 2-3 أيام؛ مع تعديل 1.1.1 (بدون third-party cookies) واختبار على dev store ≈ 3-5 أيام.
- مخاطر: تعقيد أمني جديد (JWT)، تبعية CDN، ولا يضمن قبول المراجعة.

### C. Embed حقيقي للوحة التاجر داخل الـ admin
- إعادة بناء الـ portal ليشتغل داخل iframe بدون cookies (session tokens لكل طلب)، Polaris/UI متسقة.
- جهد: أسابيع. غير مبرر قبل نشر أول نسخة. خارج النطاق.

## 5. المخاطر

1. تنفيذ B بدون حاجة ممكن يضيف سطح هجوم (JWT validation) ولا يحل ملاحظة 2.2 فعلياً.
2. وضع `embedded = true` بدون تنفيذ كامل = فشل فوري بالـ automated checks. **لا تقلب الـ flag وحده.**
3. `embedded` في toml يُدفع بـ `shopify app deploy`؛ التغيير بعد النشر يتطلب نسخة جديدة من إعدادات التطبيق (تحقق).

## 6. التوصية

1. قدّم بـ `embedded = false` (Option A). مطابق لـ G9 بخطة الإطلاق.
2. بملاحظات المراجعة (review instructions) وضّح: "PEPLO is a standalone app; App URL performs OAuth then opens merchant portal at peplo-ai.com; no embedded UI by design; authentication uses authorization code grant + HMAC-signed launch URL" وأرفق screencast يظهر الفتح من الـ admin.
3. اسأل App Review صراحة عبر Partner Support قبل التقديم (أرخص من بناء B).
4. إذا رفضوا بسبب 2.2: نفّذ B بجانب فتح اللوحة، وليس C.
5. لم نعدّل الكود: لا يوجد تغيير صغير وواضح الصحة يستفيد منه التقديم الآن.

## 7. غير مُتحقق منه

- لا يوجد نص رسمي صريح يقبل/يمنع non-embedded بالـ App Store (النتيجة استنتاج).
- بنود 7 و8 من الجدول مصدرها منتدى/ملخص بحث؛ صفحات 29323 كاملة، 37163، 33847، 31651 لم أقرأها كاملة (timeouts أو ملخصات).
- أرقام الجهد تقديرات.
- لم أجرب شيئاً على Shopify حقيقي.
