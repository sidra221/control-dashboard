# ورقة معالج نشر تطبيق سلة (جاهزة للنسخ)

> مصدر النصوص: `docs/STORE_LISTING_DRAFTS.md` (وصف) و`docs/PRICING.md` (باقات). الأسعار بالريال مسودة قابلة للتعديل (USD 0/14.99/24.99/64.99 × 3.75). اللقطات الحقيقية: `landing_plan/assets/listing/` (`real-salla-chat-ar.jpg` حقيقية، والباقي mockups).
> سلة بتطلب **التحقق من هوية** صاحب حساب الشركاء قبل أول نشر. يتم من الحساب نفسه.

## 1) المعلومات الأساسية
- الاسم: عربي «بيبلو» / English `PEPLO`
- الوصف القصير (عربي): مساعد تسوّق ذكي يقترح المنتجات المناسبة لعملائك ويتيح لهم تجربة الملابس افتراضياً قبل الشراء.
- Short (EN): AI shopping assistant that recommends the right products and lets shoppers try clothes on virtually.
- الفئة: تطبيق عام / الذكاء الاصطناعي (مضبوطة)
- الموقع: https://peplo-ai.com
- الخصوصية: https://peplo-ai.com/privacy/ — الشروط: https://peplo-ai.com/terms/
- الأيقونة: مرفوعة (512×512).

## 2) الوصف الكامل (عربي)
بيبلو مساعد تسوّق ذكي لمتجرك. يتحدث مع عملائك ويفهم ما يبحثون عنه (المناسبة، اللون، المقاس، الميزانية)، ويقترح عليهم منتجات حقيقية من كتالوج متجرك.

- **توصيات ذكية** من منتجات متجرك فقط، مع بطاقة المنتج وزر الإضافة للسلة.
- **تجربة اللبس الافتراضية:** يرفع العميل صورته ويرى المنتج عليه قبل الشراء.
- **أكواد الخصم تحت سيطرتك:** لا يعرض المساعد خصماً إلا من الأكواد التي تنشئها أنت.
- **تقارير للتاجر:** المحادثات والمنتجات المقترحة والطلبات التي ساهم بها المساعد.
- **تحديث تلقائي للكتالوج:** المنتجات والمخزون تتزامن مع متجرك.

**كيف يبدأ؟** ثبّت التطبيق فيظهر المساعد في متجرك تلقائياً، بدون تعديل على القالب أو كتابة كود.

**بياناتك:** نقرأ المنتجات والطلبات (رقم الطلب وقيمته فقط) لتشغيل الخدمة، ولا نطّلع على بيانات الدفع. صور تجربة اللبس لا تُخزَّن على خوادمنا. التفاصيل في سياسة الخصوصية.

## 3) Full description (English)
PEPLO is an AI shopping assistant for your store. It chats with your shoppers, understands what they are looking for (occasion, colour, size, budget), and recommends real products from your catalogue.

- **Smart recommendations** from your own products only, with a product card and an add-to-cart button.
- **Virtual try-on:** shoppers upload a photo and see the product on themselves before buying.
- **Discounts stay in your control:** the assistant only offers discounts from codes you create.
- **Merchant reports:** conversations, recommended products, and orders the assistant contributed to.
- **Automatic catalogue sync:** products and stock stay in sync with your store.

**Getting started:** install the app and the assistant appears in your store automatically — no theme edits or code.

**Your data:** we read products and orders (order number and total only) to run the service, and never see payment details. Try-on photos are not stored on our servers.

## 4) الإعدادات (App Configurations) — مضبوطة مسبقاً
- Easy Mode، الـ webhook: `https://peplo-ai.com/webhooks/salla/` (توقيع).
- صلاحيات: المنتجات (قراءة فقط) + البيانات الأساسية (قراءة فقط).
- Snippet «PEPLO Widget Loader» قبل `</body>`.

## 5) التسعير (4 باقات، مجانية + 3 مدفوعة، شهرياً)
سلة بتطلب باقة مدفوعة واحدة على الأقل. الأسماء **بالضبط** (الكود بيقرأها بالاسم):

| الاسم | السعر/شهر (ر.س مسودة) | USD | الصور | المحادثات |
|---|---|---|---|---|
| Free | 0 | 0 | 10 | 100 |
| Starter | 55 | 14.99 | 100 | 1,000 |
| Growth | 95 | 24.99 | 300 | 3,000 |
| Pro | 245 | 64.99 | 1,000 | 10,000 |

- Growth تُعلَّم «موصى بها» (اختياري). فترة التجربة: **ما نعتمدها قبل قرار الإدارة**.
- ملاحظة: التحقق من شكل `plan_name` الحقيقي للباقات المدفوعة ما تم بعد (الكود يقرأ الاسم ثم يرجع للسعر).

## 6) التواصل
- بريد الدعم: `info@zero2one.sa` (مؤقت، ينتظر قرار الإدارة).

## 7) قبل الإرسال النهائي (لازم موافقتك)
- موافقة شروط سلة (الزر بيعتبرها).
- قرارات الإدارة (`MANAGEMENT_DECISIONS.md`): البريد، الاسم القانوني، مراجعة الشروط والخصوصية.
- اختبار إلغاء التثبيت (لسا).
- وصف المراجعة: لا تضيفوا أرقام أو ادعاءات بدون دليل.

## ملكية الحساب
الحساب الحالي باسم مؤيد. لو بدكم حساب شركاء ببريد الشركة: يفتح الحساب ويتحقق من هويته، ثم **نقل التطبيق** (قائمة ⋮ بصفحة التطبيق ← «نقل التطبيق»). ما اختبرنا النقل، فنتأكد إن مفاتيح التطبيق والـ webhook تضل نفسها أو نعيد لصقها بالسيرفر.
