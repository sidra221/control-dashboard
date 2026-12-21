# خطة نشر PEPLO على Shopify App Store (عام)

آخر تحديث: 2026-12-18. المصادر: shopify.dev (فُحصت اليوم): App Store requirements، Privacy law compliance (mandatory webhooks)، Offline access tokens، Billing/App pricing، Script tag deprecation. **أي بند عليه "تحقق" لازم يتأكد من صفحة Shopify وقت التقديم، الصفحات بتتغير.**

## 1. شو الوضع الحالي (Audit)

المطبّق قبل هالعمل: ربط يدوي لمتجر عبر Custom App (Client ID/Secret أو Admin token ثابت يدخله الستاف) + sync كامل + webhooks (`products/*`, `orders/create`) على `/webhooks/shopify/<token>/` موقّعة بالـ secret الخاص بكل ربط. لا يوجد OAuth، لا فوترة، لا webhooks خصوصية، لا تنظيف عند الحذف.

## 2. المتطلبات المؤكدة من Shopify

| # | المتطلب | المصدر/الملاحظة |
| --- | --- | --- |
| 1 | الاشتراك بـ `customers/data_request`, `customers/redact`, `shop/redact` قبل النشر، والرد **401 عند HMAC غلط** و2xx عند القبول. | Privacy law compliance. HMAC = base64(HMAC-SHA256(raw body, client secret)) بهيدر `X-Shopify-Hmac-Sha256`. |
| 2 | مهل: `customers/redact` تصل بعد 5 أيام من الطلب، `shop/redact` بعد 48 ساعة من الحذف؛ تنفيذ الحذف خلال 30 يوم؛ بيانات `data_request` تُسلَّم للتاجر مباشرة وليس بالرد. | نفس الصفحة. |
| 3 | الإعداد في `shopify.app.toml`: `[[webhooks.subscriptions]] compliance_topics=[...] uri="https://.../webhooks/shopify/app/"` ثم `shopify app deploy`. | نفس الصفحة. |
| 4 | OAuth أولاً دائماً (حتى عند إعادة التثبيت)، ممنوع طلب إدخال رابط myshopify.com يدوياً، التثبيت يبدأ من أسطح Shopify. بعد الموافقة يُحوَّل التاجر لواجهة التطبيق. | App Store requirements 2.3.x. |
| 5 | الصلاحيات: Managed installation (scopes في toml، Shopify تعرض الموافقة) وأقل صلاحيات ممكنة. | Requirements (تحقق من تفاصيل toml). |
| 6 | **Expiring offline tokens إجبارية** (تطبيقات عامة: منذ 2026-04-01؛ أي تطبيق جديد من 2026-12-01). التوكن ساعة + refresh token 90 يوم، كل refresh يرجّع refresh جديد. التطبيقات العامة بتوكن غير منتهٍ تُسحب من المتجر وتُمنع من التثبيت الجديد في 2027-01-01. | Offline access tokens. **هذا أهم فجوة بالكود الحالي (توكن Dev Dashboard ذو 24 ساعة بدون refresh؛ الربط اليدوي بتوكن ثابت).** |
| 7 | Embedded: إذا التطبيق embedded لازم session tokens + App Bridge أول سكربت + يشتغل بدون third-party cookies. | Requirements 1.1.1, 2.2.3. **التطبيقات غير embedded: ما لقيت نصاً بالمنع ولا بالسماح (تحقق).** |
| 8 | الفوترة: كل الدفع عبر Shopify (Managed App Pricing هو الافتراضي للتطبيقات العامة الجديدة، أو Billing API/`appSubscriptionCreate` كـ Manual). ممنوع الدفع خارج Shopify. تغيير الباقة بدون تواصل مع الدعم. التسعير بالدولار. | Billing + Requirements 1.2.x. |
| 9 | تعديل القالب = **Theme app extension** فقط (app embed block). ScriptTag: ما بتشتغل أبداً بعد 2027-03-01 (متوقفة أصلاً على order status) ومخصصة للقوالب القديمة فقط. | Script tag deprecation. |
| 10 | الإدراج: privacy policy URL (إجباري)، أيقونة 1200x1200، 3-6 لقطات 1600x900 بنص بديل، مقدمة 100 حرف، وصف 500 حرف، ميزات 80 حرف، demo store URL، screencast كامل، تعليمات مراجعة وبيانات اختبار، **emergency developer contact**، دعم (إيميل/رابط). التسعير فقط في قسم Pricing. | Requirements 4.x. Built for Shopify اختياري، غير مطلوب للنشر. |

## 3. قائمة الفجوات (Gap list)

| الفجوة | الحالة بعد هذا العمل |
| --- | --- |
| G1 Webhooks الخصوصية + HMAC | **منفّذ** `/webhooks/shopify/app/` |
| G2 OAuth install/callback (authorization code + `expiring=1`) مع HMAC وstate | **منفّذ** `/shopify/install/`, `/shopify/callback/`, `/shopify/app/` |
| G3 refresh للتوكن المنتهي | **منفّذ** (`get_access_token` يجدّد بالـ refresh token) |
| G4 `app/uninstalled` (تعطيل + إلغاء التوكنات) | **منفّذ** |
| G5 `app_subscriptions/update` + ربط الباقات بالرصيد (ShopifySubscription) | **منفّذ** |
| G6 تنظيف بيانات المتجر عند `shop/redact` وبيانات الزبون عند `customers/redact` | **منفّذ** |
| G7 Billing: إنشاء الاشتراك | **قرار**: Managed Pricing (أقل كود، الباقات تُعرَّف في Partner Dashboard بنفس الأسماء Free/Starter/Growth/Pro، الـ webhook يصلنا). بديل Manual: `appSubscriptionCreate` + `returnUrl` + `test:true` للاختبار، لم يُبنَ. |
| G8 Theme app extension (app embed block) لتركيب الودجت | **Scaffold جاهز** في `shopify-app/` (غير مُختبر على Shopify CLI ولا متجر حقيقي؛ القسم 5) |
| G9 Embedded UI + session tokens | **قرار**: نبدأ بـ `embedded = false` (رابط التطبيق يفتح لوحة PEPLO بتبويب جديد، يتحقق من HMAC لرابط الإطلاق). إذا رفضتها المراجعة: shell صغير بـ App Bridge + token exchange. التقييم الكامل: docs/SHOPIFY_EMBEDDED_ASSESSMENT.md. |
| G10 Listing: سياسة خصوصية `/privacy/` و`/terms/` موجودتين؛ ناقص: لقطات شاشة، screencast، demo store، emergency contact، SUPPORT_EMAIL مضبوط |  بشري |
| G11 مراجعة نص `/privacy/` ليذكر Shopify وسياسة الاحتفاظ والحذف (30 يوم) | بشري/مراجعة |
| G12 مسار `customers/data_request`: لا نخزّن هوية زبون Shopify (الـ widget يستخدم session_id مجهول)، فقط نربط المحادثات بأرقام الطلبات. نسجّل الطلب ونرد 200؛ التسليم للتاجر يدوي (إيميل) إن وُجدت محادثات | منفّذ جزئياً |

### قرارات تصميم
- ربط الباقة بالرصيد حسب **اسم الباقة** (`SHOPIFY_PLAN_QUOTAS`/`SHOPIFY_PLAN_CHAT_QUOTAS`، نفس أرقام docs/PRICING.md). بخلاف زد: انتهاء/إلغاء الاشتراك المدفوع **لا يوقف الودجت** بل يرجع المتجر لرصيد Free (لأن Free باقة حقيقية ومعها 10 صور/100 محادثة). الإلغاء عبر uninstall فقط يوقف.
- `shop/redact` لا يحذف إذا المتجر أعاد التثبيت (ربط فعّال). يحذف الربط والمنتجات والمحادثات، ويحذف حساب التاجر (ApiToken) فقط إذا ما عنده ربط منصة أخرى.
- نقطة ويب هوك واحدة `/webhooks/shopify/app/` تفرّق بـ `X-Shopify-Topic`، موقّعة بـ `SHOPIFY_API_SECRET` (secret التطبيق العام)، منفصلة عن `/webhooks/shopify/<token>/` للمنتجات/الطلبات (ويبقى يشتغل مع الربط اليدوي القديم).

## 4. خطة مرتبة

1. (كود، تم) G1-G6 + اختبارات.
2. (بشري) إنشاء التطبيق في Partner Dashboard / Dev Dashboard وتعبئة `SHOPIFY_*` (القسم 6). تحديث `.env` الإنتاج.
3. (مشروع CLI، قالب جاهز `shopify-app/shopify.app.toml` بـ placeholders) `shopify app init` ملف toml: scopes `read_products,read_orders,read_legal_policies`، `embedded=false`، `redirect_urls`، `compliance_topics` + `app/uninstalled` + `app_subscriptions/update` للـ uri أعلاه، ثم `shopify app deploy`.
4. (CLI، scaffold تم، يحتاج `shopify app deploy` واختبار) Theme app extension (القسم 5).
5. (كود، تم) endpoint `/widget/shopify-key/?shop=<x>.myshopify.com` + اختبارات `test_widget_shopify_key.py`.
6. اختبار على development store: تثبيت، uninstall، reinstall، تغيير باقة (test charge)، `shopify app webhook trigger` للمواضيع الثلاثة.
7. تعبئة الإدراج + بيانات المراجعة + screencast، ثم التقديم. توقّع جولات مراجعة.

## 5. Theme app extension (scaffold في `shopify-app/`، لم يُختبر)

`extensions/peplo-widget/` بمشروع Shopify CLI: `shopify.extension.toml` (type=theme), `blocks/peplo_embed.liquid` بـ `{% schema %}` target `body` (App embed)، يحقن `<script src="https://<SITE_BASE_URL>/static/...widget.js" defer>` مع `data-shop="{{ shop.permanent_domain }}"`، والودجت يجلب store key من الخطوة 4-5. التاجر يفعّل الـ embed من Theme editor (نضع deep link: `https://{shop}/admin/themes/current/editor?context=apps&activateAppId={client_id}/peplo_embed`). التحقق من تعديل ودجت JS ليدعم `data-shop` مطلوب.

## 6. ما يجب فعله بشرياً في Shopify Partner / Dev Dashboard

انظر قائمة التقرير النهائي؛ مختصرها: إنشاء التطبيق (Public distribution)، App URL = `{SITE_BASE_URL}/shopify/app/`، Redirect URL = `{SITE_BASE_URL}/shopify/callback/`، نسخ Client ID/Secret لـ `.env`، تعريف الباقات الأربع (Managed pricing) بنفس الأسماء، تفعيل expiring tokens، نشر toml، إنشاء development store، تعبئة الإدراج.

## 7. متغيرات البيئة الجديدة

`SHOPIFY_CLIENT_ID`, `SHOPIFY_API_SECRET`, `SHOPIFY_SCOPES` (افتراضي `read_products,read_orders,read_legal_policies`), `SHOPIFY_DEFAULT_IMAGE_QUOTA`, `SHOPIFY_DEFAULT_CHAT_QUOTA`, `SHOPIFY_PLAN_QUOTAS`, `SHOPIFY_PLAN_CHAT_QUOTAS`. كلها بقيم افتراضية فارغة/آمنة؛ بدون `SHOPIFY_API_SECRET` تردّ النقاط 503.

## 8. ملاحظات التنفيذ

- الكود: `apitokens/services/shopify.py` (قسم التطبيق العام)، `shopify_views.py`، `shopify_webhooks.app_webhook`، الهجرة `0028_shopify_public_app`. الاختبارات: `test_shopify_oauth.py`, `test_shopify_webhooks_app.py`.
- webhook المنتجات القديم `/webhooks/shopify/<token>/` بيستخدم `SHOPIFY_API_SECRET` إذا ما في secret للربط (متاجر OAuth).
- **غير مُختبر ضد Shopify حقيقي** (بلا بيانات اعتماد): صيغة طلب refresh (`grant_type=refresh_token`) وبارامترات OAuth مبنية على التوثيق العام وبعض التفاصيل (مثل grant_type للـ refresh) لازم تتأكد على development store. شكل payload لـ `app_subscriptions/update` مبني على التوثيق/المجتمع (`app_subscription.{admin_graphql_api_id,name,status}`).

### حالة القسم 5 (2026-12-18)

- منفّذ: `shopify-app/extensions/peplo-widget/` (toml، `blocks/peplo_embed.liquid` بـ target `body`، locales en/ar)، والـ block يستدعي `/widget/shopify-key/` ثم يحقن `embed.js` مع `data-store-key` (لا حاجة لتعديل embed.js، ما في `data-shop`). الأوامر في `shopify-app/README.md`.
- تم التحقق من shopify.dev: بنية المجلدات، `type = "theme"`، targets (`head`/`compliance_head`/`body` للـ embed)، مفاتيح الـ schema، deep link `context=apps&activateAppId={client_id}/{handle}`، صيغة `shopify.app.toml` و`compliance_topics`.
- **لم يُتحقق/لم يُختبر:** (1) تشغيل CLI فعلياً أو deploy أو التثبيت على متجر؛ (2) ترجمة `t:` لعناوين settings بالـ schema (الوثائق لا تشرح الصيغة والمنتدى فيه تقارير مشاكل؛ اسم الـ block حرفي عمداً)؛ (3) أن `app_subscriptions/update` مسموح بالـ toml (الصفحة تعرضه كمثال فقط)؛ (4) `api_version = "2026-10"` كأحدث إصدار مستقر؛ (5) أسماء ملفات locales (`en.default.json`، `ar.json`، `ar.schema.json`) مستنتجة من أمثلة الوثائق؛ (6) deep link مع `/current` غير موثوق حسب المنتدى؛ (7) ما إذا كانت المراجعة تقبل `embedded = false` وfetch من الـ embed بدل app proxy.
