"""صفحات تفعيل تطبيق زد. التاجر بيضغط "تفعيل" بزد ← install (بيبلّش OAuth
فوراً، بلا تسجيل دخول قبله — شرط مراجعة زد) ← موافقة ← callback ← app."""

import logging
import secrets

from django.conf import settings
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_safe

from . import portal_auth
from .i18n import detect_language, get_translations
from .landing_views import preferred_lang
from .models import MerchantAccount, ZidConnection
from .services import zid as zid_service

logger = logging.getLogger(__name__)

STATE_SESSION_KEY = "zid_oauth_state"
CONNECTION_SESSION_KEY = "zid_connection_id"


PRIVACY_POLICY_UPDATED = "2026-12-21"
TERMS_UPDATED = "2026-12-24"


def _vary_by_language(response):
    """الصفحتان ثنائيتا اللغة: الإنجليزي بيطلع أول لمن لغة الزائر إنجليزي (الافتراضي)."""
    response["Vary"] = "Accept-Language, Cookie"
    return response


@require_safe
def privacy(request):
    """سياسة الخصوصية — زد (وسلة) بيطلبوا رابطها إجبارياً للمراجعة."""
    return _vary_by_language(
        render(
            request,
            "apitokens/privacy.html",
            {
                "updated": PRIVACY_POLICY_UPDATED,
                "contact_email": settings.SUPPORT_EMAIL,
                "en_first": preferred_lang(request) == "en",
            },
        )
    )


@require_safe
def terms(request):
    """الشروط والأحكام — مسودة للمراجعة قبل التقديم لسلة/زد. اسم الشركة والقانون الحاكم
    بيظهروا بس لما ينضبطوا بالإعدادات (ما منخترع معلومات قانونية)."""
    return _vary_by_language(render(
        request,
        "apitokens/terms.html",
        {
            "en_first": preferred_lang(request) == "en",
            "updated": TERMS_UPDATED,
            "contact_email": settings.SUPPORT_EMAIL,
            "product_name": settings.PRODUCT_NAME,
            "company_name": settings.TERMS_COMPANY_NAME,
            "governing_law": settings.TERMS_GOVERNING_LAW,
            "company_name_en": settings.TERMS_COMPANY_NAME_EN or settings.TERMS_COMPANY_NAME,
            "governing_law_en": settings.TERMS_GOVERNING_LAW_EN or settings.TERMS_GOVERNING_LAW,
            "privacy_url": reverse("privacy"),
        },
    ))


def _render_app(request, ctx, status=200):
    """صفحة تطبيق زد: عربي افتراضياً (منصة زد عربية) إلا إذا اختار التاجر لغة أو متصفحه إنجليزي."""
    lang = detect_language(request, default="ar")
    T = get_translations(lang)
    product = settings.PRODUCT_NAME
    ctx = dict(ctx, LANG=lang, DIR="rtl" if lang == "ar" else "ltr", T=T,
               activated_text=T["portal_zid_app_activated"].replace("{product}", product),
               denied_text=T["portal_zid_app_denied_p"].replace("{product}", product))
    return render(request, "apitokens/zid_app.html", ctx, status=status)


@require_GET
def install(request):
    if not settings.ZID_CLIENT_ID:
        return _render_app(request, {"error": "not_configured"}, status=503)
    state = secrets.token_urlsafe(24)
    request.session[STATE_SESSION_KEY] = state
    return redirect(zid_service.authorize_url(state))


@require_GET
def callback(request):
    expected_state = request.session.pop(STATE_SESSION_KEY, None)
    code = request.GET.get("code", "")
    if not expected_state or not secrets.compare_digest(expected_state, request.GET.get("state", "")):
        return _render_app(request, {"error": "state"}, status=400)
    if not code:
        return _render_app(request, {"error": "denied"}, status=400)
    try:
        connection = zid_service.complete_installation(code)
    except zid_service.ZidError:
        logger.exception("zid_installation_failed")
        return _render_app(request, {"error": "exchange"}, status=502)
    # بعد التثبيت مباشرة منبلّش أول مزامنة بالخلفية (تاسك المزامنة). رجعة
    # لـ /zid/app/ بدون جلسة بتمرق من OAuth كمان — إذا الربط كان مفعّل ومتزامن
    # وإشعاراته مسجّلة ما منعيد المزامنة الكاملة والتسجيل كل زيارة.
    already_set_up = (
        getattr(connection, "was_already_active", False)
        and connection.last_synced_at is not None
        and connection.webhooks_registered_at is not None
    )
    if not already_set_up:
        from .zid_webhooks import start_initial_sync

        start_initial_sync(connection.pk)
    request.session[CONNECTION_SESSION_KEY] = connection.pk
    return redirect("zid-app")


@require_GET
def app(request):
    """رابط التطبيق (App URL): التاجر بيفتحه من لوحة زد. بدون جلسة منرجع
    لـ OAuth — زد بتتخطى الموافقة إذا التطبيق مفعّل أصلاً."""
    connection = (
        ZidConnection.objects.filter(pk=request.session.get(CONNECTION_SESSION_KEY), is_active=True)
        .select_related("merchant")
        .first()
    )
    if connection is None:
        return redirect("zid-install")
    return _render_app(
        request,
        {"connection": connection, "product_count": connection.merchant.products.count()},
    )


@require_GET
def portal_entry(request):
    """زر "افتح لوحة متجرك" بصفحة التطبيق: صاحب متجر زد (جلسة OAuth) بيوصل للوحته بدون متجر تجريبي مكرر.
    بلا حساب ← دعوة جديدة لنفس المتجر وتحويل لصفحة التسجيل (رقم + كود واتساب، بينربط بالمتجر نفسه).
    عنده حساب ← صفحة الدخول. GET لأن الصفحة غالباً جوّا إطار زد وبتفتح بتبويب جديد؛ الدعوة ما بترجع
    إلا لمتصفح صاحب الجلسة نفسه."""
    connection = (
        ZidConnection.objects.filter(pk=request.session.get(CONNECTION_SESSION_KEY), is_active=True)
        .select_related("merchant")
        .first()
    )
    if connection is None or not connection.merchant.is_active:
        return redirect("zid-install")
    merchant = connection.merchant
    if MerchantAccount.objects.filter(merchant=merchant).exists():
        return redirect("portal:login")
    key = portal_auth.generate_portal_key(merchant)
    return redirect("portal:enter", key=key)
