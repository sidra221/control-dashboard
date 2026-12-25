from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apitokens import demo_views, landing_views
from apitokens import salla_webhooks, shopify_views, shopify_webhooks, widget_views, woocommerce_plugin_views, woocommerce_webhooks, zid_views, zid_webhooks

admin.site.site_header = settings.PRODUCT_NAME
admin.site.site_title = settings.PRODUCT_NAME
admin.site.index_title = "لوحة التحكم"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apitokens.api_urls")),
    path("woocommerce/connect/start/", woocommerce_plugin_views.connect_start, name="woo-connect-start"),
    path("woocommerce/connect/callback/", woocommerce_plugin_views.connect_callback, name="woo-connect-callback"),
    path("woocommerce/connect/status/", woocommerce_plugin_views.connect_status, name="woo-connect-status"),
    path("woocommerce/connect/disconnect/", woocommerce_plugin_views.connect_disconnect, name="woo-connect-disconnect"),
    path("woocommerce/connect/portal/", woocommerce_plugin_views.connect_portal, name="woo-connect-portal"),
    path("widget/chat/", widget_views.chat, name="widget-chat"),
    path("widget/tryon/", widget_views.tryon, name="widget-tryon"),
    path("widget/event/", widget_views.event, name="widget-event"),
    path("widget/page-product/", widget_views.page_product, name="widget-page-product"),
    path("widget/salla-key/<str:store_id>/", widget_views.salla_store_key, name="widget-salla-key"),
    path("widget/shopify-key/", widget_views.shopify_store_key, name="widget-shopify-key"),
    path("widget/zid-key/", widget_views.zid_store_key, name="widget-zid-key"),
    # webhooks التطبيق العام (خصوصية، uninstall، اشتراكات) — قبل مسار <token> حتى ما يبتلعها.
    path("webhooks/shopify/app/", shopify_webhooks.app_webhook, name="shopify-app-webhook"),
    # Shopify strips the trailing slash from the subscription URI and does not
    # follow redirects, so the no-slash form must answer directly (no 301).
    path("webhooks/shopify/app", shopify_webhooks.app_webhook),
    path("shopify/app/", shopify_views.launch, name="shopify-app"),
    path("shopify/install/", shopify_views.launch, name="shopify-install"),
    path("shopify/callback/", shopify_views.callback, name="shopify-callback"),
    path("shopify/setup/", shopify_views.setup, name="shopify-setup"),
    path("shopify/portal/", shopify_views.portal_entry, name="shopify-portal-entry"),
    path(
        "webhooks/shopify/<str:token>/",
        shopify_webhooks.product_webhook,
        name="shopify-webhook",
    ),
    path(
        "webhooks/woocommerce/<str:token>/",
        woocommerce_webhooks.webhook,
        name="woocommerce-webhook",
    ),
    path("webhooks/salla/", salla_webhooks.webhook, name="salla-webhook"),
    path("zid/install/", zid_views.install, name="zid-install"),
    path("zid/callback/", zid_views.callback, name="zid-callback"),
    path("zid/app/", zid_views.app, name="zid-app"),
    path("zid/app/portal/", zid_views.portal_entry, name="zid-portal-entry"),
    path("robots.txt", landing_views.robots_txt, name="robots"),
    path("sitemap.xml", landing_views.sitemap_xml, name="sitemap"),
    path(".well-known/security.txt", landing_views.security_txt, name="security-txt"),
    path("privacy/", zid_views.privacy, name="privacy"),
    path("terms/", zid_views.terms, name="terms"),
    # الصفحة التسويقية العامة (PEPLO)
    path("welcome/", landing_views.landing, name="landing"),
    path("welcome/v2/", landing_views.landing_v2, name="landing-v2"),
    path("webhooks/zid/app/", zid_webhooks.app_webhook, name="zid-app-webhook"),
    path("webhooks/zid/store/<str:store_id>/<str:event>/", zid_webhooks.store_webhook, name="zid-store-webhook"),
    # متجر الديمو (متجر وهمي لعرض الويدجت) — 404 إذا DEMO_STORE_KEY فاضي
    path("demo/", demo_views.home, name="demo-home"),
    path("demo/products/<str:handle>/", demo_views.product, name="demo-product"),
    path("demo/cart/", demo_views.cart, name="demo-cart"),
    path("demo/checkout/", demo_views.checkout, name="demo-checkout"),
    path("portal/", include("apitokens.portal_urls")),
    # الجذر = الصفحة التسويقية (v2). لوحة الستاف صارت على /dashboard/ (باقي مساراتها بدون تغيير).
    path("", landing_views.landing_root, name="home"),
    path("ar/", landing_views.landing_ar, name="landing-ar"),
    path("en/", landing_views.landing_en, name="landing-en"),
    path("", include("apitokens.urls")),
]
