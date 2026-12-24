"""ترجمات واجهة الداشبورد (عربي/إنجليزي). قاموس بسيط بدون gettext —
كافي لعدد محدود من الصفحات الداخلية، وما بيحتاج أدوات بناء إضافية.
"""

LANGUAGES = ("ar", "en")
DEFAULT_LANGUAGE = "en"
# اللغة الاحتياطية للنصوص: كل مفتاح عنده نص عربي دايماً.
_TEXT_FALLBACK = "ar"

TRANSLATIONS = {
    # ===== base.html =====
    "admin_back": {"ar": "رجوع للوحة الأدمن ←", "en": "Back to admin ←"},
    "copied": {"ar": "تم النسخ ✓", "en": "Copied ✓"},

    # ===== dashboard.html =====
    "dashboard_title": {"ar": "توكنات kie.ai", "en": "kie.ai Tokens"},
    "dashboard_sub": {"ar": "إدارة توكنات العملاء وحدود الاستهلاك", "en": "Manage client tokens and usage limits"},
    "stat_total": {"ar": "إجمالي التوكنات", "en": "Total tokens"},
    "stat_active": {"ar": "فعّالة حالياً", "en": "Currently active"},
    "stat_images_used": {"ar": "صورة مُستهلكة", "en": "Images used"},
    "new_token_prefix": {"ar": "التوكن تبع \"", "en": "Token for \""},
    "new_token_suffix": {"ar": "\" — انسخه وابعتو للمستخدم:", "en": "\" — copy it and send it to the user:"},
    "copy": {"ar": "نسخ", "en": "Copy"},
    "generate_new_token": {"ar": "توليد توكن جديد", "en": "Generate new token"},
    "label_client_name": {"ar": "اسم العميل / المتجر", "en": "Client / store name"},
    "placeholder_client_name": {"ar": "مثلاً: سوبرماركت الأمل", "en": "e.g. Al-Amal Supermarket"},
    "label_image_quota": {"ar": "عدد الصور المسموح", "en": "Allowed image quota"},
    "label_period": {"ar": "كل فترة", "en": "Every period"},
    "generate_token_btn": {"ar": "توليد توكن", "en": "Generate token"},
    "current_tokens": {"ar": "التوكنات الحالية", "en": "Current tokens"},
    "th_name": {"ar": "الاسم", "en": "Name"},
    "th_token": {"ar": "التوكن", "en": "Token"},
    "th_quota": {"ar": "عدد الصور المسموح", "en": "Image quota"},
    "th_period": {"ar": "الفترة", "en": "Period"},
    "th_used": {"ar": "المستخدم حالياً", "en": "Used now"},
    "th_status": {"ar": "الحالة", "en": "Status"},
    "th_created": {"ar": "تاريخ الإنشاء", "en": "Created at"},
    "th_catalog": {"ar": "الكتالوج", "en": "Catalog"},
    "th_discounts": {"ar": "الخصومات", "en": "Discounts"},
    "status_active": {"ar": "فعّال", "en": "Active"},
    "status_inactive": {"ar": "موقوف", "en": "Stopped"},
    "shopify_connected": {"ar": "Shopify ✓", "en": "Shopify ✓"},
    "shopify_connect_link": {"ar": "ربط Shopify", "en": "Connect Shopify"},
    "btn_stop": {"ar": "إيقاف", "en": "Stop"},
    "btn_activate": {"ar": "تفعيل", "en": "Activate"},
    "empty_tokens": {"ar": "ما في توكنات لسا — ولّد أول توكن من الفورم فوق", "en": "No tokens yet — generate the first one from the form above"},

    # ===== catalog.html =====
    "catalog_title_prefix": {"ar": "كتالوج ", "en": "Catalog "},
    "catalog_sub": {"ar": "إدارة منتجات هالتاجر لمحرّك الترشيح", "en": "Manage this merchant's products for the recommendation engine"},
    "shopify_link_short": {"ar": "ربط Shopify ←", "en": "Connect Shopify ←"},
    "back_to_tokens": {"ar": "رجوع للتوكنات ←", "en": "Back to tokens ←"},
    "upload_new_catalog": {"ar": "رفع كتالوج جديد", "en": "Upload a new catalog"},
    "upload_note": {
        "ar": "رفع ملف جديد بيعوّض كل المنتجات الحالية لهالتاجر. الأعمدة المطلوبة: sku, title, description, price, image_url, product_url, category, tags",
        "en": "Uploading a new file replaces all of this merchant's current products. Required columns: sku, title, description, price, image_url, product_url, category, tags",
    },
    "csv_file": {"ar": "ملف CSV", "en": "CSV file"},
    "upload_replace_btn": {"ar": "رفع واستبدال الكتالوج", "en": "Upload and replace catalog"},
    "current_products_prefix": {"ar": "المنتجات الحالية", "en": "Current products"},
    "th_product": {"ar": "المنتج", "en": "Product"},
    "th_category": {"ar": "الفئة", "en": "Category"},
    "th_price": {"ar": "السعر", "en": "Price"},
    "th_tags": {"ar": "الوسوم", "en": "Tags"},
    "empty_products": {"ar": "ما في منتجات لسا — ارفع ملف الكتالوج فوق", "en": "No products yet — upload the catalog file above"},

    "store_info_title": {"ar": "معلومات المتجر للمساعد", "en": "Store info for the assistant"},
    "store_info_note": {
        "ar": "الشحن والتوصيل، الإرجاع والاستبدال، دليل المقاسات، طرق الدفع — المساعد بيجاوب الزبون منها بدل ما يقول ما بعرف. لو المتجر مربوط بـ Shopify وهالخانة فاضية، بتتعبّى لحالها من سياسات المتجر.",
        "en": "Shipping and delivery, returns and exchanges, size guide, payment methods — the assistant answers customers from this instead of saying it doesn't know. If the store is connected to Shopify and this is empty, it's filled from the store's policies.",
    },
    "currency_label": {"ar": "العملة", "en": "Currency"},
    "store_info_label": {"ar": "المعلومات", "en": "Information"},
    "store_info_placeholder": {"ar": "مثلاً: التوصيل خلال 2-4 أيام داخل المدينة، الإرجاع خلال 14 يوم...", "en": "e.g. Delivery in 2-4 days within the city, returns within 14 days..."},
    "save_btn": {"ar": "حفظ", "en": "Save"},
    "msg_store_info_saved": {"ar": "تم حفظ معلومات المتجر", "en": "Store info saved"},
    "size_chart_title": {"ar": "جدول المقاسات", "en": "Size chart"},
    "size_chart_note": {
        "ar": "يستخدمه المساعد لترشيح المقاس المناسب من طول العميل ووزنه وخصره. سطر لكل مقاس بالصيغة: المقاس، الطول (سم)، الوزن (كغ)، الخصر (سم)، مثل: M, 158-170, 55-66, 68-76. ضع «-» لأي قياس غير معروف. اترك الفئة فارغة ليكون الجدول عاماً لكل المنتجات. عند عدم وجود جدول يستخدم المساعد جدولاً قياسياً تقريبياً.",
        "en": "The assistant uses it to recommend a size from the shopper's height, weight and waist. One line per size: size, height (cm), weight (kg), waist (cm), e.g. M, 158-170, 55-66, 68-76. Use \"-\" for an unknown measure. Leave the category empty for a chart that applies to all products. Without a chart the assistant uses an approximate standard chart.",
    },
    "size_chart_category_label": {"ar": "الفئة (اختياري)", "en": "Category (optional)"},
    "size_chart_label": {"ar": "المقاسات", "en": "Sizes"},
    "size_chart_all": {"ar": "كل المنتجات", "en": "All products"},
    "size_chart_delete": {"ar": "حذف", "en": "Delete"},
    "msg_size_chart_saved": {"ar": "تم حفظ جدول المقاسات", "en": "Size chart saved"},
    "msg_size_chart_deleted": {"ar": "تم حذف جدول المقاسات", "en": "Size chart deleted"},
    "err_size_chart_invalid": {"ar": "صيغة غير صحيحة في %(where)s", "en": "Invalid format at %(where)s"},
    "err_size_chart_empty": {"ar": "أدخل مقاساً واحداً على الأقل", "en": "Enter at least one size"},

    # ===== shopify_connect.html =====
    "shopify_page_title_prefix": {"ar": "ربط Shopify — ", "en": "Connect Shopify — "},
    "shopify_page_sub": {"ar": "كتالوج حي يتحدّث لحاله من متجر Shopify الحقيقي", "en": "A live catalog that updates itself from the real Shopify store"},
    "manual_catalog_link": {"ar": "الكتالوج اليدوي ←", "en": "Manual catalog ←"},
    "current_status": {"ar": "الحالة الحالية", "en": "Current status"},
    "status_connected": {"ar": "مربوط", "en": "Connected"},
    "last_sync_prefix": {"ar": "آخر مزامنة: ", "en": "Last sync: "},
    "never_synced": {"ar": "ما صارت مزامنة لسا", "en": "Not synced yet"},
    "synced_products_count_prefix": {"ar": " — عدد المنتجات المتزامنة حالياً: ", "en": " — currently synced products: "},
    "sync_now": {"ar": "مزامنة الآن", "en": "Sync now"},
    "disconnect": {"ar": "فصل الربط", "en": "Disconnect"},
    "disconnect_confirm": {
        "ar": "متأكد؟ هاد بيفصل الربط الحي (المنتجات الحالية بتضل متل ما هي لحد ما ترفع كتالوج يدوي جديد أو تعيد الربط).",
        "en": "Are you sure? This disconnects the live sync (current products stay as they are until you upload a new manual catalog or reconnect).",
    },
    "update_connection": {"ar": "تحديث بيانات الربط", "en": "Update connection details"},
    "connect_shopify_store": {"ar": "ربط متجر Shopify", "en": "Connect a Shopify store"},
    "shopify_setup_note": {
        "ar": (
            "<strong>متجر جديد (الطريقة الحالية من 2026):</strong><br>"
            "1) افتح <code>dev.shopify.com</code> بنفس حساب صاحب المتجر وأنشئ تطبيق (Create app).<br>"
            "2) بالإعدادات فعّل الصلاحيات: <code>read_products</code> (إجباري)، "
            "<code>read_orders</code> (لقياس الطلبات اللي جابها المساعد)، و<code>read_legal_policies</code> (لسياسات الشحن والإرجاع).<br>"
            "3) اعمل Release للنسخة، وبعدين Install app على المتجر.<br>"
            "4) من Settings انسخ الـ <strong>Client ID</strong> والـ <strong>Client secret</strong> وحطهم تحت.<br>"
            "<strong>متجر قديم عنده Custom App قبل 2026:</strong> حط الـ Admin API access token بدل الـ Client ID، "
            "والـ API secret key بخانة الـ Secret."
        ),
        "en": (
            "<strong>New store (the current method since 2026):</strong><br>"
            "1) Open <code>dev.shopify.com</code> with the store owner's account and create an app.<br>"
            "2) In its settings enable the scopes <code>read_products</code> (required), "
            "<code>read_orders</code> (to measure orders the assistant brought in) and <code>read_legal_policies</code> (shipping/return policies).<br>"
            "3) Release the version, then Install the app on the store.<br>"
            "4) From Settings copy the <strong>Client ID</strong> and <strong>Client secret</strong> into the form below.<br>"
            "<strong>Older store with a pre-2026 Custom App:</strong> put the Admin API access token instead of the Client ID, "
            "and the API secret key in the Secret field."
        ),
    },
    "shop_domain_label": {"ar": "نطاق المتجر", "en": "Shop domain"},
    "client_id_label": {"ar": "Client ID", "en": "Client ID"},
    "access_token_label": {"ar": "أو: Admin API Access Token (تطبيق قديم)", "en": "Or: Admin API Access Token (legacy app)"},
    "api_secret_label": {"ar": "Client secret / API secret key", "en": "Client secret / API secret key"},
    "update_resync_btn": {"ar": "تحديث وإعادة مزامنة", "en": "Update and resync"},
    "connect_sync_btn": {"ar": "ربط ومزامنة", "en": "Connect and sync"},

    # ===== woocommerce_connect.html =====
    "woo_page_title_prefix": {"ar": "ربط WooCommerce — ", "en": "Connect WooCommerce — "},
    "woo_page_sub": {"ar": "كتالوج حي يتحدّث لحاله من متجر WooCommerce (ووردبريس) الحقيقي", "en": "A live catalog that updates itself from the real WooCommerce (WordPress) store"},
    "connect_woo_store": {"ar": "ربط متجر WooCommerce", "en": "Connect a WooCommerce store"},
    "woo_setup_note": {
        "ar": (
            "<strong>مفاتيح الـ REST API (يسويها صاحب المتجر من لوحة ووردبريس):</strong><br>"
            "1) روح على <code>WooCommerce ← الإعدادات ← متقدم ← REST API</code> واضغط <strong>إضافة مفتاح</strong>.<br>"
            "2) الصلاحيات لازم تكون <strong>قراءة/كتابة (Read/Write)</strong> — الكتابة مطلوبة بس لتسجيل الـ webhooks "
            "اللي بتحدّث الكتالوج لحظياً وبتقيس الطلبات؛ بدونها بتضل المزامنة بالـ cron بس.<br>"
            "3) انسخ الـ <strong>Consumer key</strong> والـ <strong>Consumer secret</strong> وحطهم تحت (بيظهروا مرة وحدة).<br>"
            "<strong>شروط:</strong> المتجر لازم يكون على <code>https</code>، والـ Permalinks بإعدادات ووردبريس مش على Plain، "
            "وجدار الحماية (Cloudflare/Wordfence) ما يحجب سيرفرنا.<br>"
            "<strong>الودجت:</strong> التاجر بيضيف سطر الـ <code>&lt;script&gt;</code> للموقع (مثلاً بإضافة WPCode أو من ملف footer الثيم)."
        ),
        "en": (
            "<strong>REST API keys (created by the store owner in the WordPress admin):</strong><br>"
            "1) Go to <code>WooCommerce → Settings → Advanced → REST API</code> and click <strong>Add key</strong>.<br>"
            "2) Permissions must be <strong>Read/Write</strong> — write is only needed to register the webhooks "
            "that keep the catalog live and measure orders; without it only the cron sync works.<br>"
            "3) Copy the <strong>Consumer key</strong> and <strong>Consumer secret</strong> into the form below (shown only once).<br>"
            "<strong>Requirements:</strong> the store must use <code>https</code>, Permalinks in WordPress must not be set to Plain, "
            "and a firewall (Cloudflare/Wordfence) must not block our server.<br>"
            "<strong>Widget:</strong> the merchant adds the <code>&lt;script&gt;</code> line to the site (e.g. with the WPCode plugin or the theme footer)."
        ),
    },
    "woo_site_url_label": {"ar": "رابط المتجر", "en": "Store URL"},
    "woo_consumer_key_label": {"ar": "Consumer key", "en": "Consumer key"},
    "woo_consumer_secret_label": {"ar": "Consumer secret", "en": "Consumer secret"},
    "woocommerce_connected": {"ar": "WooCommerce ✓", "en": "WooCommerce ✓"},
    "woocommerce_connect_link": {"ar": "ربط WooCommerce", "en": "Connect WooCommerce"},

    # ===== salla.html =====
    "salla_page_title": {"ar": "تطبيق سلة", "en": "Salla app"},
    "salla_page_sub": {
        "ar": "تُضاف المتاجر تلقائياً عند تثبيت التاجر للتطبيق من متجر تطبيقات سلة",
        "en": "Stores are added automatically when a merchant installs the app from the Salla App Store",
    },
    "salla_link": {"ar": "تطبيق سلة ←", "en": "Salla app ←"},
    "salla_connected": {"ar": "سلة ✓", "en": "Salla ✓"},
    "salla_config_title": {"ar": "إعدادات التطبيق على الخادم", "en": "App settings on the server"},
    "salla_config_note": {
        "ar": "تُضبط هذه القيم في ملف ‎.env على الخادم، وتُنسخ من بوابة شركاء سلة (portal.salla.partners).",
        "en": "Set these in the server's .env file, copied from the Salla Partners Portal (portal.salla.partners).",
    },
    "salla_config_set": {"ar": "مضبوط", "en": "Set"},
    "salla_config_missing": {"ar": "غير مضبوط", "en": "Missing"},
    "salla_portal_title": {"ar": "ما يُلصق في بوابة الشركاء", "en": "What to paste in the Partners Portal"},
    "salla_webhook_label": {
        "ar": "رابط الإشعارات (Webhook URL)، مع استراتيجية الأمان Signature:",
        "en": "Webhook URL, with the Signature security strategy:",
    },
    "salla_snippet_label": {
        "ar": "سكربت التطبيق (App Snippet)، يوضع قبل نهاية ‎<body>:",
        "en": "App Snippet, placed before the end of <body>:",
    },
    "salla_stores_title": {"ar": "المتاجر المرتبطة", "en": "Connected stores"},
    "salla_no_stores": {
        "ar": "لا توجد متاجر مرتبطة بعد. يظهر المتجر هنا فور تثبيت التاجر للتطبيق.",
        "en": "No connected stores yet. A store appears here as soon as a merchant installs the app.",
    },
    "th_store": {"ar": "المتجر", "en": "Store"},
    "th_salla_id": {"ar": "رقم التاجر في سلة", "en": "Salla merchant ID"},
    "th_connected_at": {"ar": "تاريخ الربط", "en": "Connected"},
    "th_last_sync": {"ar": "آخر مزامنة", "en": "Last sync"},
    "th_products": {"ar": "المنتجات", "en": "Products"},
    "salla_never_synced": {"ar": "لم تتم بعد", "en": "Not yet"},
    "salla_status_uninstalled": {"ar": "أُلغي التثبيت", "en": "Uninstalled"},
    "msg_salla_resync_success": {"ar": "تمت المزامنة: %(count)s منتج", "en": "Synced: %(count)s products"},
    "err_salla_resync_failed": {"ar": "تعذّرت المزامنة: %(exc)s", "en": "Sync failed: %(exc)s"},

    # ===== zid.html =====
    "zid_page_title": {"ar": "تطبيق زد", "en": "Zid app"},
    "zid_page_sub": {
        "ar": "تُضاف المتاجر تلقائياً عند تفعيل التاجر للتطبيق من متجر تطبيقات زد",
        "en": "Stores are added automatically when a merchant activates the app from the Zid App Market",
    },
    "zid_link": {"ar": "تطبيق زد ←", "en": "Zid app ←"},
    "zid_connected": {"ar": "زد ✓", "en": "Zid ✓"},
    "zid_config_note": {
        "ar": "تُضبط هذه القيم في ملف ‎.env على الخادم. المعرّف والسر من بوابة شركاء زد (General settings ← API keys)، وسر الإشعارات قيمة عشوائية نختارها نحن.",
        "en": "Set these in the server's .env file. The client ID and secret come from the Zid Partner Dashboard (General settings → API keys); the webhook secret is a random value we choose.",
    },
    "zid_portal_title": {"ar": "ما يُدخل في بوابة شركاء زد", "en": "What to enter in the Zid Partner Dashboard"},
    "zid_webhook_header_note": {
        "ar": "في تبويب Webhooks أضف ترويسة مخصصة باسم %(header)s وقيمتها سر الإشعارات (ZID_WEBHOOK_SECRET)، واشترك في أحداث التثبيت وإلغائه وجميع أحداث الاشتراك.",
        "en": "In the Webhooks tab add a custom header named %(header)s whose value is the webhook secret (ZID_WEBHOOK_SECRET), and subscribe to the install, uninstall and all subscription events.",
    },
    "zid_snippet_label": {
        "ar": "السكربت (Custom Snippets في General settings):",
        "en": "Snippet (Custom Snippets under General settings):",
    },
    "zid_no_stores": {
        "ar": "لا توجد متاجر مفعّلة بعد. يظهر المتجر هنا فور تفعيل التاجر للتطبيق.",
        "en": "No activated stores yet. A store appears here as soon as a merchant activates the app.",
    },
    "th_zid_store_id": {"ar": "رقم المتجر في زد", "en": "Zid store ID"},
    "th_plan": {"ar": "الباقة", "en": "Plan"},
    "zid_no_plan": {"ar": "بلا باقة", "en": "No plan"},
    "zid_plan_ended": {"ar": "منتهية", "en": "Ended"},
    "zid_status_uninstalled": {"ar": "أُلغي التفعيل", "en": "Deactivated"},
    "msg_zid_resync_success": {"ar": "تمت المزامنة: %(count)s منتج", "en": "Synced: %(count)s products"},
    "err_zid_resync_failed": {"ar": "تعذّرت المزامنة: %(exc)s", "en": "Sync failed: %(exc)s"},

    # ===== discount_codes.html =====
    "discounts_link_short": {"ar": "أكواد الخصم ←", "en": "Discount codes ←"},
    "discounts_title_prefix": {"ar": "أكواد خصم — ", "en": "Discount codes — "},
    "discounts_sub": {"ar": "أكواد يقدر المساعد الذكي يعرضها على زبون قرّر يشتري", "en": "Codes the AI assistant can offer a customer who's decided to buy"},
    "add_discount_code": {"ar": "إضافة كود خصم", "en": "Add a discount code"},
    "discount_code_label": {"ar": "الكود", "en": "Code"},
    "discount_description_label": {"ar": "الوصف", "en": "Description"},
    "discount_description_placeholder": {"ar": "مثلاً: خصم 10% على كل المنتجات", "en": "e.g. 10% off everything"},
    "add_discount_btn": {"ar": "إضافة", "en": "Add"},
    "current_discount_codes": {"ar": "الأكواد الحالية", "en": "Current codes"},
    "th_code": {"ar": "الكود", "en": "Code"},
    "th_description": {"ar": "الوصف", "en": "Description"},
    "empty_discount_codes": {"ar": "ما في أكواد خصم لسا — ضيف أول كود من الفورم فوق", "en": "No discount codes yet — add the first one from the form above"},

    # ===== conversations.html =====
    "conversations_link_short": {"ar": "المحادثات والمبيعات ←", "en": "Conversations & sales ←"},
    "conversations_title_prefix": {"ar": "المحادثات — ", "en": "Conversations — "},
    "conversations_sub": {"ar": "شو عم يحكي المساعد مع الزبائن، وقديش عم يبيع", "en": "What the assistant tells customers, and how much it sells"},
    "last_30_days": {"ar": "آخر 30 يوم", "en": "Last 30 days"},
    "stat_conversations": {"ar": "محادثة", "en": "Conversations"},
    "stat_with_recommendation": {"ar": "انعرض فيها منتج", "en": "Showed a product"},
    "stat_tryons": {"ar": "تجربة لبس", "en": "Try-ons"},
    "stat_purchase_intent": {"ar": "ضغطة شراء / سلة", "en": "Buy / cart clicks"},
    "stat_orders": {"ar": "طلب فعلي", "en": "Real orders"},
    "stat_revenue": {"ar": "مبيعات من المساعد", "en": "Sales from the assistant"},
    "recent_conversations": {"ar": "آخر المحادثات", "en": "Recent conversations"},
    "messages_count_suffix": {"ar": "رسالة", "en": "messages"},
    "products_shown_suffix": {"ar": "منتج انعرض", "en": "products shown"},
    "empty_conversations": {"ar": "ما في محادثات لسا", "en": "No conversations yet"},

    # ===== tryon_stats.html =====
    "tryon_stats_link_short": {"ar": "إحصائيات التجربة ←", "en": "Try-on stats ←"},
    "tryon_stats_btn": {"ar": "إحصائيات التجربة", "en": "Try-on stats"},
    "tryon_stats_title_prefix": {"ar": "إحصائيات التجربة — ", "en": "Try-on statistics — "},
    "tryon_stats_sub": {
        "ar": "قديش جرّب الزبائن، وكم طلب نتج عن التجربة",
        "en": "How much shoppers try on, and how many orders follow",
    },
    "tryon_tab_overview": {"ar": "نظرة عامة", "en": "Overview"},
    "tryon_tab_activity": {"ar": "النشاط", "en": "Activity"},
    "tryon_tabs_label": {"ar": "أقسام الصفحة", "en": "Page sections"},
    "tryon_filter_range": {"ar": "الفترة", "en": "Period"},
    "tryon_range_7": {"ar": "آخر 7 أيام", "en": "Last 7 days"},
    "tryon_range_30": {"ar": "آخر 30 يوم", "en": "Last 30 days"},
    "tryon_range_period": {"ar": "فترة الاشتراك الحالية", "en": "Current billing period"},
    "tryon_filter_window": {"ar": "نافذة الربط بالطلب", "en": "Attribution window"},
    "tryon_window_7": {"ar": "7 أيام", "en": "7 days"},
    "tryon_window_14": {"ar": "14 يوم", "en": "14 days"},
    "tryon_window_30": {"ar": "30 يوم", "en": "30 days"},
    "tryon_filter_product": {"ar": "المنتج", "en": "Product"},
    "tryon_filter_all_products": {"ar": "كل المنتجات", "en": "All products"},
    "tryon_filter_shoppers": {"ar": "الزبائن", "en": "Shoppers"},
    "tryon_shoppers_all": {"ar": "كل الزبائن", "en": "All shoppers"},
    "tryon_shoppers_identified": {"ar": "المعرّفين فقط", "en": "Identified only"},
    "tryon_apply_btn": {"ar": "تطبيق", "en": "Apply"},
    "tryon_stat_total": {"ar": "إجمالي التجارب", "en": "Total try-ons"},
    "tryon_stat_unique": {"ar": "زبون جرّب", "en": "Unique shoppers"},
    "tryon_stat_per_shopper": {"ar": "تجربة لكل زبون", "en": "Try-ons per shopper"},
    "tryon_stat_revenue": {"ar": "مبيعات منسوبة للتجربة", "en": "Attributed revenue"},
    "tryon_stat_orders_line": {"ar": "طلب منسوب للتجربة", "en": "attributed orders"},
    "tryon_stat_failed_line": {"ar": "تجربة فاشلة", "en": "failed try-ons"},
    "tryon_revenue_note": {
        "ar": "بنحسب الطلب (بقيمته الكاملة) إذا الزبون جرّب أي منتج خلال النافذة المحددة قبل ما يشتري.",
        "en": "An order counts (at its full value) when the shopper tried on any product within the chosen window before buying.",
    },
    "tryon_chart_title": {"ar": "التجارب والطلبات يومياً", "en": "Daily try-ons and orders"},
    "tryon_chart_aria": {
        "ar": "مخطط يومي: أعمدة التجارب وخط الطلبات المنسوبة",
        "en": "Daily chart: try-on bars and an attributed-orders line",
    },
    "tryon_chart_empty": {"ar": "ما في تجارب بهالفترة لسا", "en": "No try-ons in this period yet"},
    "tryon_legend_tryons": {"ar": "تجارب", "en": "Try-ons"},
    "tryon_legend_orders": {"ar": "طلبات منسوبة", "en": "Attributed orders"},
    "tryon_top_products_title": {"ar": "أكثر المنتجات تجربة", "en": "Most tried-on products"},
    "tryon_th_product": {"ar": "المنتج", "en": "Product"},
    "tryon_th_tryons": {"ar": "التجارب", "en": "Try-ons"},
    "tryon_th_orders": {"ar": "الطلبات", "en": "Orders"},
    "tryon_no_orders_badge": {"ar": "بلا طلبات", "en": "No orders"},
    "tryon_no_orders_hint": {
        "ar": "جرّبوه كتير وما اشتراه حدا — ممكن يكون في مشكلة بالسعر أو المقاس أو الصورة",
        "en": "Tried on a lot but nobody bought it — may signal a price, size or photo problem",
    },
    "tryon_top_products_empty": {"ar": "ما في منتجات انجرّبت بهالفترة", "en": "No products were tried on in this period"},
    "tryon_activity_title": {"ar": "آخر التجارب", "en": "Recent try-ons"},
    "tryon_th_time": {"ar": "الوقت", "en": "Time"},
    "tryon_th_status": {"ar": "الحالة", "en": "Status"},
    "tryon_th_shopper": {"ar": "الزبون", "en": "Shopper"},
    "tryon_status_success": {"ar": "نجحت", "en": "Success"},
    "tryon_status_failed": {"ar": "فشلت", "en": "Failed"},
    "tryon_ordered_badge": {"ar": "اشترى", "en": "Ordered"},
    "tryon_activity_empty": {"ar": "ما في تجارب مطابقة للفلاتر", "en": "No try-ons match these filters"},

    # ===== view messages (views.py) =====
    "err_label_required": {"ar": "لازم تكتب اسم للتعريف", "en": "You must enter a name"},
    "err_quota_invalid": {"ar": "عدد الصور لازم يكون رقم أكبر من صفر", "en": "Image quota must be a number greater than zero"},
    "err_period_invalid": {"ar": "فترة غير صحيحة", "en": "Invalid period"},
    "msg_token_created": {"ar": "تم إنشاء التوكن — انسخه وابعتو للمستخدم", "en": "Token created — copy it and send it to the user"},
    "err_csv_required": {"ar": "لازم تختار ملف CSV", "en": "You must choose a CSV file"},
    "msg_catalog_replaced": {"ar": "تم استبدال الكتالوج بنجاح", "en": "Catalog replaced successfully"},
    "err_file_utf8": {"ar": "الملف لازم يكون UTF-8", "en": "The file must be UTF-8"},
    "err_missing_columns": {"ar": "أعمدة ناقصة بالملف: %(missing)s", "en": "Missing columns in file: %(missing)s"},
    "err_row_missing_field": {"ar": "سطر %(row)s: sku أو title أو image_url ناقص", "en": "Row %(row)s: sku, title, or image_url is missing"},
    "err_row_bad_price": {"ar": "سطر %(row)s: السعر '%(price)s' مش رقم صحيح", "en": "Row %(row)s: price '%(price)s' is not a valid number"},
    "err_empty_csv": {"ar": "الملف ما فيه ولا صف منتج", "en": "The file has no product rows"},
    "msg_shopify_disconnected": {"ar": "تم فصل الربط مع Shopify", "en": "Disconnected from Shopify"},
    "msg_woo_disconnected": {"ar": "تم فصل الربط مع WooCommerce", "en": "Disconnected from WooCommerce"},
    "warn_woo_revoke_keys": {"ar": "حُذفت منتجات WooCommerce المتزامنة والـ Webhooks المسجّلة لدى المتجر (قدر الإمكان). يُرجى إبلاغ التاجر بإلغاء مفاتيح REST API من لوحة ووردبريس: WooCommerce ← الإعدادات ← متقدم ← REST API.", "en": "Synced WooCommerce products and the webhooks registered on the store were removed (best effort). Please ask the merchant to revoke the REST API keys in WordPress admin: WooCommerce → Settings → Advanced → REST API."},
    "msg_woo_sync_started": {"ar": "حُفظ الربط، وبدأت مزامنة الكتالوج وتسجيل الـ Webhooks في الخلفية. حدّث الصفحة بعد بضع دقائق للاطلاع على وقت آخر مزامنة وعدد المنتجات.", "en": "Connection saved. The catalog sync and webhook registration have started in the background — refresh this page in a few minutes to see the last sync time and product count."},
    "woo_sync_in_progress": {"ar": "المزامنة الأولى قيد التنفيذ في الخلفية، حدّث الصفحة بعد قليل.", "en": "The first sync is running in the background — refresh the page shortly."},
    "woo_disconnect_confirm": {"ar": "هل أنت متأكد؟ سيُفصل الربط، وتُحذف منتجات WooCommerce المتزامنة من الكتالوج، والـ Webhooks المسجّلة لدى المتجر. يبقى الكتالوج اليدوي كما هو.", "en": "Are you sure? This disconnects the store, removes the synced WooCommerce products from the catalog and the webhooks registered on the store. The manual catalog is kept."},
    "err_woo_missing_fields": {"ar": "لازم تعبي رابط المتجر والـ Consumer key والـ Consumer secret", "en": "Fill in the store URL, the Consumer key and the Consumer secret"},
    "err_woo_https": {"ar": "رابط المتجر لازم يكون صحيح وبـ https (مفاتيح الـ API ما بتشتغل على http)", "en": "The store URL must be valid and use https (API keys don't work over http)"},
    "err_no_connection_to_resync": {"ar": "ما في ربط حالياً مشان نعيد المزامنة", "en": "No connection exists to resync"},
    "msg_resync_success": {"ar": "تمت إعادة المزامنة بنجاح", "en": "Resynced successfully"},
    "err_missing_connect_fields": {"ar": "لازم تعبي نطاق المتجر، الـ Secret، والـ Client ID (أو الـ Access Token لتطبيق قديم)", "en": "Fill in the shop domain, the secret, and the Client ID (or the Access Token for a legacy app)"},
    "warn_no_orders_scope": {"ar": "الربط تم، بس التطبيق ما عنده صلاحية read_orders — ما رح نقدر نقيس الطلبات اللي جابها المساعد", "en": "Connected, but the app lacks the read_orders scope — orders brought in by the assistant can't be measured"},
    "msg_connect_sync_success": {"ar": "تم الربط والمزامنة الأولى بنجاح — الكتالوج هلأ حي", "en": "Connected and synced successfully — the catalog is now live"},
    "err_connect_sync_partial": {"ar": "تم حفظ الربط بس صار خطأ أثناء التسجيل/المزامنة: %(exc)s", "en": "Connection saved, but an error occurred during registration/sync: %(exc)s"},
    "err_discount_code_required": {"ar": "لازم تكتب الكود", "en": "You must enter the code"},
    "msg_discount_code_added": {"ar": "تم إضافة كود الخصم", "en": "Discount code added"},

    # ===== period choices (ApiToken.Period) =====
    "period_daily": {"ar": "يومياً", "en": "Daily"},
    "period_weekly": {"ar": "أسبوعياً", "en": "Weekly"},
    "period_monthly": {"ar": "شهرياً", "en": "Monthly"},

    # ===== store_settings.html + dashboard search (staff store controls) =====
    "store_settings_btn": {"ar": "الإعدادات", "en": "Settings"},
    "store_settings_title_prefix": {"ar": "إعدادات المتجر: ", "en": "Store settings: "},
    "store_settings_sub": {"ar": "تعديل الرصيد والفترة والعملة وحدّ التجارب لكل متسوّق", "en": "Edit the quota, period, currency and per-shopper limit"},
    "store_settings_form_title": {"ar": "بيانات المتجر", "en": "Store details"},
    "store_settings_label": {"ar": "اسم المتجر", "en": "Store name"},
    "store_settings_quota": {"ar": "عدد الصور المسموح به في كل فترة", "en": "Images allowed per period"},
    "store_settings_chat_quota": {"ar": "عدد المحادثات المسموح به في كل فترة", "en": "Chats allowed per period"},
    "store_settings_chat_quota_note": {"ar": "0 = بلا سقف.", "en": "0 = unlimited."},
    "store_settings_period": {"ar": "مدة الفترة", "en": "Period length"},
    "store_settings_period_note": {"ar": "يسري تغيير مدة الفترة على الفترة الحالية، إذ يُحسب موعد التجديد من بداية الفترة.", "en": "A new period length applies to the current period: the renewal date is counted from the period start."},
    "store_settings_currency": {"ar": "رمز العملة", "en": "Currency code"},
    "store_settings_currency_help": {"ar": "ثلاثة أحرف لاتينية وفق معيار ISO 4217، مثل SAR أو USD، ويجوز تركه فارغاً.", "en": "Three Latin letters per ISO 4217, e.g. SAR or USD. May be left empty."},
    "store_settings_per_shopper": {"ar": "الحدّ الأقصى للتجارب لكل متسوّق خلال 24 ساعة", "en": "Max try-ons per shopper per 24 hours"},
    "store_settings_unlimited": {"ar": "بلا حدّ", "en": "Unlimited"},
    "store_settings_store_info": {"ar": "معلومات المتجر للمساعد", "en": "Store information for the assistant"},
    "store_settings_store_info_help": {"ar": "الشحن والإرجاع والاستبدال وطرق الدفع، ويعتمد عليها المساعد في الردّ على المتسوّقين.", "en": "Shipping, returns, exchanges and payment methods. The assistant relies on this when answering shoppers."},
    "store_settings_save": {"ar": "حفظ التغييرات", "en": "Save changes"},
    "store_settings_usage_title": {"ar": "استهلاك الفترة الحالية", "en": "Current period usage"},
    "store_settings_usage_line": {"ar": "المستهلَك: {used} من {quota}، والمتبقي: {remaining}", "en": "Used: {used} of {quota}, remaining: {remaining}"},
    "store_settings_period_start": {"ar": "بداية الفترة الحالية:", "en": "Current period started:"},
    "store_settings_period_ends": {"ar": "موعد التجديد:", "en": "Renews on:"},
    "store_settings_period_expired": {"ar": "انتهت الفترة، وستتجدّد تلقائياً عند أول استخدام.", "en": "The period has ended and will renew automatically on next use."},
    "store_settings_topup_title": {"ar": "إضافة صور إلى الفترة الحالية", "en": "Add images to this period"},
    "store_settings_topup_help": {"ar": "يُعيد هذا الإجراء العدد المحدّد من الصور المستهلَكة إلى رصيد الفترة الحالية فقط، دون تعديل الرصيد الدوري، ولا يتجاوز عدد الصور المستهلَكة في هذه الفترة.", "en": "Credits the given number of already-used images back to the current period only. The recurring quota is not changed, and the credit cannot exceed the images used this period."},
    "store_settings_topup_amount": {"ar": "عدد الصور", "en": "Number of images"},
    "store_settings_topup_btn": {"ar": "إضافة إلى الفترة الحالية", "en": "Add to this period"},
    "store_settings_new_period_title": {"ar": "بدء فترة جديدة الآن", "en": "Start a new period now"},
    "store_settings_new_period_help": {"ar": "يُصفَّر الاستهلاك وتبدأ فترة جديدة كاملة اعتباراً من هذه اللحظة.", "en": "Resets usage to zero and starts a full new period from this moment."},
    "store_settings_new_period_btn": {"ar": "بدء فترة جديدة", "en": "Start new period"},
    "store_settings_new_period_confirm": {"ar": "هل تريد تصفير الاستهلاك وبدء فترة جديدة الآن؟ لا يمكن التراجع عن هذا الإجراء.", "en": "Reset usage and start a new period now? This cannot be undone."},
    "store_settings_msg_saved": {"ar": "حُفظت إعدادات المتجر.", "en": "Store settings saved."},
    "store_settings_msg_unchanged": {"ar": "لم تُجرَ أي تغييرات.", "en": "No changes were made."},
    "store_settings_msg_topup_done": {"ar": "أُضيفت {n} صورة إلى رصيد الفترة الحالية.", "en": "Added {n} images to the current period."},
    "store_settings_msg_topup_capped": {"ar": "طُلبت إضافة {requested} صورة، غير أن الحدّ الأقصى المتاح هو عدد الصور المستهلَكة في هذه الفترة ({n}).", "en": "{requested} images were requested, but the credit is capped at the images used this period ({n})."},
    "store_settings_msg_new_period": {"ar": "بدأت فترة جديدة وصُفِّر الاستهلاك.", "en": "A new period has started and usage was reset."},
    "store_settings_err_label_required": {"ar": "يجب إدخال اسم المتجر.", "en": "The store name is required."},
    "store_settings_err_label_too_long": {"ar": "يجب ألا يتجاوز اسم المتجر {n} حرفاً.", "en": "The store name must be at most {n} characters."},
    "store_settings_err_quota": {"ar": "يجب أن يكون عدد الصور عدداً صحيحاً بين 1 و{max}.", "en": "The image quota must be a whole number between 1 and {max}."},
    "store_settings_err_chat_quota": {"ar": "يجب أن يكون عدد المحادثات عدداً صحيحاً بين 0 و{max} (0 = بلا سقف).", "en": "The chat quota must be a whole number between 0 and {max} (0 = unlimited)."},
    "store_settings_err_period": {"ar": "الفترة المختارة غير صالحة.", "en": "The selected period is not valid."},
    "store_settings_err_currency": {"ar": "يجب أن يتكوّن رمز العملة من ثلاثة أحرف لاتينية، مثل SAR، أو أن يُترك فارغاً.", "en": "The currency code must be three Latin letters, such as SAR, or left empty."},
    "store_settings_err_per_shopper": {"ar": "قيمة حدّ التجارب لكل متسوّق غير صالحة.", "en": "The per-shopper limit is not a valid choice."},
    "store_settings_err_store_info_too_long": {"ar": "يجب ألا تتجاوز معلومات المتجر {n} حرف.", "en": "Store information must be at most {n} characters."},
    "store_settings_err_topup_amount": {"ar": "يجب أن يكون عدد الصور عدداً صحيحاً بين 1 و{max}.", "en": "The number of images must be a whole number between 1 and {max}."},
    "store_settings_err_topup_nothing_used": {"ar": "لا توجد صور مستهلَكة في الفترة الحالية لإعادتها إلى الرصيد.", "en": "No images have been used this period, so there is nothing to credit back."},
    "store_settings_err_topup_period_expired": {"ar": "انتهت الفترة الحالية وسيتجدّد رصيدها كاملاً عند أول استخدام، ولذا لم تُضَف أي صور.", "en": "The current period has ended and its full quota renews on next use, so nothing was added."},
    "stores_search_label": {"ar": "البحث في المتاجر", "en": "Search stores"},
    "stores_search_placeholder": {"ar": "ابحث بالاسم أو ببداية التوكن", "en": "Search by name or token prefix"},
    "stores_filter_label": {"ar": "الحالة", "en": "Status"},
    "stores_filter_all": {"ar": "جميع المتاجر", "en": "All stores"},
    "stores_filter_active": {"ar": "الفعّالة", "en": "Active"},
    "stores_filter_inactive": {"ar": "الموقوفة", "en": "Inactive"},
    "stores_search_btn": {"ar": "بحث", "en": "Search"},
    "stores_search_clear": {"ar": "إلغاء التصفية", "en": "Clear filter"},
    "stores_search_empty": {"ar": "لا توجد متاجر مطابقة لمعايير البحث.", "en": "No stores match your search."},
}


# نصوص بوابة التاجر بملفات منفصلة حتى ما تنخلط مع نصوص الإدارة.
from .i18n_portal import PORTAL_TRANSLATIONS  # noqa: E402
from .i18n_portal_admin import PORTAL_ADMIN_TRANSLATIONS  # noqa: E402

TRANSLATIONS.update(PORTAL_TRANSLATIONS)
TRANSLATIONS.update(PORTAL_ADMIN_TRANSLATIONS)


def get_translations(lang):
    if lang not in LANGUAGES:
        lang = DEFAULT_LANGUAGE
    return {key: values.get(lang, values.get(DEFAULT_LANGUAGE, values[_TEXT_FALLBACK])) for key, values in TRANSLATIONS.items()}


def t(key, lang):
    if lang not in LANGUAGES:
        lang = DEFAULT_LANGUAGE
    entry = TRANSLATIONS.get(key, {})
    return entry.get(lang, entry.get(DEFAULT_LANGUAGE, entry.get(_TEXT_FALLBACK, key)))


def _accept_language_choice(header):
    """أول لغة مدعومة (ar/en) بترتيب الـ q بالـ Accept-Language، أو None."""
    ranked = []
    for pos, part in enumerate((header or "")[:500].split(",")):
        pieces = part.strip().split(";")
        tag = pieces[0].strip().lower()
        if not tag:
            continue
        q = 1.0
        for param in pieces[1:]:
            name, _, val = param.strip().partition("=")
            if name.strip().lower() == "q":
                try:
                    q = float(val)
                except ValueError:
                    q = 0.0
        primary = tag.split("-")[0]
        if q > 0 and primary in LANGUAGES:
            ranked.append((-q, pos, primary))
    return min(ranked)[2] if ranked else None


def detect_language(request, default=None):
    """session['lang'] (اختيار صريح) -> Accept-Language (ar/en) -> DEFAULT_LANGUAGE (en)."""
    session = getattr(request, "session", None)
    if session is not None:
        lang = session.get("lang")
        if lang in LANGUAGES:
            return lang
    meta = getattr(request, "META", None) or {}
    return _accept_language_choice(meta.get("HTTP_ACCEPT_LANGUAGE", "")) or (default or DEFAULT_LANGUAGE)
