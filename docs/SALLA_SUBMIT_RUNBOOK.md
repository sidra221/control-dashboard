# دليل تنفيذ: التحقق بعد نقل ملكية تطبيق سلة وتقديمه للمراجعة

> التطبيق: PEPLO على بوابة شركاء سلة (https://portal.salla.partners/)، رقم التطبيق `#196873771`.
> الحالة (2026-12-25): طلب نقل الملكية لحساب الشركة بانتظار موافقة ستاف سلة. **التطبيق ما انقدّم للمراجعة بعد.**
> المصادر: `docs/SALLA_PUBLISH_SHEET.md`، `docs/SALLA_SETUP.md`، `docs/PRICING.md`، `docs/MANAGEMENT_DECISIONS.md`، `docs/DOMAIN_SWITCH.md`، `landing_plan/assets/listing/README.md`، الكود (`config/settings.py`، `apitokens/salla_webhooks.py`، `apitokens/services/salla.py`).
> أي قيمة ما انتأكدت منها من الريبو مكتوبة `TODO` (ما خمّنّا).
> قاعدة ثابتة: لا أسرار بالشات ولا بالريبو. المفاتيح بتنلصق بالسيرفر عبر سكربت بإدخال مخفي (القسم 1.3).

---

## 1) التحقق بعد النقل

### 1.1 هل التطبيق ظاهر بحساب الشركة؟
- [ ] دخول https://portal.salla.partners/ **بحساب الشركة** (مش حساب مؤيد). الحساب لازم يكون موثّق الهوية (سلة بتطلب التحقق قبل أول نشر).
- [ ] التطبيق `PEPLO` (`#196873771`) ظاهر بقائمة التطبيقات بحساب الشركة، وغير ظاهر بالحساب القديم.
- [ ] الحالة لسا **مسودة** (Draft). ما انقدّم شي.
- [ ] تأكدوا إن النمط **Easy Mode** وما تغيّر.
- [ ] الإعدادات لسا موجودة بعد النقل (لأنو ما اختبرنا النقل قبل، الورقة القديمة بتقول هيك):
  - [ ] رابط الـ webhook = `https://peplo-ai.com/webhooks/salla/`، والتحقق **Signature**.
  - [ ] الأحداث مفعّلة (من `docs/SALLA_SETUP.md`): `app.store.authorize`، `app.uninstalled`، `product.created/updated/deleted/available`، `product.quantity.low`، `order.created`، وأحداث `app.subscription.*` و`app.trial.*`.
  - [ ] الـ App Snippet «PEPLO Widget Loader» موجود، ومطابق لـ `apitokens/static/apitokens/salla_snippet.js` (`API_BASE = https://peplo-ai.com`).
  - [ ] الصلاحيات (Scopes): انظر البند 3-أ، فيه تعارض لازم ينحسم.
  - [ ] الأيقونة والشاشات والباقات ما اختفت.
- [ ] تحققوا هل التاجر التجريبي (متجر الديمو) لسا مربوط بالتطبيق، وهل التركيب/الإلغاء بيشتغل بعد النقل (TODO: غير مجرّب).

### 1.2 هل تغيّرت المفاتيح؟ (TODO: غير معروف، ما اختبرنا النقل)
افتحوا صفحة التطبيق ← معلومات الاعتماد (OAuth / Webhook) وقارنوا **بدون نسخ القيم لأي مكان غير السيرفر**:
- [ ] `SALLA_APP_ID`: هل لسا `196873771`؟ (الرقم بالرابط والعنوان، مش سر.)
- [ ] `SALLA_CLIENT_ID`: هل تغيّر؟ قارنوا آخر 4 محارف فقط مع قيمة `.env`.
- [ ] `SALLA_CLIENT_SECRET`: هل تغيّر أو انعمل Regenerate؟ (إن ما قدرتوا تعرفوا، افترضوا أنه تغيّر.)
- [ ] `SALLA_WEBHOOK_SECRET`: هل تغيّر؟ تحققوا بالاختبار العملي (1.4).

قاعدة القرار:
- كل شي نفسه ← لا تغيير بالسيرفر.
- أي قيمة تغيّرت أو مشكوك فيها ← ألصقوها بالسيرفر حسب 1.3، **قبل** أي اختبار تثبيت.
- إذا انعمل Regenerate للـ secret بحساب الشركة، المتاجر المركّبة أصلاً ممكن تحتاج إعادة تفويض (TODO: تأكدوا من سلة إذا التوكنات القديمة بتضل صالحة).

### 1.3 تحديث `.env` على السيرفر بدون أسرار بالشات أو الريبو
النمط نفسه من `shopify-app/set_shopify_keys.sh` (إدخال مخفي، ما بيطبع القيم، نسخة احتياطية، `chmod 600`، إعادة تشغيل). **لا ينشأ ملف بالريبو بهالتحضير**؛ إذا بدكم الملف احفظوه خارج الريبو أو أضيفوه بعد مراجعة، وأنا ما أنشأته. المحتوى المقترح (عنوان السيرفر بالريبو غير مخزّن عن قصد، بيجي بمتغير `SERVER`):

```bash
#!/usr/bin/env bash
# يحدّث مفاتيح سلة بـ .env السيرفر. الإدخال مخفي ومش بينطبع. الاستخدام:
#   SERVER=root@<server-ip> bash set_salla_keys.sh
set -u
: "${SERVER:?set SERVER=root@<server-ip>}"
read_hidden() {  # $1 label, $2 min length, result in $REPLY_VAL
  while true; do
    read -r -s -p "$1: " REPLY_VAL; echo
    if [ "${#REPLY_VAL}" -ge "$2" ] && [[ "$REPLY_VAL" =~ ^[A-Za-z0-9_.-]+$ ]]; then
      echo "  ok (${#REPLY_VAL} chars)"; return
    fi
    echo "  invalid (got ${#REPLY_VAL} chars, need >= $2). Try again."
  done
}
read_hidden "SALLA_CLIENT_ID" 10; CID="$REPLY_VAL"
read_hidden "SALLA_CLIENT_SECRET" 10; SEC="$REPLY_VAL"
read_hidden "SALLA_WEBHOOK_SECRET" 10; WH="$REPLY_VAL"
printf 'SALLA_CLIENT_ID=%s\nSALLA_CLIENT_SECRET=%s\nSALLA_WEBHOOK_SECRET=%s\n' "$CID" "$SEC" "$WH" | ssh -o BatchMode=yes "$SERVER" '
  set -e; cd /opt/control-dashboard
  cp .env ".env.bak-$(date +%Y%m%d-%H%M%S)"
  grep -v "^SALLA_CLIENT_ID=\|^SALLA_CLIENT_SECRET=\|^SALLA_WEBHOOK_SECRET=" .env > .env.new || true
  cat >> .env.new
  chown --reference=".env" .env.new; chmod 600 .env.new
  mv .env.new .env
  systemctl restart control-dashboard; sleep 2
  systemctl is-active control-dashboard
'
```
ملاحظات:
- إذا تغيّر واحد منهم بس، اكتبوا نفس القيمة القديمة للباقي مش ممكن (ما بنعرفها)؛ عدّلوا السكربت ليحدّث المتغيّر المتغيّر فقط.
- `SALLA_APP_ID` غالباً بيضل `196873771` (مش سر): تحققوا من `.env` وعدّلوه يدوياً إذا تغيّر (TODO: تأكيد).
- بعد الإعادة: صفحة «سلة» بداشبورد الستاف (`/salla/`) لازم تعرض الأربع وحدات كلها موجودة (`SALLA_APP_ID`، `SALLA_CLIENT_ID`، `SALLA_CLIENT_SECRET`، `SALLA_WEBHOOK_SECRET`).
- لا تلصقوا القيم بأي شات أو commit أو لقطة شاشة.

### 1.4 اختبارات سريعة بعد النقل (قبل التقديم)
- [ ] `/webhooks/salla/` ما بيرجّع 503 (503 = السر ناقص بالسيرفر).
- [ ] من بوابة سلة: إرسال حدث تجريبي (إن توفّر) أو تركيب/إعادة تركيب التطبيق على متجر الديمو، والتأكد إن `app.store.authorize` وصل وانعمل ربط (`SallaConnection`).
- [ ] توقيع خاطئ يرجّع 401، وتوقيع صحيح 200. إذا كله 401 فالـ webhook secret ما تطابق.
- [ ] الودجت يظهر على واجهة متجر الديمو وبيرد على سؤال، وبطاقة منتج حقيقية.
- [ ] إلغاء التثبيت: الودجت يتوقف (مفتاح `/widget/salla-key/<id>/` يرجّع 404 والمتجر يتعطّل)، ثم إعادة التثبيت تعيد التفعيل. (تم 2026-12-21 قبل النقل؛ **أعيدوه بعد النقل** لأن الملكية والمفاتيح ممكن تكون اختلفت.)
- [ ] مزامنة المنتجات الأولى اشتغلت (`sync_salla` أو الأولية بالخلفية).

---

## 2) حقول القائمة: القيمة بالضبط لكل حقل

> أسماء الحقول بالبوابة ممكن تختلف عن أسمائي هون؛ لو حقل مش موجود بالبوابة اكتبوا ملاحظة. **اللغة**: القيم عربي أو English حسب لغة حقل النموذج.

### 2.1 المعلومات الأساسية
| الحقل | القيمة |
|---|---|
| اسم التطبيق (عربي) | `بيبلو` |
| App name (English) | `PEPLO` |
| الوصف القصير (عربي) | مساعد تسوّق ذكي يقترح المنتجات المناسبة لعملائك ويتيح لهم تجربة الملابس افتراضياً قبل الشراء. |
| Short description (EN) | AI shopping assistant that recommends the right products and lets shoppers try clothes on virtually. |
| الفئة | تطبيق عام / الذكاء الاصطناعي (كما هي مضبوطة بالورقة السابقة؛ TODO: تأكدوا من اسم الفئة الحالي بالنموذج) |
| الموقع الإلكتروني | `https://peplo-ai.com` |
| (بديل إن طلبت البوابة صفحة لكل لغة) | عربي `https://peplo-ai.com/ar/` ، English `https://peplo-ai.com/en/` |
| سياسة الخصوصية | `https://peplo-ai.com/privacy/` |
| شروط الاستخدام | `https://peplo-ai.com/terms/` |
| بريد الدعم | `support@peplo-ai.com` (يستبدل `info@zero2one.sa` القديم) |
| رقم/رابط الدعم أو صفحة مساعدة | TODO (ما في صفحة مساعدة/FAQ بالريبو) |
| اسم الشركة / المطوّر (عربي + EN) | TODO (القيمة بمتغيرات `TERMS_COMPANY_NAME` و`TERMS_COMPANY_NAME_EN` على السيرفر، ما هي مخزّنة بالريبو) |
| الأيقونة | `landing_plan/assets/listing/icon-512.png` (و`icon-1200.png` لو طلبت حجماً أكبر) |

### 2.2 الوصف الكامل (عربي)
```
بيبلو مساعد تسوّق ذكي لمتجرك. يتحدث مع عملائك ويفهم ما يبحثون عنه (المناسبة، اللون، المقاس، الميزانية)، ويقترح عليهم منتجات حقيقية من كتالوج متجرك.

- توصيات ذكية من منتجات متجرك فقط، مع بطاقة المنتج وزر الإضافة للسلة.
- تجربة اللبس الافتراضية: يرفع العميل صورته ويرى المنتج عليه قبل الشراء.
- أكواد الخصم تحت سيطرتك: لا يعرض المساعد خصماً إلا من الأكواد التي تنشئها أنت.
- تقارير للتاجر: المحادثات والمنتجات المقترحة والطلبات التي ساهم بها المساعد.
- تحديث تلقائي للكتالوج: المنتجات والمخزون تتزامن مع متجرك.

كيف يبدأ؟ ثبّت التطبيق فيظهر المساعد في متجرك تلقائياً، بدون تعديل على القالب أو كتابة كود.

بياناتك: نقرأ المنتجات والطلبات (رقم الطلب وقيمته فقط) لتشغيل الخدمة، ولا نطّلع على بيانات الدفع. صور تجربة اللبس لا تُخزَّن على خوادمنا، وتُرسل للمعالجة فقط عبر اتصال مشفّر لمزوّد توليد صور خارجي. التفاصيل في سياسة الخصوصية.
```
(الجملة الأخيرة معدّلة عن الورقة القديمة لتتوافق مع `/privacy/`؛ انظر 3-ج. أُزيل «بدون كود» فقط إذا تبيّن إنو الودجت يحتاج خطوة تفعيل: لا يوجد دليل على ذلك بسلة، الـ snippet بيتركّب تلقائياً.)

### 2.3 Full description (English)
```
PEPLO is an AI shopping assistant for your store. It chats with your shoppers in their own language, understands what they are looking for (occasion, colour, size, budget), and recommends real products from your catalogue.

- Smart recommendations from your own products only, with a product card and an add-to-cart button.
- Virtual try-on: shoppers upload a photo and see the product on themselves before buying.
- Discounts stay in your control: the assistant only offers discounts from codes you create.
- Merchant reports: conversations, recommended products, and orders the assistant contributed to.
- Automatic catalogue sync: products and stock stay in sync with your store.

Getting started: install the app and the assistant appears in your store automatically, with no theme edits or code.

Your data: we read products and orders (order number and total only) to run the service, and never see payment details. Try-on photos are not stored on our servers; they are sent over an encrypted connection to an external image-generation provider for processing only. See the privacy policy for details.
```
(«in their own language» مطابقة لـ `docs/STORE_LISTING_DRAFTS.md`؛ الودجت ثنائي اللغة. لا تضيفوا «dialect» أو «all languages»: المراجعة بتسأل عن الادعاءات. TODO: تأكدوا من لغات الودجت الفعلية من `embed.js`/`apitokens/i18n.py` قبل أي ادعاء إضافي.)

### 2.4 الإعدادات (App Configurations) — تتحقق منها فقط
| الحقل | القيمة |
|---|---|
| النمط | Easy Mode |
| Webhook URL | `https://peplo-ai.com/webhooks/salla/` |
| استراتيجية التحقق | Signature (السر = `SALLA_WEBHOOK_SECRET` بالسيرفر، لا يُكتب بالشات) |
| الأحداث | قائمة 1.1 |
| App Snippet | محتوى `apitokens/static/apitokens/salla_snippet.js` حرفياً، JS صافي بدون HTML |
| الصلاحيات | TODO قرار البند 3-أ |

### 2.5 التسعير (شهرياً، ريال سعودي قبل الضريبة)
الأسماء **بالضبط** (الكود يقرأ `plan_name`، وبعدها السعر كاحتياط):

| اسم الباقة | السعر/شهر (ر.س) | الصور | المحادثات |
|---|---|---|---|
| Free | 0 | 10 | 100 |
| Starter | 55 | 100 | 1,000 |
| Growth | 95 | 300 | 3,000 |
| Pro | 245 | 1,000 | 10,000 |

- المرجع بالدولار (`docs/PRICING.md`): 0 / 14.99 / 24.99 / 64.99. أسعار الريال (55/95/245) **مقترحة** حسب `docs/MANAGEMENT_DECISIONS.md` بند 5 (الحساب المباشر 56.21 / 93.71 / 243.71 بسعر 3.75). TODO: تأكيد صريح من المسؤولة إنها نهائية.
- سلة بتطلب باقة مدفوعة واحدة على الأقل: الثلاث مدفوعة تغطّي الشرط.
- فترة التجربة: **غير معتمدة** (`Free trial`: لا). TODO قرار إدارة قبل تفعيلها.
- Growth «موصى بها»: اختياري.
- لا تذكروا «صور زيادة مدفوعة»: غير مبنية (سقف صارم).
- TODO: الشكل الحقيقي لـ `plan_name` الوارد من سلة للباقات المدفوعة ما انتحقق. أول حدث اشتراك حقيقي (اختبار) نراجع منه السجل، وإذا وصل null أو اسم مختلف نضيف مفاتيح بـ `SALLA_PLAN_QUOTAS` و`SALLA_PLAN_CHAT_QUOTAS` على السيرفر (الكود بيرجع للسعر كاحتياط، `_plan_lookup`).

### 2.6 الشاشات والمرفقات
- حقيقية (من متجر ديمو، 2026-12-21، 1308×593، عربي): `landing_plan/assets/listing/real-salla-storefront-ar.jpg`، `real-salla-chat-open-ar.jpg`، `real-salla-chat-reply-ar.jpg`.
- mockups فقط: `zid-ar-1..3.png` و`zid-en-1..3.png`. الأفضل ما تنرفع للمراجعة بدون استبدال بلقطات حقيقية (بالريبو نفسه مكتوب إنها mockups).
- شاشة الباقات (`shot-shopify-4`) تبيّن ما هو غير مبني لسلة؛ لا ترفعوها.
- TODO: مقاسات وعدد الشاشات المطلوبة ببوابة سلة (غير موثّقة بالريبو؛ تأكدوا من نموذج الرفع).
- TODO: لقطات حقيقية بالإنجليزية إن طلبت البوابة نسخة EN.

### 2.7 ملاحظات للمراجع (Testing / Review notes) — مسودة
اكتبوها بالإنجليزية أو العربية حسب الحقل. لا أرقام ولا ادعاءات بدون دليل:
```
PEPLO installs through Salla Easy Mode. After install, the assistant appears on the storefront automatically through the app snippet (no theme edits).
Test store: <TODO demo store URL>.
1. Install the app. The first product sync runs in the background (about a minute).
2. Open the storefront and click the chat launcher in the corner. Ask for a product, for example a red dress under 500 SAR. Product cards from the store catalogue appear.
3. Virtual try-on: open a clothing product, upload a portrait photo of yourself (use a non-sensitive image) and view the result.
4. Plans: Free, Starter, Growth, Pro (names are used to set the quota).
5. Uninstall: the assistant stops on the storefront. Reinstall re-enables it.
Support: support@peplo-ai.com
```

---

## 3) المطابقة مع المنتج الحالي: القديم والمتعارض + الإصلاحات

### أ) تعارض صلاحيات سلة (الأهم)
- الورقة بتقول الصلاحيات = **المنتجات (قراءة فقط) + البيانات الأساسية (قراءة فقط)**، لكن نص الوصف بيقول «نقرأ الطلبات (رقم الطلب وقيمته)» والكود بيعالج حدث `order.created` (`salla_webhooks.py` `_record_order`) ليربط الطلبات بمحادثات الودجت.
- بدون صلاحية الطلبات، حدث `order.created` غالباً ما بيوصل (TODO: تأكيد من سلة) والتقارير «الطلبات التي ساهم بها المساعد» ما بتشتغل؛ ومع صلاحية الطلبات المراجع بيطلب مبرر.
- **الإصلاح (قرار مالك):** إما (1) إضافة صلاحية قراءة الطلبات + مبرر «ربط الطلب بمحادثة الودجت لتقارير التاجر، رقم الطلب والقيمة فقط»، أو (2) إزالة جملة الطلبات والتقارير من الوصف وإلغاء اشتراك `order.created`. (شوبيفاي أسقط `read_orders` بآخر commit `2f2e8e4`؛ قرروا هل سلة نفس الشي.) TODO: الصلاحية الفعلية المفعّلة حالياً بالبوابة.

### ب) بريد الدعم
- `docs/SALLA_PUBLISH_SHEET.md` قسم 6 ما زال `info@zero2one.sa` (مؤقت). **المعتمد الآن** `support@peplo-ai.com`. غيّروه بالبوابة وبالورقة.
- TODO: تأكدوا إنو `SUPPORT_EMAIL=support@peplo-ai.com` مضبوط بـ `.env` الإنتاج (حسب `qa_reports/shopify_readiness.md` كان لازم يتضبط) وإنو الصندوق بيستقبل فعلاً.

### ج) نص الخصوصية بالوصف
- الوصف القديم: «صور تجربة اللبس لا تُخزَّن على خوادمنا» فقط. سياسة `/privacy/` الحالية بتوضح إنها تُرسل لمزوّد خارجي (قد يُحتفظ بالملفات المولّدة 14 يوماً عنده، ومعالجة ممكن خارج بلد المتسوّق). الوصف لازم ما يناقض السياسة: انعدّل بـ 2.2 و2.3.
- السياسة نفسها بتذكر سلة وزد وشوبيفاي وحذف خلال 30 يوماً. TODO: المراجعة القانونية لـ `/privacy/` و`/terms/` (قرار إدارة بند 4) لسا مفتوحة.

### د) اللغة والموقع
- الموقع صار **إنجليزي افتراضي** عند `/` مع `/ar/` و`/en/`، والودجت ثنائي اللغة (commit `785c65d`). الورقة القديمة بتشاور بس على `https://peplo-ai.com`: صحيح، لكن إذا بوابة سلة بتسمح برابط لكل لغة استخدموا `/ar/` للنسخة العربية.
- إذا الستاف أو المراجع فتح الرابط من جهاز بلغة عربية، تأكدوا إنو الصفحة بتعرض بشكل مقبول (TODO: فحص يدوي `/`, `/ar/`, `/en/`, `/privacy/`, `/terms/`).
- «بلغتهم ولهجتهم» موجودة بمسودة `STORE_LISTING_DRAFTS.md` وغير موجودة بورقة سلة: استُخدمت «بلغتهم» فقط لحد ما نتأكد من اللهجات.

### هـ) ملفات قديمة بالريبو تذكر الدومين القديم
- `docs/SALLA_SETUP.md` فيه `https://control.datarecovery-sa.com/webhooks/salla/` وسنيبت بـ `API_BASE` القديم و«تنبيه الدومين». **قديم**: التبديل تم (2026-12-20، `docs/DOMAIN_SWITCH.md`). الصق من `salla_snippet.js` الحالي فقط، وحدّثوا الملف.
- `docs/PLATFORM_LAUNCH_PLAN.md` (سطر 23 والصف 14) بيقول إن الاشتراكات غير معالَجة بسلة وإن `API_BASE` ثابت بالدومين القديم: غير صحيح الآن (الكود فيه معالجة اشتراكات سلة `app.subscription.*`، commit `bc00b46`، و`API_BASE` صار `peplo-ai.com`).
- `docs/PRICING.md` ("غير مطبّق بعد" بند 2) بيقول «زد بس عندها معالجة اشتراكات»: قديم لسلة.
- `docs/SALLA_PUBLISH_SHEET.md` قسم «ملكية الحساب» بيقول الحساب باسم مؤيد: قديم بعد النقل.

### و) تفاصيل الشركة والإدارة
- TODO: الاسم القانوني (عربي/EN)، القانون الحاكم، ضريبة/سجل تجاري: كلها متغيرات سيرفر أو قرارات (`MANAGEMENT_DECISIONS.md` بنود 2-4)؛ **القيم غير موجودة بالريبو**. تأكدوا إن بيانات الشركة بحساب الشركاء (الهوية، الجوال، البريد) تطابق `/terms/`.
- «الحساب الحالي باسم مؤيد» (ورقة قديمة) و«ما بنقدر ننشئ تطبيق سلة بدون حساب شريك» (بند 7): انحسموا بالنقل.

### ز) الباقات
- أسعار الريال الثلاثة لسا «مقترحة». لا يمنع التقديم تقنياً، لكن تأكدوا قبل الضغط.
- سلة بتعالج الاشتراكات بالكود، لكن اختبار الاشتراك (بدء/تجديد/إلغاء/انتهاء) على متجر تجريبي لسا غير موثّق (`SALLA_SETUP.md` بند 6.3). TODO.

### ح) الشاشات
- معظم الشاشات mockups؛ الحقيقية فقط الثلاث العربية. TODO لقطة حقيقية للوحة التاجر (الريبو بيقول إنها ما لسا تبدّلت من «C» وindigo بالبوابة الحقيقية).

---

## 4) قائمة ما قبل التقديم، وما يخص المالك فقط

### 4.1 قائمة فحص نهائية (قبل الضغط على إرسال)
- [ ] التطبيق ظاهر بحساب الشركة، الهوية موثّقة، والبيانات (اسم الشركة، بريد، جوال) صحيحة.
- [ ] مفاتيح `.env` متطابقة مع البوابة (القسم 1)، `systemctl is-active control-dashboard` = active.
- [ ] `/webhooks/salla/` يرد 200 للتوقيع الصحيح و401 للخاطئ، ولا 503.
- [ ] اختبار كامل على متجر ديمو بعد النقل: تثبيت ← مزامنة ← ودجت ← محادثة ← تجربة لبس ← طلب (لو الصلاحية مفعّلة) ← إلغاء ← إعادة تثبيت.
- [ ] اختبار اشتراك/ترقية/إلغاء (أو قرار موثّق بتأجيله).
- [ ] حقول القائمة (قسم 2) ملصوقة بدقة، مع `support@peplo-ai.com` وبدون `info@zero2one.sa`.
- [ ] قرار الصلاحيات (3-أ) محسوم، والوصف مطابق لها.
- [ ] `/privacy/` و`/terms/` بيفتحوا (200)، و`SUPPORT_EMAIL` والاسم القانوني ظاهرين فيهم.
- [ ] الشاشات حقيقية (أو قرار مالك بقبول mockups)، بدون أرقام أو ادعاءات بلا دليل.
- [ ] الباقات الأربع بأسمائها الدقيقة وبالأسعار المؤكّدة.
- [ ] TODO مغلقة أو مقبولة صراحة (القائمة بالنهاية).
- [ ] تحديث `docs/SALLA_PUBLISH_SHEET.md` و`SALLA_SETUP.md` (بند 3-هـ) بعد التقديم أو قبله حسب رغبتكم.

### 4.2 للمالك فقط (ما بننفّذه نحن/المساعد)
- الدخول بحساب الشركة وتحقق الهوية ورموز التحقق (OTP).
- **الموافقة على شروط سلة** (الزر بيعتبرها موافقة).
- **الضغط على «إرسال للمراجعة» (Submit for review)** وأي تأكيد نهائي.
- إدخال/نسخ المفاتيح بالسكربت المخفي على السيرفر.
- قرارات: الصلاحيات، الأسعار النهائية بالريال، فترة التجربة، الاسم القانوني، المراجعة القانونية.
- الرد على ملاحظات مراجعي سلة بعد التقديم.

---

## TODO المفتوحة (ملخص)
1. هل تغيّرت `CLIENT_ID` / `CLIENT_SECRET` / `WEBHOOK_SECRET` / `APP_ID` بعد النقل؟
2. الصلاحيات الفعلية بالبوابة، وقرار الطلبات (3-أ).
3. اسم الشركة القانوني (AR/EN)، القانون الحاكم، بيانات الشركة بالنموذج.
4. تأكيد `SUPPORT_EMAIL` بالسيرفر وأن الصندوق مستقبِل.
5. تأكيد أسعار الريال (55/95/245) وقرار فترة التجربة.
6. شكل `plan_name` الحقيقي للباقات المدفوعة بسلة.
7. اسم فئة التطبيق الحالي، ومقاسات وعدد الشاشات ببوابة سلة.
8. رابط متجر الديمو لملاحظات المراجع، وصفحة دعم/مساعدة إن لزم.
9. لقطات حقيقية للوحة التاجر ونسخة EN إن لزم.
10. المراجعة القانونية لـ `/privacy/` و`/terms/`.
11. هل توكنات المتاجر المركّبة تبقى صالحة إذا تغيّر الـ secret بعد النقل؟
