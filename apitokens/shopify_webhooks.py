import json
import logging
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import ApiToken, Conversation, Product
from .services import shopify as shopify_service

logger = logging.getLogger(__name__)

# Shopify بتعيد إرسال نفس الإشعار (نفس X-Shopify-Webhook-Id) لو ما وصلها 200
# بسرعة — منتذكّر المعرّف يوم كامل حتى ما نعالج نفس الحدث مرتين.
DELIVERY_DEDUP_TTL_SECONDS = 24 * 60 * 60


@csrf_exempt
@require_http_methods(["POST"])
def product_webhook(request, token):
    merchant = ApiToken.objects.filter(token=token).first()
    connection = getattr(merchant, "shopify_connection", None) if merchant else None
    if connection is None:
        return HttpResponse(status=404)

    hmac_header = request.headers.get("X-Shopify-Hmac-Sha256", "")
    if not shopify_service.verify_webhook_hmac(
        request.body, hmac_header, connection.api_secret or settings.SHOPIFY_API_SECRET
    ):
        return HttpResponse(status=401)

    if not connection.is_active or not merchant.is_active:
        # ربط موقوف (أو تاجر موقوف): 200 بدون معالجة حتى ما تضل Shopify تعيد.
        return HttpResponse(status=200)

    topic = request.headers.get("X-Shopify-Topic", "")
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return HttpResponse(status=400)

    dedup_key = None
    webhook_id = request.headers.get("X-Shopify-Webhook-Id", "").strip()
    if webhook_id:
        dedup_key = f"shopify_webhook:{merchant.pk}:{webhook_id[:128]}"
        if not cache.add(dedup_key, 1, DELIVERY_DEDUP_TTL_SECONDS):
            return HttpResponse(status=200)  # نفس الإشعار وصل قبل — اتعالج
    try:
        _handle(merchant, connection, topic, payload)
    except Exception:
        # فشلت المعالجة: منشيل المعرّف حتى إعادة Shopify تنعالج من جديد.
        if dedup_key:
            cache.delete(dedup_key)
        raise
    return HttpResponse(status=200)


def _handle(merchant, connection, topic, payload):
    if topic == "orders/create":
        _record_order(merchant, payload)
        return

    external_id = str(payload.get("id", ""))

    if topic == "products/delete":
        Product.objects.filter(merchant=merchant, external_id=external_id).delete()
    elif topic in ("products/create", "products/update"):
        row = shopify_service.product_row_from_payload(
            connection.shop_domain, payload, connection.primary_domain
        )
        if row is not None:
            row.pop("external_id")
            Product.objects.update_or_create(
                merchant=merchant, external_id=external_id, defaults=row,
            )
        else:
            # المنتج صار بدون صورة أو مش فعّال (draft/archived) — منشيله من
            # الكتالوج بدل ما المساعد يعرض منتج الزبون ما بيقدر يشتريه.
            Product.objects.filter(merchant=merchant, external_id=external_id).delete()


def _record_order(merchant, payload):
    """بيربط الطلب بالمحادثة اللي جابته عبر خاصية السلة اللي حطها الودجت.
    طلب بدون هالخاصية ما إلو علاقة بالمساعد — منتجاهله."""
    session_id = shopify_service.conversation_id_from_order(payload)
    if not session_id:
        return
    conversation = Conversation.objects.filter(merchant=merchant, session_id=session_id).first()
    if conversation is None or conversation.order_id:
        return
    try:
        total = Decimal(str(payload.get("total_price") or "0"))
    except InvalidOperation:
        total = None
    conversation.order_id = str(payload.get("id") or "")
    conversation.order_total = total
    conversation.order_currency = (payload.get("currency") or "")[:8]
    conversation.order_at = timezone.now()
    conversation.save(
        update_fields=["order_id", "order_total", "order_currency", "order_at", "updated_at"]
    )


@csrf_exempt
@require_http_methods(["POST"])
def app_webhook(request):
    """webhooks مستوى التطبيق (مش لمتجر بعينه): الثلاثة الإلزامية للخصوصية
    (customers/data_request، customers/redact، shop/redact) + app/uninstalled +
    app_subscriptions/update. موقّعة بـ secret التطبيق العام. HMAC غلط = 401 (شرط Shopify)."""
    secret = settings.SHOPIFY_API_SECRET
    if not secret:
        return HttpResponse(status=503)
    hmac_header = request.headers.get("X-Shopify-Hmac-Sha256", "")
    if not shopify_service.verify_webhook_hmac(request.body, hmac_header, secret):
        return HttpResponse(status=401)
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return HttpResponse(status=400)
    if not isinstance(payload, dict):
        return HttpResponse(status=400)

    topic = request.headers.get("X-Shopify-Topic", "")
    shop = (request.headers.get("X-Shopify-Shop-Domain") or payload.get("shop_domain") or "").strip().lower()
    if not shopify_service.is_valid_shop_domain(shop):
        return HttpResponse(status=400)

    dedup_key = None
    webhook_id = request.headers.get("X-Shopify-Webhook-Id", "").strip()
    if webhook_id:
        dedup_key = f"shopify_app_webhook:{webhook_id[:128]}"
        if not cache.add(dedup_key, 1, DELIVERY_DEDUP_TTL_SECONDS):
            return HttpResponse(status=200)
    try:
        _handle_app_topic(shop, topic, payload)
    except Exception:
        if dedup_key:
            cache.delete(dedup_key)
        raise
    return HttpResponse(status=200)


def _handle_app_topic(shop, topic, payload):
    if topic == "customers/data_request":
        shopify_service.handle_data_request(shop, payload)
    elif topic == "customers/redact":
        shopify_service.handle_customer_redact(shop, payload)
    elif topic == "shop/redact":
        shopify_service.handle_shop_redact(shop)
    elif topic == "app/uninstalled":
        shopify_service.deactivate(shop)
    elif topic == "app_subscriptions/update":
        shopify_service.record_subscription_event(shop, payload, topic)
    else:
        logger.info("shopify_app_event topic=%s shop=%s", topic, shop)
