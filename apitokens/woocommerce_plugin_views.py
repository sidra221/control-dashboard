"""نقاط السيرفر لإضافة ووردبريس (PEPLO AI Assistant).

التدفق (self-service، بدون ما الستاف يحط مفاتيح):
  1. الإضافة -> POST /woocommerce/connect/start/  {site_url, secret}
     بنسجّل طلب ربط (state عشوائي + بصمة السر) وبنرجّع state.
  2. الإضافة بتفتح /wc-auth/v1/authorize بالمتجر (user_id=state) والتاجر بيوافق.
  3. WooCommerce -> POST /woocommerce/connect/callback/  (المفاتيح + user_id=state)
     منتحقق من المفاتيح بالمتجر نفسه، وبننشئ/بنحدّث التاجر والربط وبنبلّش المزامنة.
  4. الإضافة -> POST /woocommerce/connect/status/  {site_url, secret}  بتاخد مفتاح الودجت.
  5. زر "افتح لوحتك" -> POST /woocommerce/connect/portal/  {site_url, secret}  بيرجّع رابط دخول البوابة.
  6. إلغاء التفعيل/الحذف -> POST /woocommerce/connect/disconnect/  {site_url, secret}.

الأمان: الـ callback ما بيمرق بدون state من الخطوة 1 (استعمال مرة وحدة، صلاحية ساعة)،
والمفاتيح لازم تنجح بقراءة المتجر نفسه (assert_public_host ضد SSRF)، والحالة/الفصل بيحتاجوا
سر الإضافة (بنقارن بصمته بزمن ثابت).
"""
import hashlib
import json
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import portal_auth
from .models import ApiToken, MerchantAccount, Product, WooCommerceConnection, WooConnectRequest
from .services import woocommerce as woocommerce_service
from .woocommerce_webhooks import start_initial_sync

logger = logging.getLogger(__name__)

REQUEST_TTL = timedelta(hours=1)
MAX_PENDING_REQUESTS = 2000
MIN_SECRET_LENGTH = 32


def _hash_secret(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _payload(request):
    """JSON أو form (WooCommerce بيبعت JSON لـ callback_url، الإضافة بتبعت JSON)."""
    if request.content_type and "json" in request.content_type:
        try:
            data = json.loads(request.body or b"{}")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}
    return request.POST.dict()


def _error(code, status=400):
    return JsonResponse({"ok": False, "error": code}, status=status)


def _verified_connection(data):
    """الربط يلي رابطه وسر الإضافة صحيحين، أو None."""
    site_url = woocommerce_service.normalize_site_url(data.get("site_url", ""))
    secret = str(data.get("secret") or "")
    if not site_url or len(secret) < MIN_SECRET_LENGTH:
        return None
    connection = (
        WooCommerceConnection.objects.filter(site_url=site_url).select_related("merchant").first()
    )
    if connection is None or not connection.plugin_secret_hash:
        return None
    if not secrets.compare_digest(connection.plugin_secret_hash, _hash_secret(secret)):
        return None
    return connection


def _callback_url(merchant):
    return f"{settings.SITE_BASE_URL}/webhooks/woocommerce/{merchant.token}/"


@csrf_exempt
@require_POST
def connect_start(request):
    data = _payload(request)
    site_url = woocommerce_service.normalize_site_url(data.get("site_url", ""))
    secret = str(data.get("secret") or "")
    if not site_url:
        return _error("https_required")
    if len(secret) < MIN_SECRET_LENGTH or len(secret) > 128:
        return _error("bad_secret")
    try:
        woocommerce_service.assert_public_host(site_url)
    except woocommerce_service.WooCommerceError:
        return _error("host_not_allowed")

    WooConnectRequest.objects.filter(created_at__lt=timezone.now() - REQUEST_TTL).delete()
    if WooConnectRequest.objects.count() >= MAX_PENDING_REQUESTS:
        return _error("busy", status=429)
    state = secrets.token_urlsafe(32)
    WooConnectRequest.objects.create(
        state=state, site_url=site_url, secret_hash=_hash_secret(secret),
    )
    return JsonResponse({
        "ok": True,
        "state": state,
        "callback_url": f"{settings.SITE_BASE_URL}/woocommerce/connect/callback/",
    })


@csrf_exempt
@require_POST
def connect_callback(request):
    data = _payload(request)
    state = str(data.get("user_id") or "")
    consumer_key = str(data.get("consumer_key") or "").strip()
    consumer_secret = str(data.get("consumer_secret") or "").strip()
    if not state or not consumer_key or not consumer_secret:
        return _error("missing_fields")

    # استعمال مرة وحدة: بنحذف الطلب أولاً (حتى لو فشل التحقق ما بينعاد استعماله).
    with transaction.atomic():
        pending = WooConnectRequest.objects.select_for_update().filter(state=state).first()
        if pending is None or pending.created_at < timezone.now() - REQUEST_TTL:
            if pending is not None:
                pending.delete()
            return _error("invalid_state", status=403)
        site_url, secret_hash = pending.site_url, pending.secret_hash
        pending.delete()

    candidate = WooCommerceConnection(
        site_url=site_url, consumer_key=consumer_key, consumer_secret=consumer_secret,
    )
    try:
        woocommerce_service.assert_public_host(site_url)
        info = woocommerce_service.get_store_info(candidate)
    except woocommerce_service.WooCommerceError:
        logger.warning("woo_plugin_callback_keys_rejected site=%s", site_url)
        return _error("keys_rejected", status=502)

    with transaction.atomic():
        connection = (
            WooCommerceConnection.objects.select_for_update()
            .filter(site_url=site_url).select_related("merchant").first()
        )
        if connection is None:
            host = site_url.split("://", 1)[-1]
            merchant = ApiToken.objects.create(
                label=host[:120],
                image_quota=settings.WOO_DEFAULT_IMAGE_QUOTA,
                chat_quota=settings.WOO_DEFAULT_CHAT_QUOTA,
                currency=info.get("currency") or "SAR",
            )
            connection = WooCommerceConnection(merchant=merchant, site_url=site_url)
        connection.consumer_key = consumer_key
        connection.consumer_secret = consumer_secret
        connection.plugin_secret_hash = secret_hash
        connection.is_active = True
        connection.save()
        merchant = connection.merchant
        # إعادة التفعيل ما بتلغي إيقاف الإدارة.
        if not merchant.is_active and not merchant.suspended_by_staff:
            merchant.is_active = True
            merchant.save(update_fields=["is_active"])
        connection_pk, callback = connection.pk, _callback_url(merchant)
        transaction.on_commit(lambda: start_initial_sync(connection_pk, callback))
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def connect_status(request):
    connection = _verified_connection(_payload(request))
    if connection is None:
        return JsonResponse({"ok": True, "connected": False})
    merchant = connection.merchant
    return JsonResponse({
        "ok": True,
        "connected": bool(connection.is_active and merchant.is_active),
        "store_key": merchant.token,
        "synced": connection.last_synced_at is not None,
        "product_count": Product.objects.filter(merchant=merchant).count(),
    })


@csrf_exempt
@require_POST
def connect_disconnect(request):
    connection = _verified_connection(_payload(request))
    if connection is None:
        return _error("not_found", status=404)
    merchant = connection.merchant
    # أفضل محاولة: نحذف الـ webhooks يلي سجّلناها (مهلة قصيرة، الأخطاء بتنتجاهل).
    woocommerce_service.delete_webhooks(connection, _callback_url(merchant))
    with transaction.atomic():
        Product.objects.filter(merchant=merchant).exclude(external_id="").delete()
        connection.delete()
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def connect_portal(request):
    """زر "افتح لوحتك" بالإضافة: متل زد، صاحب المتجر بيوصل لبوابته مباشرة. بلا حساب بعد ←
    دعوة جديدة (رابط دخول لمرة وحدة)، عنده حساب ← صفحة الدخول."""
    connection = _verified_connection(_payload(request))
    if connection is None or not connection.is_active or not connection.merchant.is_active:
        return _error("not_found", status=404)
    merchant = connection.merchant
    if MerchantAccount.objects.filter(merchant=merchant).exists():
        path = reverse("portal:login")
    else:
        path = reverse("portal:enter", kwargs={"key": portal_auth.generate_portal_key(merchant)})
    return JsonResponse({"ok": True, "url": f"{settings.SITE_BASE_URL}{path}"})
