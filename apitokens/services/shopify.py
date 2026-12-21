import base64
import hashlib
import hmac
import logging
import re
import time
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qsl, urlencode

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

# نسخ الـ API بتنطفي بعد ~12 شهر — 2026-07 مدعومة لمنتصف 2027.
API_VERSION = "2026-07"
REQUEST_TIMEOUT_SECONDS = 20
PRODUCT_WEBHOOK_TOPICS = ["PRODUCTS_CREATE", "PRODUCTS_UPDATE", "PRODUCTS_DELETE"]
# بيحتاج صلاحية read_orders — اختياري: لو مش متاح منكمّل بدون قياس الطلبات.
ORDER_WEBHOOK_TOPIC = "ORDERS_CREATE"
# الكود بيقرأ هالخاصية من الطلب حتى يعرف أي محادثة جابت هالطلب.
CART_ATTRIBUTE_KEY = "_sw_conversation"

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


class ShopifyError(Exception):
    pass


# ---------------------------------------------------------------------------
# المصادقة: تطبيقات Dev Dashboard (من 2026) بتعطي client_id + secret ومنبدّلهم
# بتوكن صالح 24 ساعة. التطبيقات القديمة (Custom App بالأدمن) عندها توكن ثابت.
# ---------------------------------------------------------------------------


def exchange_client_credentials(shop_domain, client_id, client_secret):
    try:
        resp = requests.post(
            f"https://{shop_domain}/admin/oauth/access_token",
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise ShopifyError(f"تعذر الاتصال بـ Shopify: {exc}") from exc
    if not resp.ok:
        detail = resp.text[:200]
        if "shop_not_permitted" in detail:
            raise ShopifyError(
                "Shopify رفض الطلب: التطبيق والمتجر لازم يكونوا بنفس المنظمة (organization) "
                "بالـ Dev Dashboard، والتطبيق لازم يكون منزّل على المتجر."
            )
        raise ShopifyError(f"فشل الحصول على توكن من Shopify ({resp.status_code}): {detail}")
    data = resp.json()
    return data["access_token"], int(data.get("expires_in") or 86399)


def get_access_token(connection):
    """برجّع توكن صالح للاتصال، وبيجدّده لحاله لو التطبيق من نوع client
    credentials وقرّب ينتهي (منجدّد قبلها بـ 10 دقايق)."""
    if connection.refresh_token:
        return _get_public_app_token(connection)
    if not connection.client_id:
        return connection.access_token
    now = timezone.now()
    if (
        connection.access_token
        and connection.token_expires_at
        and connection.token_expires_at - timedelta(minutes=10) > now
    ):
        return connection.access_token
    token, expires_in = exchange_client_credentials(
        connection.shop_domain, connection.client_id, connection.api_secret
    )
    connection.access_token = token
    connection.token_expires_at = now + timedelta(seconds=expires_in)
    if connection.pk:
        connection.save(update_fields=["access_token", "token_expires_at"])
    return token


# ---------------------------------------------------------------------------
# GraphQL Admin API (الـ REST للمنتجات صار legacy)
# ---------------------------------------------------------------------------


def graphql(shop_domain, access_token, query, variables=None, max_throttle_retries=5):
    url = f"https://{shop_domain}/admin/api/{API_VERSION}/graphql.json"
    headers = {"X-Shopify-Access-Token": access_token, "Content-Type": "application/json"}
    for attempt in range(max_throttle_retries + 1):
        try:
            resp = requests.post(
                url,
                json={"query": query, "variables": variables or {}},
                headers=headers,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            raise ShopifyError(f"تعذر الاتصال بـ Shopify: {exc}") from exc
        if resp.status_code == 401:
            raise ShopifyError("التوكن غير صحيح أو منتهي — تأكد من بيانات التطبيق")
        if resp.status_code == 403:
            raise ShopifyError("التطبيق ما عنده الصلاحيات المطلوبة (scopes) — راجع إعدادات التطبيق")
        if resp.status_code == 429:
            time.sleep(2)
            continue
        if not resp.ok:
            raise ShopifyError(f"رد غير متوقع من Shopify ({resp.status_code})")
        body = resp.json()
        errors = body.get("errors") or []
        if any((e.get("extensions") or {}).get("code") == "THROTTLED" for e in errors):
            time.sleep(2)
            continue
        if errors:
            raise ShopifyError(f"خطأ من Shopify: {errors[0].get('message', errors)}")
        return body.get("data") or {}
    raise ShopifyError("Shopify مضغوط حالياً (throttled) — جرّب بعد شوي")


SHOP_QUERY = """
query {
  shop { name currencyCode primaryDomain { url } }
}
"""

POLICIES_QUERY = """
query {
  shop { shopPolicies { type title body } }
}
"""


def get_shop_info(shop_domain, access_token):
    data = graphql(shop_domain, access_token, SHOP_QUERY)
    shop = data.get("shop") or {}
    primary_url = ((shop.get("primaryDomain") or {}).get("url") or "").rstrip("/")
    return {
        "name": shop.get("name", ""),
        "currency": shop.get("currencyCode", ""),
        "primary_domain": re.sub(r"^https?://", "", primary_url),
    }


def get_store_policies_text(shop_domain, access_token):
    """سياسات المتجر (شحن، إرجاع...) كنص عادي للمساعد. برجّع "" لو مش متاحة
    (مثلاً التطبيق ما عنده صلاحية) — هي معلومات إضافية، مش شرط للربط."""
    try:
        data = graphql(shop_domain, access_token, POLICIES_QUERY)
    except ShopifyError:
        return ""
    parts = []
    for policy in (data.get("shop") or {}).get("shopPolicies") or []:
        body = _clean_text(policy.get("body"))
        if body:
            parts.append(f"{policy.get('title') or policy.get('type')}:\n{body[:1500]}")
    return "\n\n".join(parts)


WEBHOOKS_QUERY = """
query { webhookSubscriptions(first: 100) { nodes { topic uri } } }
"""

WEBHOOK_CREATE_MUTATION = """
mutation($topic: WebhookSubscriptionTopic!, $uri: String!) {
  webhookSubscriptionCreate(topic: $topic, webhookSubscription: {uri: $uri, format: JSON}) {
    userErrors { field message }
  }
}
"""


def register_webhooks(shop_domain, access_token, callback_url):
    """بتسجّل webhooks تغييرات المنتجات (إجباري) والطلبات (اختياري). برجّع
    True لو webhook الطلبات تسجّل، False لو التطبيق ما عنده read_orders."""
    data = graphql(shop_domain, access_token, WEBHOOKS_QUERY)
    existing = {
        (n.get("topic"), n.get("uri"))
        for n in (data.get("webhookSubscriptions") or {}).get("nodes") or []
    }

    def create(topic):
        if (topic, callback_url) in existing:
            return
        result = graphql(
            shop_domain, access_token, WEBHOOK_CREATE_MUTATION,
            {"topic": topic, "uri": callback_url},
        )
        errors = (result.get("webhookSubscriptionCreate") or {}).get("userErrors") or []
        if errors:
            raise ShopifyError(f"فشل تسجيل webhook لـ {topic}: {errors[0].get('message')}")

    for topic in PRODUCT_WEBHOOK_TOPICS:
        create(topic)
    try:
        create(ORDER_WEBHOOK_TOPIC)
        return True
    except ShopifyError:
        return False


PRODUCTS_QUERY = """
query($cursor: String) {
  products(first: 20, after: $cursor, query: "status:active") {
    pageInfo { hasNextPage endCursor }
    nodes {
      legacyResourceId title handle descriptionHtml productType tags status onlineStoreUrl
      options { name position }
      media(first: 1) { nodes { preview { image { url } } } }
      variants(first: 40) {
        nodes {
          legacyResourceId sku price compareAtPrice availableForSale
          selectedOptions { name value }
        }
      }
    }
  }
}
"""


def fetch_all_products(shop_domain, access_token):
    """كل المنتجات الفعّالة، محوّلة لنفس شكل payload الـ webhook (REST) حتى
    نستخدم نفس product_row_from_payload للحالتين."""
    products = []
    cursor = None
    while True:
        data = graphql(shop_domain, access_token, PRODUCTS_QUERY, {"cursor": cursor})
        page = data.get("products") or {}
        products.extend(_graphql_product_to_payload(node) for node in page.get("nodes") or [])
        info = page.get("pageInfo") or {}
        if not info.get("hasNextPage"):
            return products
        cursor = info.get("endCursor")


def _graphql_product_to_payload(node):
    media = ((node.get("media") or {}).get("nodes") or [])
    image_url = (((media[0] if media else {}).get("preview") or {}).get("image") or {}).get("url")
    variants = []
    for v in (node.get("variants") or {}).get("nodes") or []:
        variants.append({
            "id": v.get("legacyResourceId"),
            "sku": v.get("sku") or "",
            "price": v.get("price"),
            "compare_at_price": v.get("compareAtPrice"),
            "available": bool(v.get("availableForSale")),
            "selected_options": {o["name"]: o["value"] for o in v.get("selectedOptions") or []},
        })
    return {
        "id": node.get("legacyResourceId"),
        "title": node.get("title"),
        "handle": node.get("handle"),
        "body_html": node.get("descriptionHtml"),
        "product_type": node.get("productType"),
        "tags": ", ".join(node.get("tags") or []),
        "status": (node.get("status") or "").lower(),
        "online_store_url": node.get("onlineStoreUrl"),
        "options": [{"name": o.get("name"), "position": o.get("position")} for o in node.get("options") or []],
        "images": [{"src": image_url}] if image_url else [],
        "variants": variants,
    }


# ---------------------------------------------------------------------------
# تحويل منتج (من GraphQL المحوّل أو من webhook REST) لصف Product
# ---------------------------------------------------------------------------


def _clean_text(html):
    return _WS_RE.sub(" ", _TAG_RE.sub(" ", html or "")).strip()


def _decimal(value):
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def _variant_available(variant):
    if "available" in variant:
        return bool(variant["available"])
    # شكل webhook الـ REST: ما في available، منستنتجها من إعدادات المخزون.
    if variant.get("inventory_policy") == "continue":
        return True
    if "inventory_management" in variant and not variant.get("inventory_management"):
        return True
    qty = variant.get("inventory_quantity")
    return True if qty is None else qty > 0


def _variant_options(payload, variant):
    if "selected_options" in variant:
        return variant["selected_options"]
    result = {}
    for opt in payload.get("options") or []:
        value = variant.get(f"option{opt.get('position')}")
        if opt.get("name") and value:
            result[opt["name"]] = value
    return result


def product_row_from_payload(shop_domain, payload, primary_domain=""):
    """بيحوّل منتج Shopify لصف جاهز لموديل Product. برجّع None إذا المنتج
    مش فعّال أو ما إلو صورة (موديلنا بيطلبها) — هيك بينشال من الكتالوج."""
    if payload.get("status") and payload["status"] != "active":
        return None
    images = payload.get("images") or []
    if not images or not images[0].get("src"):
        return None

    variants = payload.get("variants") or []
    available = [v for v in variants if _variant_available(v)]
    main = (available or variants or [{}])[0]

    options = {}
    for v in available:
        for name, value in _variant_options(payload, v).items():
            # Shopify بيحط "Title: Default Title" للمنتجات بدون خيارات
            if name == "Title" and value == "Default Title":
                continue
            options.setdefault(name, [])
            if value not in options[name]:
                options[name].append(value)

    price = _decimal(main.get("price")) or Decimal("0")
    compare_at = _decimal(main.get("compare_at_price"))
    if compare_at is not None and compare_at <= price:
        compare_at = None

    domain = primary_domain or shop_domain
    product_url = payload.get("online_store_url") or f"https://{domain}/products/{payload.get('handle', '')}"

    return {
        "external_id": str(payload.get("id")),
        "sku": (main.get("sku") or "").strip() or f"SHOPIFY-{payload.get('id')}",
        "title": (payload.get("title") or "").strip(),
        "description": _clean_text(payload.get("body_html"))[:2000],
        "price": price,
        "compare_at_price": compare_at,
        "image_url": images[0]["src"],
        "product_url": product_url,
        "category": (payload.get("product_type") or "").strip(),
        "tags": (payload.get("tags") or "").strip(),
        "options": options,
        "in_stock": bool(available),
        "variant_id": str(main.get("id") or "") if available else "",
    }


def conversation_id_from_order(payload):
    for attr in payload.get("note_attributes") or []:
        if attr.get("name") == CART_ATTRIBUTE_KEY:
            return str(attr.get("value") or "")
    return ""


def verify_webhook_hmac(body_bytes, hmac_header, api_secret):
    # بدون secret الـ HMAC بيتحسب بمفتاح فاضي وأي حدا بيقدر يزوّره.
    if not hmac_header or not api_secret:
        return False
    digest = hmac.new(api_secret.encode("utf-8"), body_bytes, hashlib.sha256).digest()
    computed = base64.b64encode(digest)
    # bytes: هيدر فيه حروف غير ASCII كان بيرمي TypeError (500) بدل 401.
    return hmac.compare_digest(computed, hmac_header.strip().encode("utf-8"))


# ---------------------------------------------------------------------------
# التطبيق العام (Shopify App Store): OAuth، توكنات منتهية، uninstall، اشتراكات،
# وطلبات الخصوصية الإلزامية. التفاصيل: docs/SHOPIFY_LAUNCH_PLAN.md
# ---------------------------------------------------------------------------

SHOP_DOMAIN_RE = re.compile(r"^[a-z0-9][a-z0-9\-]*\.myshopify\.com$")
LAUNCH_MAX_AGE_SECONDS = 3600
TOKEN_REFRESH_MARGIN = timedelta(minutes=5)
FREE_PLAN_NAME = "Free"
# أي حالة من هدول بتعني إنه الاشتراك المدفوع خلص (PENDING بنتجاهلها).
SUBSCRIPTION_ENDED_STATUSES = {"CANCELLED", "DECLINED", "EXPIRED", "FROZEN"}


def is_configured():
    return bool(settings.SHOPIFY_CLIENT_ID and settings.SHOPIFY_API_SECRET)


def is_valid_shop_domain(shop):
    return bool(shop) and len(shop) <= 255 and bool(SHOP_DOMAIN_RE.match(shop))


def verify_query_hmac(query_string, secret, max_age_seconds=LAUNCH_MAX_AGE_SECONDS):
    """التحقق من توقيع الرابط اللي بتبعته Shopify (callback/إطلاق التطبيق): hex
    HMAC-SHA256 لباقي البارامترات مرتبة أبجدياً. timestamp لازم يكون حديث (ضد الإعادة)."""
    if not secret:
        return False
    pairs = parse_qsl(query_string or "", keep_blank_values=True)
    params = dict(pairs)
    provided = params.pop("hmac", "")
    if not provided:
        return False
    message = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    digest = hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(digest.encode("utf-8"), provided.strip().lower().encode("utf-8")):
        return False
    if max_age_seconds:
        try:
            age = abs(time.time() - int(params.get("timestamp", "")))
        except ValueError:
            return False
        if age > max_age_seconds:
            return False
    return True


def authorize_url(shop, state, redirect_uri):
    query = {"client_id": settings.SHOPIFY_CLIENT_ID, "redirect_uri": redirect_uri, "state": state}
    if settings.SHOPIFY_SCOPES:
        query["scope"] = settings.SHOPIFY_SCOPES
    return f"https://{shop}/admin/oauth/authorize?{urlencode(query)}"


def _token_request(shop, data):
    try:
        resp = requests.post(
            f"https://{shop}/admin/oauth/access_token",
            data={"client_id": settings.SHOPIFY_CLIENT_ID, "client_secret": settings.SHOPIFY_API_SECRET, **data},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise ShopifyError(f"token_request_failed: {exc}") from exc
    if not resp.ok:
        # الكود والتوكنات ما منسجّلهم أبداً.
        logger.error("shopify_token_failed shop=%s status=%s", shop, resp.status_code)
        raise ShopifyError(f"token_failed:{resp.status_code}")
    tokens = resp.json()
    if not tokens.get("access_token"):
        raise ShopifyError("token_response_incomplete")
    return tokens


TOKEN_FIELDS = ["access_token", "token_expires_at", "refresh_token", "refresh_token_expires_at", "scopes"]


def _apply_tokens(connection, tokens):
    now = timezone.now()
    connection.access_token = tokens["access_token"]
    expires_in = int(tokens.get("expires_in") or 0)
    connection.token_expires_at = now + timedelta(seconds=expires_in) if expires_in else None
    if tokens.get("refresh_token"):
        connection.refresh_token = tokens["refresh_token"]
        refresh_ttl = int(tokens.get("refresh_token_expires_in") or 0)
        connection.refresh_token_expires_at = now + timedelta(seconds=refresh_ttl) if refresh_ttl else None
    if tokens.get("scope"):
        connection.scopes = tokens["scope"][:512]


def _get_public_app_token(connection):
    """توكن التطبيق العام: بيعيش ساعة. التجديد بيرجّع refresh token جديد، فمنجدّد
    جوا قفل وإذا عملية تانية جدّدت قبلنا منستخدم نتيجتها."""
    now = timezone.now()
    if (
        connection.access_token
        and connection.token_expires_at
        and connection.token_expires_at - TOKEN_REFRESH_MARGIN > now
    ):
        return connection.access_token
    from ..models import ShopifyConnection

    stale = connection.refresh_token
    with transaction.atomic():
        locked = ShopifyConnection.objects.select_for_update().get(pk=connection.pk)
        if not locked.is_active:
            raise ShopifyError("connection_inactive")
        if locked.refresh_token == stale:
            tokens = _token_request(
                locked.shop_domain, {"grant_type": "refresh_token", "refresh_token": locked.refresh_token},
            )
            _apply_tokens(locked, tokens)
            locked.save(update_fields=TOKEN_FIELDS)
    for field in TOKEN_FIELDS:
        setattr(connection, field, getattr(locked, field))
    return connection.access_token


def complete_installation(shop, code):
    """callback: بدّل الكود بتوكن منتهي (expiring=1)، جيب معلومات المتجر، وأنشئ/حدّث
    التاجر والربط. إعادة تثبيت بتفعّل الربط من جديد (بدون ما تلغي إيقاف الإدارة)."""
    from ..models import ApiToken, ShopifyConnection

    tokens = _token_request(shop, {"code": code, "expiring": "1"})
    info = get_shop_info(shop, tokens["access_token"])
    with transaction.atomic():
        connection = (
            ShopifyConnection.objects.select_for_update().select_related("merchant")
            .filter(shop_domain=shop).first()
        )
        was_already_active = connection is not None and connection.is_active
        if connection is None:
            merchant = ApiToken.objects.create(
                label=(info["name"] or shop)[:120],
                image_quota=settings.SHOPIFY_DEFAULT_IMAGE_QUOTA,
                chat_quota=settings.SHOPIFY_DEFAULT_CHAT_QUOTA,
                currency=info["currency"][:8],
            )
            connection = ShopifyConnection(merchant=merchant, shop_domain=shop)
        _apply_tokens(connection, tokens)
        connection.primary_domain = info["primary_domain"][:255]
        connection.is_active = True
        connection.uninstalled_at = None
        connection.save()
        merchant = connection.merchant
        if not merchant.is_active and not merchant.suspended_by_staff:
            merchant.is_active = True
            merchant.save(update_fields=["is_active"])
    # اشتراك وصل قبل ما يكتمل التثبيت، أو إعادة تثبيت بعد uninstall.
    apply_subscription(connection, new_period=not was_already_active)
    connection.was_already_active = was_already_active
    return connection


def deactivate(shop):
    """app/uninstalled: Shopify بتلغي التوكنات فوراً — منوقف الربط والودجت. بيانات
    المتجر بتنمسح لاحقاً عند shop/redact (بعد 48 ساعة)."""
    from ..models import ShopifyConnection

    connection = ShopifyConnection.objects.filter(shop_domain=shop).select_related("merchant").first()
    if connection is None:
        return None
    connection.is_active = False
    connection.access_token = ""
    connection.refresh_token = ""
    connection.token_expires_at = None
    connection.refresh_token_expires_at = None
    connection.uninstalled_at = timezone.now()
    connection.save(update_fields=[
        "is_active", "access_token", "refresh_token", "token_expires_at",
        "refresh_token_expires_at", "uninstalled_at",
    ])
    connection.merchant.is_active = False
    connection.merchant.save(update_fields=["is_active"])
    return connection


def plan_quota(plan_name):
    quotas = settings.SHOPIFY_PLAN_QUOTAS or {}
    if plan_name and plan_name in quotas:
        return int(quotas[plan_name])
    return settings.SHOPIFY_DEFAULT_IMAGE_QUOTA


def plan_chat_quota(plan_name):
    quotas = settings.SHOPIFY_PLAN_CHAT_QUOTAS or {}
    if plan_name and plan_name in quotas:
        return int(quotas[plan_name])
    return settings.SHOPIFY_DEFAULT_CHAT_QUOTA


def record_subscription_event(shop, payload, topic="app_subscriptions/update"):
    """app_subscriptions/update: بيسجّل حالة الاشتراك وبيطبّقها على التاجر. الحدث
    بيجي بـ {"app_subscription": {admin_graphql_api_id, name, status, ...}}."""
    from ..models import ShopifyConnection, ShopifySubscription

    data = payload.get("app_subscription") or {}
    status = str(data.get("status") or "").upper()
    sub_id = str(data.get("admin_graphql_api_id") or data.get("id") or "")[:128]
    if not shop or not status:
        return None
    subscription, _ = ShopifySubscription.objects.get_or_create(shop_domain=shop)
    previous = (subscription.plan_name, subscription.subscription_id, subscription.is_active)
    subscription.last_event = topic[:80]
    if status == "ACTIVE":
        subscription.is_active = True
        subscription.plan_name = (data.get("name") or "")[:120]
        subscription.subscription_id = sub_id
        subscription.status = status
    elif status in SUBSCRIPTION_ENDED_STATUSES:
        # إلغاء اشتراك قديم بعد ترقية (حدث متأخر) ما لازم يطفي الجديد.
        if (
            subscription.is_active and sub_id and subscription.subscription_id
            and sub_id != subscription.subscription_id
        ):
            return subscription
        subscription.is_active = False
        subscription.status = status
    else:
        subscription.status = status[:32]
    subscription.save()

    connection = ShopifyConnection.objects.filter(shop_domain=shop).select_related("merchant").first()
    if connection is not None:
        changed = previous != (subscription.plan_name, subscription.subscription_id, subscription.is_active)
        apply_subscription(connection, subscription, new_period=subscription.is_active and changed)
    return subscription


def apply_subscription(connection, subscription=None, new_period=False):
    """بيطبّق الباقة على رصيد التاجر. اشتراك منتهي = رجوع لرصيد Free (مش إيقاف،
    Free باقة حقيقية). متجر بلا أي اشتراك مسجّل (ربط يدوي قديم) بيضل متل ما هو."""
    from ..models import ShopifySubscription

    if subscription is None:
        subscription = ShopifySubscription.objects.filter(shop_domain=connection.shop_domain).first()
    merchant = connection.merchant
    fields = []
    if subscription is not None:
        plan = subscription.plan_name if subscription.is_active else FREE_PLAN_NAME
        for field, quota in (("image_quota", plan_quota(plan)), ("chat_quota", plan_chat_quota(plan))):
            if getattr(merchant, field) != quota:
                setattr(merchant, field, quota)
                fields.append(field)
        if new_period:
            merchant.images_used = 0
            merchant.period_start = timezone.now()
            fields += ["images_used", "period_start"]
    should_be_active = connection.is_active and not merchant.suspended_by_staff
    if merchant.is_active != should_be_active:
        merchant.is_active = should_be_active
        fields.append("is_active")
    if fields:
        merchant.save(update_fields=fields)


# --- طلبات الخصوصية الإلزامية -------------------------------------------------


def _conversations_for_orders(shop, order_ids):
    from ..models import Conversation, ShopifyConnection

    connection = ShopifyConnection.objects.filter(shop_domain=shop).first()
    ids = [str(o) for o in (order_ids or []) if o]
    if connection is None or not ids:
        return Conversation.objects.none()
    return Conversation.objects.filter(merchant_id=connection.merchant_id, order_id__in=ids)


def handle_data_request(shop, payload):
    """customers/data_request: ما منخزّن هوية زبون Shopify (الودجت بيستخدم session_id
    مجهول)؛ بس منربط محادثات بأرقام الطلبات. منسجّل الطلب والعدد، والتسليم للتاجر
    (مش بالرد) بيصير يدوياً من الدعم إذا في محادثات. برجّع عدد المحادثات."""
    count = _conversations_for_orders(shop, payload.get("orders_requested")).count()
    logger.warning(
        "shopify_data_request shop=%s data_request_id=%s conversations=%s",
        shop, (payload.get("data_request") or {}).get("id"), count,
    )
    return count


def handle_customer_redact(shop, payload):
    """customers/redact: منمسح نصوص محادثات الزبون وتوصياتها، وبصمات زبونها بالتجارب
    (shopper_id/ip_hash) للجلسات نفسها. رقم الطلب والمبلغ بيضلوا (إحصائيات بلا هوية)."""
    from ..models import TryOnEvent

    conversations = _conversations_for_orders(shop, payload.get("orders_to_redact"))
    sessions = list(conversations.values_list("session_id", flat=True))
    merchant_ids = set(conversations.values_list("merchant_id", flat=True))
    updated = conversations.update(
        messages=[], recommended_skus=[], acted_skus=[], discount_code="", platform_cart_id="",
    )
    if sessions:
        TryOnEvent.objects.filter(merchant_id__in=merchant_ids, session_id__in=sessions).update(
            shopper_id="", ip_hash="",
        )
    logger.info("shopify_customer_redact shop=%s conversations=%s", shop, updated)
    return updated


def handle_shop_redact(shop):
    """shop/redact (بعد 48 ساعة من الحذف): منحذف كل بيانات المتجر. إذا التاجر رجع
    ثبّت التطبيق بين الحدثين (ربط فعّال) ما منحذف شي. حساب التاجر (ApiToken) بينحذف
    بس إذا ما عنده ربط منصة تانية. برجّع True إذا انحذف شي."""
    from ..models import ShopifyConnection, ShopifySubscription

    connection = ShopifyConnection.objects.filter(shop_domain=shop).select_related("merchant").first()
    if connection is not None and connection.is_active:
        logger.info("shopify_shop_redact_skipped_reinstalled shop=%s", shop)
        return False
    with transaction.atomic():
        ShopifySubscription.objects.filter(shop_domain=shop).delete()
        if connection is None:
            return False
        merchant = connection.merchant
        other = any(
            hasattr(merchant, rel) for rel in ("salla_connection", "zid_connection", "woocommerce_connection")
        )
        if other:
            logger.warning("shopify_shop_redact_partial shop=%s merchant=%s", shop, merchant.pk)
            connection.delete()
        else:
            merchant.delete()  # CASCADE: الربط، المنتجات، المحادثات، التجارب...
    logger.info("shopify_shop_redact_done shop=%s", shop)
    return True
