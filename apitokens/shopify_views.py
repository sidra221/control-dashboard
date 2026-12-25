"""تطبيق Shopify العام: رابط التطبيق (App URL) ← OAuth (authorization code, توكن منتهي)
← callback ← لوحة التاجر. غير embedded (embedded=false بـ shopify.app.toml)؛ التحقق من
هوية التاجر بتوقيع HMAC للرابط اللي بتبعته Shopify. التفاصيل: docs/SHOPIFY_LAUNCH_PLAN.md"""

import logging
import secrets
import threading

from django.conf import settings
from django.db import connection as db_connection
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET

from . import portal_auth
from .models import MerchantAccount, ShopifyConnection
from .services import shopify as shopify_service

logger = logging.getLogger(__name__)

STATE_SESSION_KEY = "shopify_oauth_state"
SHOP_SESSION_KEY = "shopify_oauth_shop"
CONNECTION_SESSION_KEY = "shopify_connection_id"


def _error(request, code, status):
    return render(request, "apitokens/shopify_app.html", {"error": code}, status=status)


def _redirect_uri(request):
    return f"{settings.SITE_BASE_URL}/shopify/callback/"


def _checked_shop(request):
    """بيرجّع (shop, None) أو (None, response). لازم التطبيق يكون مضبوط والرابط موقّع."""
    if not shopify_service.is_configured():
        return None, _error(request, "not_configured", 503)
    shop = request.GET.get("shop", "").strip().lower()
    if not shopify_service.is_valid_shop_domain(shop):
        return None, _error(request, "invalid", 400)
    if not shopify_service.verify_query_hmac(request.META.get("QUERY_STRING", ""), settings.SHOPIFY_API_SECRET):
        return None, _error(request, "invalid", 400)
    return shop, None


@require_GET
def launch(request):
    """App URL (وكمان /shopify/install/): Shopify بتفتحه بعد التثبيت أو من لوحة التاجر.
    تاجر مثبّت ← لوحته. غير مثبّت أو توكنه سقط ← OAuth (Shopify بتتخطى الموافقة إذا الصلاحيات ممنوحة)."""
    shop, error = _checked_shop(request)
    if error:
        return error
    connection = ShopifyConnection.objects.filter(shop_domain=shop, is_active=True).exclude(refresh_token="").first()
    if connection is not None:
        request.session[CONNECTION_SESSION_KEY] = connection.pk
        return redirect("shopify-portal-entry")
    state = secrets.token_urlsafe(24)
    request.session[STATE_SESSION_KEY] = state
    request.session[SHOP_SESSION_KEY] = shop
    return redirect(shopify_service.authorize_url(shop, state, _redirect_uri(request)))


@require_GET
def callback(request):
    shop, error = _checked_shop(request)
    if error:
        return error
    expected_state = request.session.pop(STATE_SESSION_KEY, None)
    expected_shop = request.session.pop(SHOP_SESSION_KEY, None)
    state = request.GET.get("state", "")
    if not expected_state or not secrets.compare_digest(expected_state, state) or expected_shop != shop:
        return _error(request, "state", 400)
    code = request.GET.get("code", "")
    if not code:
        return _error(request, "denied", 400)
    try:
        connection = shopify_service.complete_installation(shop, code)
    except shopify_service.ShopifyError:
        logger.exception("shopify_installation_failed shop=%s", shop)
        return _error(request, "exchange", 502)
    already_set_up = getattr(connection, "was_already_active", False) and connection.last_synced_at is not None
    if not already_set_up:
        start_initial_sync(connection.pk)
    request.session[CONNECTION_SESSION_KEY] = connection.pk
    # تثبيت جديد ← صفحة "فعّل الودجت" أولاً (الـ app embed ما بيشتغل لحاله)، وبعدها اللوحة
    return redirect("shopify-portal-entry" if already_set_up else "shopify-setup")


@require_GET
def setup(request):
    """بعد أول تثبيت: خطوة تفعيل الـ app embed بالثيم (Shopify ما بتفعّلها تلقائياً) ثم زر للوحة."""
    connection = ShopifyConnection.objects.filter(
        pk=request.session.get(CONNECTION_SESSION_KEY), is_active=True
    ).first()
    if connection is None:
        return _error(request, "session", 400)
    shop = connection.shop_domain
    activate_url = (
        f"https://{shop}/admin/themes/current/editor?context=apps"
        f"&activateAppId={settings.SHOPIFY_CLIENT_ID}/peplo_embed"
    )
    return render(
        request,
        "apitokens/shopify_setup.html",
        {"shop": shop, "activate_url": activate_url, "dashboard_url": "/shopify/portal/"},
    )


@require_GET
def portal_entry(request):
    """بعد التثبيت: لوحة المتجر. بلا حساب ← دعوة جديدة لنفس المتجر (نفس منطق زد)،
    عنده حساب ← صفحة الدخول. الدعوة ما بترجع إلا لمتصفح صاحب الجلسة."""
    connection = (
        ShopifyConnection.objects.filter(pk=request.session.get(CONNECTION_SESSION_KEY), is_active=True)
        .select_related("merchant")
        .first()
    )
    if connection is None or not connection.merchant.is_active:
        return _error(request, "session", 400)
    merchant = connection.merchant
    if MerchantAccount.objects.filter(merchant=merchant).exists():
        return redirect("portal:login")
    return redirect("portal:enter", key=portal_auth.generate_portal_key(merchant))


def start_initial_sync(connection_pk):
    """أول مزامنة (webhooks المنتجات/الطلبات + الكتالوج) بالخلفية حتى ما يستنى التاجر."""
    threading.Thread(target=_initial_sync, args=(connection_pk,), daemon=True).start()


def _initial_sync(connection_pk):
    try:
        from .services import catalog as catalog_service

        connection = ShopifyConnection.objects.select_related("merchant").get(pk=connection_pk)
        token = shopify_service.get_access_token(connection)
        callback_url = f"{settings.SITE_BASE_URL}/webhooks/shopify/{connection.merchant.token}/"
        shopify_service.register_webhooks(connection.shop_domain, token, callback_url)
        count = catalog_service.sync_shopify(connection.merchant, connection)
        logger.info("shopify_initial_sync shop=%s products=%s", connection.shop_domain, count)
    except Exception:  # noqa: BLE001 — خيط بالخلفية، أي خطأ لازم ينسجّل بس
        logger.exception("shopify_initial_sync_failed connection=%s", connection_pk)
    finally:
        db_connection.close()
