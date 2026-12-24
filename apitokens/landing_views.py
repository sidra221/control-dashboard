"""الصفحة التسويقية العامة (/welcome/) — PEPLO. بدون تسجيل دخول."""

from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.translation.trans_real import parse_accept_lang_header
from django.views.decorators.http import require_GET, require_safe

from .landing_i18n import to_english

_ASSETS_DIR = settings.BASE_DIR / "apitokens" / "static" / "apitokens" / "landing"


def _asset_version():
    """رقم نسخة من آخر تعديل لملفات الصفحة: السيرفر بيخزّن الثابت 30 يوم (وCloudflare كمان)،
    فبدون رقم بالرابط التعديلات ما بتبيّن للي فتح الصفحة قبل."""
    try:
        return int(max(f.stat().st_mtime for f in _ASSETS_DIR.iterdir() if f.is_file()))
    except (OSError, ValueError):
        return 0


def _context(request):
    return {
        "whatsapp_url": f"https://wa.me/{settings.SUPPORT_WHATSAPP}" if settings.SUPPORT_WHATSAPP else "",
        # /demo/ بيرجع 404 إذا DEMO_STORE_KEY فاضي، فما منعرض زر الديمو بهالحالة
        "demo_enabled": bool(settings.DEMO_STORE_KEY),
        "widget_src": request.build_absolute_uri(static("apitokens/embed.js")),
        "og_image": request.build_absolute_uri(static("apitokens/landing/og.png")) + f"?v={_asset_version()}",
        "asset_v": _asset_version(),
        "page_url": request.build_absolute_uri(request.path),
        "support_email": settings.SUPPORT_EMAIL,
        "company_name": settings.TERMS_COMPANY_NAME,
    }


def _render(request, template):
    return render(request, template, _context(request))


LANGS = ("ar", "en")
LANG_COOKIE = "peplo_lang"

_META = {
    "ar": {
        "title": "PEPLO — مساعد مبيعات ذكي لمتجرك الإلكتروني",
        "description": "PEPLO مساعد ذكي يُركَّب على متجرك بسطر واحد: يحاور الزبون بلغته ولهجته، يرشّح من كتالوجك الحقيقي، ويتيح له تجربة المنتج على صورته قبل الشراء.",
        "og_description": "يحاور زبائنك، يقنعهم، ويجعلهم يرون أنفسهم بالمنتج. يُركَّب بسطر واحد.",
        "og_locale": "ar_AR",
    },
    "en": {
        "title": "PEPLO — a smart sales assistant for your online store",
        "description": "PEPLO is a smart assistant you add to your store with one line: it talks to customers in their language and dialect, recommends from your real catalog, and lets them try products on their own photo before buying.",
        "og_description": "It talks to your customers, convinces them, and lets them see themselves in the product. One-line install.",
        "og_locale": "en_US",
    },
}


def _render_lang(request, lang):
    """الصفحة بلغة وحدة: عربي (RTL) أو إنجليزي (LTR). الإنجليزي بيتترجم على السيرفر."""
    other = "en" if lang == "ar" else "ar"
    url = {code: request.build_absolute_uri(reverse(f"landing-{code}")) for code in LANGS}
    ctx = _context(request)
    ctx.update(
        lang=lang,
        text_dir="rtl" if lang == "ar" else "ltr",
        meta=_META[lang],
        canonical_url=url[lang],
        url_ar=url["ar"],
        url_en=url["en"],
        url_default=request.build_absolute_uri("/"),
        other_url=reverse(f"landing-{other}"),
        other_lang=other,
        other_label="EN" if lang == "ar" else "عربي",
        other_label_aria="Switch to English" if lang == "ar" else "التبديل إلى العربية",
    )
    html = render_to_string("apitokens/landing/landing_v2.html", ctx, request)
    if lang == "en":
        html = to_english(html, reverse("privacy"))
    response = HttpResponse(html)
    response["Content-Language"] = lang
    response.set_cookie(LANG_COOKIE, lang, max_age=365 * 24 * 3600, samesite="Lax", secure=request.is_secure())
    return response


def preferred_lang(request):
    asked = request.GET.get("lang")
    if asked in LANGS:
        return asked
    saved = request.COOKIES.get(LANG_COOKIE)
    if saved in LANGS:
        return saved
    for tag, _q in parse_accept_lang_header(request.headers.get("Accept-Language", "")):
        primary = tag.split("-")[0].lower()
        if primary in LANGS:
            return primary
    return "en"


@require_safe
def landing_root(request):
    """الجذر: بيحوّل لـ /ar/ أو /en/ حسب الخيار المحفوظ ثم لغة المتصفح (الافتراضي إنجليزي)."""
    response = redirect(reverse(f"landing-{preferred_lang(request)}"))
    response["Vary"] = "Accept-Language, Cookie"
    response["Cache-Control"] = "no-store"
    return response


@require_safe
def landing_ar(request):
    return _render_lang(request, "ar")


@require_safe
def landing_en(request):
    return _render_lang(request, "en")


@require_GET
def landing(request):
    return _render(request, "apitokens/landing/landing.html")


@require_GET
def landing_v2(request):
    """رابط قديم (/welcome/v2/): نفس الصفحة العربية الجديدة."""
    return _render_lang(request, "ar")


@require_GET
def robots_txt(request):
    lines = [
        "User-agent: *",
        "Disallow: /portal/",
        "Disallow: /demo/",
        "",
        f"Sitemap: {request.build_absolute_uri(reverse('sitemap'))}",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


@require_GET
def sitemap_xml(request):
    ar, en = (request.build_absolute_uri(reverse(f"landing-{c}")) for c in LANGS)
    alt = (
        f'<xhtml:link rel="alternate" hreflang="ar" href="{ar}"/>'
        f'<xhtml:link rel="alternate" hreflang="en" href="{en}"/>'
    )
    urls = f"<url><loc>{ar}</loc>{alt}</url><url><loc>{en}</loc>{alt}</url>"
    urls += "".join(f"<url><loc>{request.build_absolute_uri(reverse(n))}</loc></url>" for n in ("privacy", "terms"))
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
        f"{urls}</urlset>"
    )
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


@require_GET
def security_txt(request):
    """RFC 9116 — بيعرّف جهة تواصل أمنية؛ بيرجع 404 إذا إيميل الدعم مش مضبوط."""
    if not settings.SUPPORT_EMAIL:
        raise Http404
    body = (
        f"Contact: mailto:{settings.SUPPORT_EMAIL}\n"
        "Expires: 2027-12-24T00:00:00.000Z\n"
        "Preferred-Languages: ar, en\n"
        f"Canonical: {request.build_absolute_uri(request.path)}\n"
    )
    return HttpResponse(body, content_type="text/plain; charset=utf-8")
