# ورقة نشر تطبيق Shopify (جاهزة للنسخ)

> المتطلبات والفجوات: `docs/SHOPIFY_LAUNCH_PLAN.md`. قرار embedded: `docs/SHOPIFY_EMBEDDED_ASSESSMENT.md`.
> **ينقصنا حساب شركاء ببريد الشركة** (الإدارة بتنشئه وبتدعوها Staff). **مهلة:** توكنات منتهية الصلاحية قبل 2027-01-01، وScriptTag بيوقف 2027-03-01 (ما نستخدمه).

## 1) أول ما يتوفر الحساب (خطواتها)
1. Dev Dashboard / Partners ← إنشاء تطبيق، **Public distribution**.
2. App URL = `https://peplo-ai.com/shopify/app/` و Redirect URL = `https://peplo-ai.com/shopify/callback/`.
3. نسخ Client ID وSecret. **ما بنكتبهم بالشات:** تشغيلي هالأمر وتلصقيهم بالمدخل المخفي:
   ```bash
   SERVER=root@<server-ip> bash shopify-app/set_shopify_keys.sh
   ```
4. بملف `shopify-app/shopify.app.toml`: استبدلي `client_id` (أو `shopify app config link`)، وروابط peplo-ai.com مضبوطة أصلاً.
5. `cd shopify-app && shopify app deploy`.
6. تعريف الباقات الأربع (Managed pricing) بالأسماء Free/Starter/Growth/Pro.
7. إنشاء development store، تثبيت، تفعيل الـ app embed «PEPLO AI Assistant» من Theme editor.
8. تفعيل expiring offline tokens (بالتوثيق مفروضة للتطبيقات الجديدة).

## 2) نصوص الإدراج
- **الاسم:** PEPLO
- **المقدمة (≤100 حرف):** `AI shopping assistant: recommends products and lets shoppers try clothes on virtually.` (عدّي الأحرف عند اللصق)
- **الوصف (≤500 حرف):**
  `PEPLO chats with your shoppers, understands what they want (occasion, colour, size, budget) and recommends real products from your catalogue. Shoppers can upload a photo and see the product on themselves before buying. The assistant only offers discount codes you create. Track conversations and recommended products from a merchant dashboard.`
- **الميزات (≤80 حرف لكل سطر):**
  - `Recommends products from your own catalogue only`
  - `Virtual try-on from a shopper's photo`
  - `Offers only discount codes you create`
  - `Merchant dashboard with conversation reports`
- الفئة: AI / Customer support (تحقق من الأسماء الحالية بالنموذج).
- سياسة الخصوصية: `https://peplo-ai.com/privacy/` — الشروط: `https://peplo-ai.com/terms/`
- الأيقونة 1200×1200: `landing_plan/assets/listing/icon-1200.png`
- اللقطات 1600×900 (3-6): `shot-shopify-1..5.png`. **كلها mockups**؛ بدّلي بلقطات حقيقية من dev store. اللقطة 5 بتظهر زر زاوية: تأكدي منها بعد التركيب الفعلي.
- التسعير (قسم Pricing فقط): Free $0 (10 صور/100 محادثة)، Starter $14.99 (100/1,000)، Growth $24.99 (300/3,000)، Pro $64.99 (1,000/10,000)، شهرياً. **لا تذكري الأسعار بالوصف.**
- Demo store URL: رابط الـ development store بعد التثبيت.
- الدعم: إيميل رسمي (بند 1 بالإدارة). **جهة اتصال طوارئ المطور:** اسم + إيميل + جوال (بند 9).

## 3) تعليمات المراجعة (للصق بحقل Review instructions)
```
PEPLO is installed from the Shopify App Store via OAuth. The app opens the merchant's PEPLO dashboard in a new tab (embedded = false: it is not rendered inside the admin iframe; the app URL validates Shopify's HMAC launch parameters).
After install, the shopper-facing assistant is switched on by enabling the app embed "PEPLO AI Assistant" in Online Store > Themes > Customize > App embeds.
Test: open the dev store storefront, click the launcher, ask for a product by colour/budget, and try virtual try-on on a product page (use any portrait photo).
Billing: plans are defined in Managed App Pricing (Free, Starter, Growth, Pro). Mandatory privacy webhooks and app/uninstalled go to /webhooks/shopify/app/.
Contact for review questions: <emergency contact>
```
**المخاطرة:** مراجعة `embedded = false` غير مضمونة. التقييم والبديل (App Bridge shell، 3-5 أيام تقدير) بـ `SHOPIFY_EMBEDDED_ASSESSMENT.md`.

## 4) سكربت الـ screencast (≈ 2-3 دقائق، بالإنجليزي، لازم يظهر التثبيت كامل)
1. صفحة التطبيق بالـ App Store أو رابط التثبيت ← Install ← شاشة الموافقة على الصلاحيات (read products/orders/legal policies) ← Install.
2. الوصول لواجهة PEPLO (التبويب الجديد) ببيانات المتجر.
3. Theme editor ← App embeds ← تفعيل «PEPLO AI Assistant» ← Save.
4. واجهة المتجر: فتح الودجت، سؤال «red dress under 500 SAR»، ظهور بطاقة المنتج وزر الإضافة للسلة.
5. تجربة اللبس: رفع صورة، النتيجة.
6. اختيار الباقة (Billing / Managed pricing) ثم تغييرها.
7. Uninstall من الـ admin ثم تثبيت من جديد (يظهر OAuth أولاً).
- التسجيل بمتجر تطوير، بدون بيانات حقيقية، بدون صوت إلزامي (مع عناوين نصية).

## 5) اختبارات قبل التقديم (على dev store)
- تثبيت، uninstall، reinstall.
- تغيير باقة (test charge) وانعكاسها بالرصيد.
- `shopify app webhook trigger` للمواضيع الثلاثة (`customers/data_request`، `customers/redact`، `shop/redact`) ومعها `app/uninstalled`.
- التحقق من «غير مُختبر» بقسم 5 من `SHOPIFY_LAUNCH_PLAN.md` (صيغة refresh، payload الاشتراك، ترجمات schema).

## 6) قبل التقديم النهائي
موافقتك الصريحة، قرارات الإدارة (1, 8, 9)، مراجعة قانونية لـ `/privacy/` (G11) لتذكر Shopify وحذف خلال 30 يوم.
