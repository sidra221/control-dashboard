# PEPLO store-listing images

Generated 2026-12-18 from repo assets (logo `landing_plan/assets/identity/peplo-logo.png`, try-on previews `landing_plan/assets/tryon/preview-*.jpg`, brand colours teal #477571 / cream #FBF1E1 / wine #4F132B, portal + widget CSS indigo UI). Untracked on purpose.

**All screenshots are MOCKUPS (HTML re-creations of the real portal/widget UI, rendered with headless Chrome), not real captures.** Replace with real captures from a demo/test store before submission if the store reviewer requires it. Content is the repo demo store ("متجر الأناقة" / "Elegance Store", /demo catalogue: red corset dress 339 SAR was 399, Hawaiian shirt 79 SAR). Dashboard numbers are all zeros (the portal's real empty state) - no invented metrics. English chat text is my translation of the Arabic sample. Each screenshot carries a small "Sample: demo store" tag; crop it off if you do not want it.

| File | Size | Store field | Alt text EN / AR |
|---|---|---|---|
| icon-1200.png | 1200x1200 | App icon (Shopify 1200x1200; Zid/Salla large icon) | PEPLO logo, a gold classical bust on teal / شعار PEPLO: تمثال نصفي ذهبي على خلفية تركوازية |
| icon-512.png | 512x512 | App icon (smaller size, Zid/Salla/Shopify if asked) | same |
| shot-shopify-1.png | 1600x900 | Shopify screenshot 1: virtual try-on on a product | A shopper's photo and the red dress on her after try-on, beside the product page / صورة الزبونة وبعدها الفستان الأحمر عليها بجانب صفحة المنتج |
| shot-shopify-2.png | 1600x900 | Shopify screenshot 2: AI chat answering a customer | Chat recommending a red dress within a 500 SAR budget, then answering a delivery question / محادثة تقترح فستاناً ضمن ميزانية 500 ريال ثم تجيب عن سؤال التوصيل |
| shot-shopify-3.png | 1600x900 | Shopify screenshot 3: merchant dashboard overview | Merchant dashboard with try-on and conversation stats (empty state) / لوحة التاجر بإحصاءات التجارب والمحادثات (حالة فارغة) |
| shot-shopify-4.png | 1600x900 | Shopify screenshot 4: plan and usage | Try-on credit 10 of 10 and the Free, Starter, Growth, Pro plans / رصيد 10 من 10 والباقات Free وStarter وGrowth وPro |
| shot-shopify-5.png | 1600x900 | Shopify screenshot 5: widget on a storefront | Storefront with the assistant chat open from the corner launcher / واجهة المتجر والمساعد مفتوح من زر الزاوية |
| zid-ar-1.png, zid-en-1.png | 1280x720 | Zid / Salla screenshot 1: try-on | as shot-shopify-1 |
| zid-ar-2.png, zid-en-2.png | 1280x720 | Zid / Salla screenshot 2: chat | as shot-shopify-2 (plus three feature callouts) |
| zid-ar-3.png, zid-en-3.png | 1280x720 | Zid / Salla screenshot 3: dashboard | as shot-shopify-3 |

Zid and Salla share the same files (named zid-*; copy/rename for Salla). Arabic ones are RTL.

## Notes
- The docs give no pixel specs for Zid/Salla; 1280x720 follows the brief. Check the portals' upload forms (Salla/Zid sizes and counts) at submission.
- Plan screen shows the approved Dec 2026 pricing (docs/PRICING.md). Shopify Billing and Salla plans are not implemented, so do not submit that screen until pricing/billing is decided.
- Dashboard/portal header uses the PEPLO mark; the real portal still shows a "C" mark and indigo theme.
- Widget uses the real widget's indigo colours, not brand teal/wine.
- Shopify shot 5 shows a corner launcher; docs say the Shopify install is not yet a theme extension, so confirm the claim before submitting.

## Real Salla captures (2026-12-21, demo store, 1308x593)
Taken after the uninstall/reinstall test, from the demo store storefront (real widget, brand colours, Arabic). No customer data; the chat is a test question.
- `real-salla-storefront-ar.jpg`: storefront with the PEPLO launcher.
- `real-salla-chat-open-ar.jpg`: widget open with the greeting.
- `real-salla-chat-reply-ar.jpg`: reply with a real product card from the store catalogue.
Small size (1308x593): enough for Salla (no pixel spec found in the docs); Shopify needs 1600x900, so keep the Shopify mockups until real Shopify captures exist.
