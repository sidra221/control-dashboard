"""ترجمة الصفحة التسويقية على السيرفر: النص العربي هو الأصل بالـHTML، والإنجليزي من
static/apitokens/landing/landing_i18n.js. هيك /en/ بيرجع HTML إنجليزي جاهز (بدون JS)."""

import json
import re
from functools import lru_cache
from html import escape

from django.conf import settings

_EN_FILE = settings.BASE_DIR / "apitokens" / "static" / "apitokens" / "landing" / "landing_i18n.js"
_OPEN = re.compile(r'<(?P<tag>[a-zA-Z][\w-]*)(?P<attrs>[^<>]*?)\sdata-i18n="(?P<key>k\d+)"(?P<rest>[^<>]*)>')
_ATTR_TAG = re.compile(r'<[a-zA-Z][^<>]*\sdata-i18n-(?:aria|alt)="k\d+"[^<>]*>')
_ATTR_KEY = re.compile(r'\sdata-i18n-(?P<kind>aria|alt)="(?P<key>k\d+)"')


@lru_cache(maxsize=1)
def english_strings():
    raw = _EN_FILE.read_text(encoding="utf-8")
    body = raw[raw.index("{") : raw.rindex("}") + 1]
    return json.loads(body)


def _close_index(html, tag, start):
    """بداية وسم الإغلاق المطابق للوسم المفتوح (بيحسب الوسوم المتداخلة من نفس النوع)."""
    pat = re.compile(rf"<(/?){re.escape(tag)}\b[^<>]*>", re.I)
    depth = 1
    for m in pat.finditer(html, start):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return m.start()
    return -1


def _translate_attrs(tag_html, en):
    for m in _ATTR_KEY.finditer(tag_html):
        value = en.get(m.group("key"))
        if value is None:
            continue
        name = "aria-label" if m.group("kind") == "aria" else "alt"
        tag_html = re.sub(rf'(\s{name}=")[^"]*(")', lambda x: x.group(1) + escape(value) + x.group(2), tag_html, count=1)
    return tag_html


def to_english(html, privacy_url="#"):
    en = english_strings()
    out, pos = [], 0
    while True:
        m = _OPEN.search(html, pos)
        if not m:
            out.append(html[pos:])
            break
        end_open = m.end()
        close = _close_index(html, m.group("tag"), end_open)
        value = en.get(m.group("key"))
        if close == -1 or value is None:
            out.append(html[pos:end_open])
            pos = end_open
            continue
        out.append(html[pos:end_open])
        out.append(value.replace("{privacy}", privacy_url))
        pos = close
    html = "".join(out)
    return _ATTR_TAG.sub(lambda m: _translate_attrs(m.group(0), en), html)
