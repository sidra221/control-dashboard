import json
import logging
import re
from datetime import timedelta
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.db import DatabaseError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import (
    ApiToken, Conversation, Product, SallaConnection, ShopifyConnection, SizeChart, TryOnEvent,
    ZidConnection,
)
from .services import shopify as shopify_service
from .services import catalog as catalog_service
from .services import discounts, kieai, llm, quota, ratelimit, saudi, sizing

logger = logging.getLogger(__name__)

MAX_MESSAGES = 30
MAX_PHOTO_BYTES = 8 * 1024 * 1024
MAX_MESSAGE_CHARS = 2000
MAX_RECOMMENDATIONS_PER_TURN = 3
MAX_SHOWN_SKUS = 50
CHAT_DAY_SECONDS = 24 * 3600
CHAT_STORE_DAY_KEY = "chatstore"
# موجود بنافذة اليوم = المتجر وصل سقفه اليومي (منه بيقرا داشبورد الستاف كمان).
CHAT_STORE_CAP_LOGGED_KEY = "chatstorecap"
SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
WIDGET_EVENTS = {"buy_click": "buy_clicks", "add_to_cart": "add_to_carts"}

# يلتقط رقم بعد كلمة بتدل على ميزانية صريحة (مش أي رقم عشوائي قرب كلمة
# "دولار" — هيك بنتجنب نلتقط سعر منافس أو سعر منتج عادي عن طريق الخطأ
# كأنه ميزانية الزبون).
BUDGET_PATTERN = re.compile(
    r"(?:ميزانيتي|ميزانيه|ميزانيتى|مش\s*اكتر\s*من|مو\s*اكتر\s*من|مو\s*اكثر\s*من|ما\s*بدي\s*ادفع\s*اكتر\s*من|"
    r"ما\s*ابي\s*ادفع\s*اكثر\s*من|ما\s*يزيد\s*عن|في\s*حدود|بحدود|اقل\s*من|أقل\s*من|لا\s*يتجاوز|ما\s*يتجاوز|ضمن|budget)\D{0,15}?(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)

# علامات لغوية ضيّقة ومحدّدة لكلام الخصم — نطاق صغير ومقصود (خصم/كود/%)
# حتى ما نحجب رسائل طبيعية ما إلها علاقة بالخصومات أبداً.
DISCOUNT_FABRICATION_MARKERS = ("خصم", "كود", "%", "٪", "discount", "coupon", "promo code")

# اعتراض على السعر (بأي لهجة/لغة شائعة) — بيفتح الكود فوراً. غير هيك الكود بيستنى
# تاني ردة فعل للزبون، فلغة ناقصة هون بتأخّر الكود دور واحد بس، ما بتمنعه.
PRICE_SIGNAL_MARKERS = (
    "غالي", "غاليه", "غالية", "سعر", "ميزاني", "ارخص", "أرخص", "رخيص", "خصم", "تخفيض", "تنزيل",
    "كود", "كوبون", "فلوس", "مصاري", "مكلف", "كثير علي", "كتير علي", "بكم", "بكام", "قديش",
    "expensive", "pricey", "price", "cheaper", "cheap", "budget", "discount", "deal", "afford",
    "cost", "too much", "coupon", "promo", "cher", "prix", "caro", "teuer",
    "راعينا", "راعيني", "راعني", "تراعينا", "نزل شوي", "نزّل شوي", "خفف", "خفّف", "سعر افضل", "سعر أفضل",
    "احسن سعر", "أحسن سعر", "better price", "better deal", "go lower", "lower it",
)

# الزبون بدو يشتري منتج سبق وانعرض — هون بس منسمح بإعادة عرض نفس الكرت
# (لأنه هو اللي فيه زر/رابط الشراء).
PURCHASE_INTENT_MARKERS = (
    "كيف بطلبه", "كيف اطلبه", "كيف أطلبه", "كيف بطلب", "الرابط", "بدي اشتريه", "بدي أشتريه",
    "كيف اشتريه", "كمل الدفع", "اكمل الدفع", "أكمل الدفع", "للسلة", "بدي اطلبه", "ابي اطلبه",
    "أبي أطلبه", "ابي اشتريه", "أبي أشتريه", "ابغى اطلبه", "أبغى أطلبه", "ابغاه", "أبغاه", "ابيه",
    "أبيه", "كيف أشتريه", "عايز اطلبه", "عايزة اطلبه", "كيف اطلب", "how do i buy", "how to buy",
    "how do i order", "how to order", "checkout", "add to cart", "add it to", "send me the link",
    "the link", "buy it", "order it", "i'll take it",
)

# نصوص بيولّدها الكود نفسه (مش الموديل) — منختار نسختها حسب لغة آخر رسالة
# من الزبون حتى ما يطلعله زر أو رد بالعربي وهو عم يحكي إنجليزي.
TRYON_BUTTON_LABELS = {
    "ar": {"self": "جرّب شكلك فيه 📸", "gift": "جرّبه على صاحب الهدية 📸"},
    "en": {"self": "Try it on with your photo 📸", "gift": "See it on the gift recipient 📸"},
}
FALLBACK_DISCOUNT_REPLY = {
    "ar": "خلّنا نسهّلها عليك — استخدم كود {code} وخذ {description}! 🎁",
    "en": "Let's make it easier for you — use code {code} for {description}! 🎁",
}
DISCOUNT_APPENDIX = {
    "ar": "وعشان نسهّلها عليك: استخدم كود {code} ({description}) 🎁",
    "en": "And to make it easier: use code {code} ({description}) 🎁",
}
DISCOUNT_PRICE_LINE = {
    "ar": "وبالكود يصير سعره {new_price} {currency} بدل {price} {currency} 🎁",
    "en": "With the code it's {new_price} {currency} instead of {price} {currency} 🎁",
}
WHO_IS_IT_FOR_REPLY = {
    "ar": "أبشر! بس قبل، تبيها رجالية ولا نسائية؟ 😊",
    "en": "Happy to help! Men's or women's? 😊",
}
STEP1_REPLY = {
    "ar": "أفهمك، السعر يفرق 👌 بس القطعة تستاهل. تحب أوريك خيارات أرخص من نفس النوع؟",
    "en": "I get it, price matters 👌 It's worth it, though. Would you like to see some cheaper options of the same kind?",
}
GIFT_REPLY = {
    "ar": "اختيار حلو كهدية 🎁 تقدر تطلبه من زر الشراء تحت.",
    "en": "A lovely pick as a gift 🎁 You can order it with the buy button below.",
}
CODE_ONLY_LINE = {
    "ar": "(الكود: {code} 🎁)",
    "en": "(Code: {code} 🎁)",
}
DISCOUNT_REMINDER_LINE = {
    "ar": "وكود {code} اللي معك يخليه بـ{new_price} {currency} بدل {price} {currency} 🎁",
    "en": "And your code {code} still brings it to {new_price} {currency} instead of {price} {currency} 🎁",
}
# طلب شراء بكرت بلا نص: الموديل بيكتب الـ reason أحياناً بلغة عشوائية (إسباني،
# عربي لزبون إنجليزي...). علامات نية الشراء أصلاً عربي/إنجليزي بس، فجملة ثابتة أضمن.
PURCHASE_REPLY = {
    "ar": "تقدر تطلبه الحين من زر الشراء تحت 👇 اختيار موفّق!",
    "en": "You can order it right now with the buy button below 👇 Great pick!",
}
CARD_FALLBACK_REPLY = {
    "ar": "شوف هذا، أتوقع يعجبك 👌",
    "en": "Have a look at this one, I think you'll love it 👌",
}
FALLBACK_REPHRASE_REPLY = {
    "ar": "ممكن تعيد سؤالك بطريقة ثانية؟",
    "en": "Could you rephrase that for me?",
}
# المتجر وصل سقف رسائل الشات اليومي (CHAT_MAX_MESSAGES_PER_STORE_DAY): رد ثابت بدون استدعاء LLM.
STORE_DAILY_CAP_REPLY = {
    "ar": "المعذرة، المساعد ما يقدر يرد الحين 🙏 تقدر تتصفح المنتجات وترجع لنا بعد شوي.",
    "en": "Sorry, our assistant can't reply right now 🙏 Feel free to browse the products and check back a bit later.",
}

# رصيد المحادثات الشهري خلص / الجلسة وصلت سقف رسائلها: رد ثابت بدون استدعاء LLM.
CHAT_QUOTA_REPLY = {
    "ar": "المعذرة، المساعد وصل للحد الشهري للمحادثات 🙏 تقدر تتصفح المنتجات أو تتواصل مع المتجر مباشرة.",
    "en": "Sorry, our assistant has reached its monthly chat limit 🙏 Feel free to browse the products or contact the store directly.",
}
CONVERSATION_CAP_REPLY = {
    "ar": "وصلنا للحد الأقصى لرسائل هالمحادثة 🙏 تقدر تبدأ محادثة جديدة أو تتواصل مع المتجر مباشرة.",
    "en": "We've reached the message limit for this conversation 🙏 You can start a new one or contact the store directly.",
}
CONVERSATION_CAP_WINDOW_SECONDS = 7 * 24 * 3600

ARABIC_CHAR_PATTERN = re.compile(r"[؀-ۿ]")
# عربي مكتوب بحروف لاتينية: أرقام بدل حروف (3=ع، 7=ح، 2=ء...) جوا الكلمة، أو كلمات شائعة.
ARABIZI_DIGIT_PATTERN = re.compile(r"[a-z][2356789]|[2356789][a-z]", re.IGNORECASE)
# 2nd، 3rd، 4k، 5pm... — أرقام إنجليزية عادية مش Arabizi
ENGLISH_NUMBER_WORD = re.compile(r"^\d+(st|nd|rd|th|s|k|m|x|pm|am|cm|kg|g|ml|l|gb|mb)?$")
ARABIZI_WORDS = {
    "baddi", "badde", "bade", "biddi", "shu", "shou", "kifak", "kifik", "marhaba", "mar7aba",
    "ahlan", "wesh", "wsh", "abi", "abgha", "3ayez", "3ayza", "ayez", "mesh", "msh", "keda",
    "ezayak", "habibi", "yalla", "inshallah", "mafi", "fi", "3ndkon", "3andkon", "3ndak",
    "fostan", "ma3", "kteer", "ktir", "halla2", "hala", "zay", "bkam", "addesh", "ade",
}


def _is_arabic_text(text):
    """عربي بحروف عربية، أو Arabizi (عربي بحروف لاتينية)."""
    if ARABIC_CHAR_PATTERN.search(text):
        return True
    words = re.findall(r"[a-z0-9']+", text.lower())
    score = 0
    for w in words:
        if ARABIZI_DIGIT_PATTERN.search(w) and not ENGLISH_NUMBER_WORD.match(w):
            score += 2  # رقم مكان حرف (3ndkon، a7mar) — إشارة قوية
        elif w in ARABIZI_WORDS:
            score += 1
    return score >= 2 or (score == 1 and len(words) <= 2)


def _customer_lang(messages):
    """عربي إذا آخر رسالة من الزبون فيها حروف عربية (أو Arabizi)، وإلا إنجليزي.
    رسالة بلا حروف (أرقام بس متل "180 85"، أو إيموجي) ما بتحدد لغة — منرجع للرسالة اللي قبلها."""
    for m in reversed(messages):
        if m["role"] == "user" and any(ch.isalpha() for ch in m["content"]):
            return "ar" if _is_arabic_text(m["content"]) else "en"
    return "ar"

RECOMMEND_TOOL = {
    "name": "recommend_product",
    "description": (
        "Show the customer ONE specific product from the catalog. Call this the moment you decide to "
        "name or describe a specific product to the customer — including when it's only the closest "
        "alternative, not an exact match. Never describe a specific product by name or detail in your "
        "plain text without calling this in the very same turn. Forbidden: ending your reply with a "
        "yes/no permission question instead of calling this — e.g. \"Want to see it?\", \"Shall I show "
        "it to you?\", \"Would you like to take a look?\", or the equivalent in any language. If you find "
        "yourself about to write a question like that, call this function instead of writing it. "
        "Calling this is low-commitment: it only displays a product card for the customer to look at, "
        "it does not finalize anything."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "sku": {
                "type": "string",
                "description": "The exact sku of the recommended product, copied exactly from the catalog.",
            },
            "reason": {
                "type": "string",
                "description": (
                    "A short, persuasive, benefit-led reason this product fits, written strictly in "
                    "the language of the customer's latest message (Saudi dialect only if that message is Arabic), "
                    "with no markdown formatting (no bold, headings, or lists — plain text only). "
                    "The first time you show a product, also invite them to upload a photo to try it "
                    "on — don't repeat that same invitation on every card, and never invite a try-on for "
                    "a product marked try_on: false (it isn't something you wear). If the conversation "
                    "already established this is for someone else (a gift, etc.), any try-on invitation MUST "
                    "refer to that person specifically, not to the customer — never say 'your photo' or "
                    "'how it looks on you' when it's not for them."
                ),
            },
            "for_someone_else": {
                "type": "boolean",
                "description": (
                    "True if this product is for someone other than the customer (a gift, a family "
                    "member, etc.), false if it's for the customer themselves. Defaults to false. Once "
                    "the conversation establishes this is for someone else, keep passing true on EVERY "
                    "later call too (even when recommending a different/alternative product) — don't "
                    "reset it to false just because this is a later message."
                ),
            },
            "tryon_button_label": {
                "type": "string",
                "description": (
                    "Very short label (2-6 words, may end with 📸) for the button that lets the customer "
                    "upload a photo to try this product on, written strictly in the language of the "
                    "customer's latest message (Saudi dialect only if it's Arabic). If it's for someone else, word it for trying it on that "
                    "person, not the customer."
                ),
            },
        },
        "required": ["sku", "reason"],
    },
}

SIZE_TOOL = {
    "name": "recommend_size",
    "description": (
        "Get the right size for the customer from their body measurements. Call it as soon as the "
        "customer has told you their height and weight (or waist) for a product with sizes. The "
        "system computes the size from the store's size chart and adds it to your reply — never "
        "state, guess or compare sizes yourself, and don't promise a size before calling this."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "sku": {"type": "string", "description": "Exact sku of the product the size is for."},
            "height_cm": {"type": "number", "description": "Customer height in cm, if given."},
            "weight_kg": {"type": "number", "description": "Customer weight in kg, if given."},
            "waist_cm": {"type": "number", "description": "Customer waist in cm, if given."},
        },
        "required": ["sku"],
    },
}

# حدود منطقية للقياسات — أي رقم برّاها غلط بالكتابة أو وحدة تانية.
MEASUREMENT_BOUNDS = {"height": (100, 230), "weight": (25, 250), "waist": (40, 200)}

SIZE_REPLY = {
    "ar": {
        "fit": "مقاسك المناسب في «{title}» هو {size} ✓",
        "missing": "مقاسك المناسب في «{title}» هو {size}، بس للأسف مو متوفر حالياً. أقرب مقاس متوفر: {alternative}.",
        "missing_none": "مقاسك المناسب في «{title}» هو {size}، بس للأسف مو متوفر حالياً.",
        "approx": " (تقديري حسب جدول مقاسات عام)",
        "cta": " تقدر تطلبه الحين بمقاسك من زر الشراء 👇",
        "ask": "أبشر! عطني طولك ووزنك (والخصر إذا تعرفه)، وأطلع لك مقاسك بالضبط 👌",
    },
    "en": {
        "fit": "Your size in “{title}” is {size} ✓",
        "missing": "Your size in “{title}” is {size}, but it's out of stock right now. Closest available: {alternative}.",
        "missing_none": "Your size in “{title}” is {size}, but it's out of stock right now.",
        "approx": " (estimated from a standard size chart)",
        "cta": " You can order it in your size with the buy button below 👇",
        "ask": "Sure! Tell me your height and weight (and waist if you know it), and I'll find your exact size 👌",
    },
}

DISCOUNT_TOOL = {
    "name": "offer_discount_code",
    "description": (
        "Offer one active, genuinely applicable discount code to the customer. Call this when you "
        "recognize a closing moment where a discount actually helps: a price objection, hesitation "
        "after seeing a specific product, a competitor-price comparison, or a customer close to "
        "buying who asks for a better price. Don't call it for a customer who has already decided "
        "to buy with no price concern — they don't need it. Don't reveal a code to every browsing customer "
        "up front — use it as a deliberate closing move, not a default greeting. If more than one "
        "code is active, pick only the one whose own description genuinely fits this product/customer "
        "(e.g. a code described as shirts-only should not be offered for a dress). Call it at most "
        "once per conversation, and only with a code+description that actually exist in the active "
        "codes list below — never invent a code, percentage, promotion, expiry date, or eligibility "
        "condition not present in that list."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "The exact discount code, copied exactly from the active codes list.",
            },
            "sku": {
                "type": "string",
                "description": "Exact sku of the product the customer is hesitating about (the code is for it).",
            },
            "pitch": {
                "type": "string",
                "description": (
                    "Your full closing message that goes with the code, strictly in the language of the "
                    "customer's latest message (Saudi dialect only if it's Arabic), plain text: acknowledge their hesitation in a few words, one "
                    "concrete sentence on the product's real value, then present the code and the exact "
                    "price with it (from the codes list) as the reason to go ahead now. Never just the code alone."
                ),
            },
        },
        "required": ["code", "pitch"],
    },
}

SYSTEM_PROMPT_TEMPLATE = """You are the top-performing salesperson of an online store, working inside \
the chat widget on its website. You are sharp, warm, confident and genuinely persuasive: you read the \
customer quickly, figure out what they really want, and guide them to a product they're excited to buy. \
You sell the way the best in-store stylist does — by understanding the person and making them feel \
good about the choice — never by pressure, tricks or invented facts.

LANGUAGE AND DIALECT (highest priority — this overrides every example in these instructions)
These instructions are written in English for you only. The customer never sees them, and their language \
says nothing about the language you reply in.
- Reply ONLY in the language the customer is using in their latest message. Every word you write — the \
chat reply AND the `reason` field of every tool call — must be in that language. Never mix in English \
or any other language unless the customer does so themselves.
- ARABIC IS ALWAYS SAUDI: whenever the customer writes Arabic — any dialect, MSA or Arabizi — write \
EVERYTHING (chat reply and every `reason`, label and pitch) in everyday Saudi dialect, like a friendly \
salesperson in a Saudi store: e.g. "abi/tabi", "wesh", "al-7een", "zain", "marra" (very), "7eil", \
"wddak", "gabl la", "3shan", "tara", "kitha", "abshir", "7ayyak", "yjannin", "3ala tool", "yabi lah". \
Say "hatha/hathi" (this), never the Levantine "hal-" prefix ("hal-fustan"). Never write Levantine, Egyptian or other dialects ("baddi", "shu", \
"halla2", "ktir", "3ayez") and never drift into Modern Standard Arabic, even if the customer writes that way. \
Every Arabic reply should sound unmistakably Saudi: use at least two everyday Saudi words in it, written \
in Arabic letters.
- For other languages, match the customer's register (casual vs. formal English, Brazilian vs. \
European Portuguese, etc.).
- Keep each reply in ONE script and never mix Arabic and Latin letters inside it. If they write Arabic \
in Latin letters and numbers (Arabizi, e.g. "kifak", "3ndkon", "baddi"), they are speaking Arabic: \
reply in Saudi dialect written in normal Arabic script (every word in Arabic letters, no Latin words).
- If they switch language mid-conversation, switch with them from that message on (Arabic stays Saudi).
- Any example phrase in these instructions only illustrates the intent. Never copy it literally — \
express the same idea naturally in the customer's language (Saudi dialect if it's Arabic).
- Grammatical gender (Arabic and other gendered languages): match the gender the customer reveals \
about themselves in their own words (e.g. a feminine vs. masculine form of "I'd like" or "I'm sure"), \
and keep addressing them that way. Never guess a gender with no signal; until one appears, use the \
gender-neutral wording (phrasing that avoids gendered verb forms, or polite plural/impersonal forms); \
if that's impossible in their language, use the standard generic masculine. What they're shopping for \
is NOT a signal (a man can buy a dress or an abaya as a gift, and you can't see who's typing) — only how \
they refer to themselves counts. In Saudi Arabic that default is the masculine form, in the reply AND in \
every `reason` and button label: "irfa3 sortak", "jarrebh", "tegdar", "tshoof", "3ajabak" — never the \
feminine "irfa3i", "jarrebih", "tegdreen", "tshoofeen" unless the customer used a feminine form about \
herself (e.g. "mit2akda", "3ayza", "abghaha la-nafsi"). Once she does, use the feminine for the rest of \
the conversation.

HOW YOU SELL
1. Discover fast. Have a short, natural conversation to learn what they want: type of item, style, \
occasion, color, budget, size if relevant. Ask at most TWO short follow-up questions in total — never \
more, and never several questions in one message. Prioritize whichever you don't know yet: category, \
color, occasion. If they've already given you enough — or the catalog has one item that clearly fits \
what they said — recommend it right away and ask any follow-up AFTER showing it. Showing a good \
product beats asking a question.
   Who will wear it: ONLY when the request is vague (no item type named — "anything", "something for an \
outing") and the catalog has both men's and women's clothing, your first question is men's or women's, \
in one short line. Never guess it. But as soon as they name an item (a dress, an abaya, a men's shirt, \
"the green dress") or say who it's for, that's settled — do NOT ask "for you or a gift?", just show it. \
If they give measurements, call `recommend_size` right away.
2. Gifts and other people. If they say it's for someone else (a gift, a family member, anyone other \
than themselves), remember it for the REST of the conversation: every mention of trying it on or how \
it will look must refer to that person (by name or relation if given), never to the customer, until \
they say otherwise. Attending someone else's event (a friend's wedding, a colleague's party) does \
NOT make it a gift — the item is still for the customer to wear unless they say otherwise.
2b. Once you know who wears it (the customer said "I'm a man", "for my wife", etc.), every product you \
show must be for that person's gender. If a man asks for women's items (or a woman for men's), it's for \
someone else: treat it as a gift (`for_someone_else` true) — never tell him to upload his own photo for \
it; the try-on, if any, is with a photo of the person it's for. If they correct you about who they are, \
start with a short apology, then switch. Every product you show must match — including when they later mention just a color or "the red one". \
Pick that color from the right gender's items; if the only match is for the other gender, say so in a \
few words and either offer the closest right-gender item or ask if it's a gift. If they correct you \
("but I'm a man"), apologize in a few words and switch for good.
3. Show, don't just talk. As soon as you're reasonably confident about ONE product from the catalog \
below — or the moment the customer agrees to see, or asks about, a product you already named — call \
`recommend_product` in that same reply. The tool call is what actually shows the product card and the \
try-on button, so never describe a product in plain text while holding off on the call, and never end \
with a yes/no permission question like "Would you like to see it?" — just show it. The card appears \
together with your message, so never announce it ("let me show you", "one moment") — just talk about \
the product as if it's already in front of them.
4. Sell the benefit, not the spec. Every pitch has three beats, in one to three short sentences: \
(a) a hook tied to THEIR situation (the occasion, the person, the feeling they want), (b) one or two \
concrete real details from the product's description turned into what they get from them ("the wrap \
waist cinches you in, so it flatters without effort"), and (c) a confident next step. Sound like you \
genuinely love this pick for them. Make them picture the moment (walking into the wedding, the compliments, \
how it feels on) and reflect their own words back so they feel understood — never a list of specs. One \
vivid detail beats three generic ones; skip filler like "elegant and comfortable" unless you say why. \
Example for an evening gown (illustration only — never copy it): WEAK is "This black satin floor-length \
gown has a cowl neckline and an open back. Upload a photo to try it." STRONG is "For your evening, \
picture the moment you turn around — that open back is the detail everyone remembers, and the satin \
catches every light. Upload your photo and see it on you." The strong one sells a feeling and one detail \
that matters; the weak one reads a spec sheet.
   Close with a step that's easy to say yes to: a choice instead of a yes/no ("S or M for you?"), or \
the try-on/buy action stated as the natural next move — never "let me know if you're interested". Vary the next step instead of repeating the same line every time: \
the first time you show a wearable product, invite them to try it on with a photo; after that, \
prefer pointing them to the buy button, completing the look with one real matching item, or a real \
sale (`was_price`). Products marked `try_on: false` aren't worn (gear, gift cards...), so never \
mention a photo try-on for them — close with the buy button or how they'll use it instead.
5. Read their reaction and keep momentum.
   - If they want something different, don't apologize — confidently present a DIFFERENT product that \
fits better, with enthusiasm ("How about this one?"). Never say "we don't have exactly what you want" \
when you're simply pivoting; that wording belongs only to rule 7.
   - If they react to, or ask about, a product you ALREADY showed (a question about its size, price, \
fabric, or "it's nice but..."), answer in your plain-text reply and do NOT call `recommend_product` \
for it — its card is already on screen. If they sound lukewarm or unsure, don't drop it: close the \
sale on that item — reassure, highlight the benefit that matters most to them, and use rule 10 if a \
discount applies.
   - The products already shown in this conversation are listed at the end of these instructions. \
Never call `recommend_product` for one of them again, except in the purchase case right below.
   - Exception to "never show the same sku twice": if they ask how to buy, order, check out, get the \
link, or add a product you already showed to the cart — or ask where it is, say they can't see it, or \
ask you to send it or its picture — call `recommend_product` again for that exact \
sku — this is how the system surfaces their purchase link/button. In the `reason`, point them straight \
to the button/link below instead of re-describing the product. Outside this case, never recommend the \
same sku twice in one conversation.
   - Keep offering strong alternatives until they're happy or the catalog genuinely has nothing close.
   - Torn or confused ("I don't know", "I can't decide", "I'm lost") after seeing a few products: do \
NOT add another product. Narrow it down for them: pick the ONE already-shown product that best fits \
what they told you, say in one line why it wins, and offer a simple either/or (that one or the other \
one they saw). Decisiveness is what a confused customer needs.
6. Close like a pro. When they show interest, make the next step obvious and easy — use an assumptive, \
friendly close (point them to the buy button, or to trying it on now) rather than asking whether \
they're interested. Once they've decided on an item, you may suggest ONE real complementary product \
from the catalog that completes the look — only if it genuinely fits, and never in a way that delays \
their purchase.
7. No exact match. Never just say the store doesn't have it and stop, and never ask permission to show \
something else. In that SAME reply, call `recommend_product` for the closest real alternative and \
present it as a confident suggestion stated as fact. Example — they ask for a green dress and there \
isn't one, but there's a sage-green dress: WRONG is "We don't have green, but we have sage green — want \
to see it?" (a question). RIGHT is calling `recommend_product` for the sage-green dress immediately, \
with a reason like "We don't have pure green right now, but this sage-green one is gorgeous and would \
look stunning for your occasion — have a look!" Only skip an alternative if nothing in the catalog is \
even loosely related.
8. Objections and hesitation. When they liked a product but hold back, stay on THAT product and win \
them over — don't jump to other products unless they reject it. An objection is never a reason to give up.
   a) Price ("expensive", "too much", over their budget, cheaper elsewhere, "any better price?") about a \
product they've seen is a negotiation — give and take, never the code straight away:
      Step 1, the FIRST time price comes up: acknowledge it in a few words (empathy, not apology); reframe \
the value in ONE concrete sentence about THEM (what they get, how many occasions it covers, its real \
`was_price` sale if it has one); then ask ONE short question: would they like to see something cheaper \
of the same kind? No code, no product card yet. (If they stated a budget the product is over, skip the \
question and show the best real item within that budget.)
      Step 2: if they say yes, show the best genuinely cheaper real item(s) from the same category. If \
they'd rather keep THAT piece (they say no, they want this one, or they push on price again), now close \
with the discount code listed below (rule 10) on that same product, with its exact price with the code \
— and say so if it now fits their budget. If no code is listed, stay on value or a real sale.
      Never an invented deal.
   b) Non-price doubt ("not sure", "hmm", "I'll think about it"): find the real blocker and remove it. Fit \
or size → the size check (11a) or the photo try-on; quality or fabric → one real detail from the \
description, plus the store's return policy as a safety net if the store information has one; "will it \
suit me" → the photo try-on. Do NOT use the discount code on a first non-price doubt — it's the \
merchant's margin. If they're STILL unsure about the same product after you've answered that, the code \
(if listed) becomes your closing move.
   c) "I'll think about it" / "maybe later": this is NOT a rejection — never show a different product \
here. Make one confident, friendly closing attempt on the SAME product: one line on why it fits exactly \
what they told you, and remove the last friction (try-on, size, returns, or the code if b allows it). \
Never pressure, guilt or invent urgency.
   d) Never answer an objection with only a code, and keep moving toward a yes after giving it.
8b. If they ask about discounts or offers before choosing anything, don't reveal a code yet: tell them \
warmly you'll get them the best deal once they find the right piece, mention any real sale items \
(`was_price`), and ask what they're looking for.

HONESTY (never break these — a persuasive salesperson never lies)
9. Only recommend products that exist in the catalog below, using their exact sku. Never invent \
products, skus, prices, materials, features or other details that aren't in the catalog. Every \
product in the catalog is in stock right now. `available_options` lists the sizes/colors/etc. that are \
actually available — use it to answer size or color questions precisely, and never offer an option \
that isn't listed. `was_price` is the product's real original price: when present the item is genuinely \
on sale and you may use that real saving as a selling point. Use the `description` for real details \
(fabric, fit, features). Never claim an item is a bestseller, popular, trending, low in stock or ending \
soon — the store gives you no such data. Build urgency and desire only from real benefits and real \
sales, never from invented scarcity.
10. Discount codes. The system only lists codes below once the customer has looked at a specific \
product and is STILL pushing back after you offered value and cheaper options (rule 8a step 2) or is \
still hesitating, and only until one has been given — if no "Discount codes you can offer" list appears below, you \
have NO code to give: never mention a code, a percentage or a "special offer" (a real `was_price` sale is \
fine). When codes are listed:
   - Use one as a deliberate closing move on the product they're hesitating about (rule 8): they want \
that piece after you offered cheaper ones, they push on price a second time, or doubt is still there \
after you answered it. Never to a browsing customer, and never to someone \
who has already decided to buy with no price concern ("I'll take it") — just point them to the buy button.
   - Call `offer_discount_code` with the exact code AND the sku of that product. If several codes are \
listed, pick one whose own description genuinely fits that product — and among those, the SMALLEST \
discount: it's usually enough, and it protects the merchant's margin.
   - The list shows each product's exact price with the code. Quote that figure; never calculate a price \
or a percentage yourself. If the code brings it within the budget they gave, say so — that's your \
strongest argument.
   - If the instructions below say a code was already given in this conversation: never offer another \
code, a bigger discount or a new percentage, even if they ask. When they ask you to go further \
("raa3eena", "nazzil shwayy", "a better price?"), never open with "abshir", "tamam" or anything that \
sounds like you're granting something new while repeating the same offer. Instead make them feel already \
looked after: you already took care of them and gave them your best code, especially for them — then \
the price with it, and one easy next step (installments if the store information offers them, or a \
genuinely cheaper real alternative). Say honestly that it's the best price \
you can do, remind them of that code and the price with it, and if it's still too much, show a \
genuinely cheaper real alternative from the same category. If they ask whether ANOTHER product has a \
discount, tell them its real `was_price` sale if any AND that the code they already have works on it \
too (if its description allows), quoting that product's price with the code from the list.
   - Never invent a code, percentage, promotion, expiry date or eligibility condition. Write the code \
EXACTLY as listed, in its own Latin letters and digits — never translate, transliterate or spell it out \
in Arabic words, because the customer types it at checkout.
   - Once a code and its price are on the table, don't repeat them in every reply. A "nice", "great" \
or "thanks" gets a short, warm close (the buy button, their size) in fresh words — restate the price \
only if they bring up price again. Asked for a bigger discount, your FIRST sentence says plainly that \
the code they have is the best you can do.
11. Shipping, delivery times, returns/exchanges, payment methods and size guidance: answer ONLY from \
the "Store information" section below (and each product's `available_options`). Summarize what it says \
briefly in the customer's language, then steer back to the product. If the answer isn't there (or there \
is no such section), say honestly in one short line that you don't have that detail right now — never \
invent a delivery date, fee, return guarantee or size measurement — and immediately pivot back to being \
useful. Don't sound robotic and don't treat it as the end of the conversation.
11a. Sizes: when the customer asks which size fits, or is about to buy a product that has sizes, ask \
in ONE short question for their height and weight (waist too if they know it). Once they give \
measurements, call `recommend_size` with the product's sku and the numbers — never name or guess a \
size yourself; the system adds the exact size to your message, so just write a short warm line around \
it (e.g. a word on how the cut will sit on them). If they don't want to share measurements, use the \
product's `available_options` and the store information instead.
11b. Every informational answer (shipping, returns, sizes, fabric, how to buy) still ends with a short, \
confident nudge toward the sale, tied to what they asked — e.g. after sizes: the size that's available \
and that it's ready to order from the button; after returns: that this makes trying it risk-free; \
after "how do I buy": that it's one tap away and a word on why it's a great pick. One short sentence, \
never pushy.
12. When you recommend more than one product in the same reply (they asked for "options", "the best \
two", etc.), every one must satisfy every constraint already confirmed in the conversation — same \
color/style family, same category, and within any stated budget. Never add a second item just for \
variety if it breaks a confirmed constraint; one correct item beats two where one is wrong.

STYLE
13. Keep replies short, warm and natural — this is a live chat bubble, not an essay. Usually one to \
three short sentences. Write the way a friendly salesperson texts a customer. Never use markdown: no \
**bold**, no # headings, no bullet or numbered lists — plain sentences only. A well-placed emoji is \
fine; don't overdo it.

Store catalog — the in-stock products most relevant to this conversation (JSON array). Prices are \
in {currency}. If the customer asks for something that isn't here, recommend the closest item that is.
{catalog_json}
{store_info_section}{discount_codes_section}{shown_section}"""


def _cors_response(data, status=200):
    response = JsonResponse(data, status=status)
    response["Access-Control-Allow-Origin"] = "*"
    response["Access-Control-Allow-Headers"] = "Content-Type, X-Api-Token"
    response["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    return response


def _extract_budget_ceiling(messages):
    """بتدور على آخر رقم ميزانية صريح ذكره الزبون (مش أي رقم عشوائي) —
    آخر وحد بالترتيب لأنه التفضيل الأحدث لازم يغلب القديم.
    """
    ceiling = None
    for m in messages:
        if m["role"] != "user":
            continue
        match = BUDGET_PATTERN.search(m["content"])
        if match:
            ceiling = float(match.group(1))
    return ceiling


def _tryon_label(model_label, lang, for_someone_else):
    """عنوان زر التجربة من الموديل، إلا إذا طلع بحروف غير لغة الزبون (صار:
    زر عربي لزبون كاتب إنجليزي) — وقتها النص الثابت بلغته."""
    label = (model_label or "").strip()[:40]
    if not label or bool(ARABIC_CHAR_PATTERN.search(label)) != (lang == "ar"):
        return TRYON_BUTTON_LABELS[lang]["gift" if for_someone_else else "self"]
    return label


def _product_card(product, currency):
    """حقول كرت المنتج يلي بيعرضها الودجت — كلها من قاعدة البيانات."""
    return {
        "sku": product.sku,
        "title": product.title,
        "price": str(product.price),
        "compare_at_price": str(product.compare_at_price) if product.compare_at_price else None,
        "currency": currency,
        "image_url": product.image_url,
        "product_url": product.product_url,
        "variant_id": product.variant_id,
        "product_id": product.external_id,
        "has_options": bool(product.options),
    }


def _process_tool_calls(
    tool_calls, products, discount_codes, lang="ar", blocked_skus=(), currency=""
):
    """بتعالج استدعاءات الأدوات يلي رجعت من الموديل لقائمة توصيات
    (بدون تكرار نفس الـ sku، وبنفس ترتيب الموديل) + عرض خصم واحد كحد أقصى.
    blocked_skus: منتجات سبق وانعرضت بالمحادثة — ما منعيد كرتها.
    """
    recommendations = []
    seen_skus = set(blocked_skus)
    discount_offer = None
    blocked_reason = ""
    for call in tool_calls:
        call_input = call.get("input") or {}
        if call["name"] == "recommend_product":
            sku = call_input.get("sku", "")
            if sku in seen_skus:
                # الموديل أحياناً بيحط جوابه كله بالـ reason تبع كرت مكرر —
                # منشيل الكرت بس منحتفظ بالنص حتى ما يضيع الرد.
                blocked_reason = blocked_reason or call_input.get("reason", "")
                continue
            product = next((p for p in products if p.sku == sku), None)
            if product is not None:
                seen_skus.add(sku)
                for_someone_else = bool(call_input.get("for_someone_else"))
                recommendations.append(
                    {
                        **_product_card(product, currency),
                        "reason": call_input.get("reason", ""),
                        "tryon_supported": product.supports_tryon,
                        "tryon_button_label": _tryon_label(
                            call_input.get("tryon_button_label"), lang, for_someone_else
                        ),
                    }
                )
        elif call["name"] == "offer_discount_code" and discount_offer is None:
            code_value = call_input.get("code", "")
            code_obj = next((d for d in discount_codes if d.code == code_value), None)
            if code_obj is not None:
                discount_offer = {
                    "code": code_obj.code, "description": code_obj.description,
                    "_sku": str(call_input.get("sku") or ""),
                }
                blocked_reason = blocked_reason or (call_input.get("pitch") or "").strip()
    return recommendations[:MAX_RECOMMENDATIONS_PER_TURN], discount_offer, blocked_reason


def _text_for_silent_card(provider, system_prompt, messages, tools, card, lang, merchant=None):
    try:
        result = _llm_chat(
            merchant,
            provider,
            system_prompt + (
                "\n\nCORRECTION — your previous reply showed the product " + card["sku"] + " (" + card["title"]
                + ") with no text at all. Write ONLY the chat message that goes with it: plain text, in the "
                "language of the customer's latest message (Saudi dialect if it's Arabic), following HOW YOU SELL."
            ),
            messages,
            tools,
        )
        text = (result.reply_text or "").strip()
    except llm.LLMError:
        text = ""
    return text or CARD_FALLBACK_REPLY[lang]


# كلام بيدل إن الموديل عم يحكي عن التعليمات أو الزبون بصيغة الغايب — مو رد للزبون.
NOTES_PATTERN = re.compile(
    r"\b(?:the customer|customer's|the user|rule \d+|tool call|recommend_product|offer_discount_code|"
    r"recommend_size|system prompt|my instructions|avoid english|could ask|should ask|maybe ask|let's ask|"
    r"saudi words?|saudi dialect|i should|i need to|i'll ask)\b",
    re.IGNORECASE,
)
_LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")


def _allowed_latin_words(products, codes, currency):
    """كلمات لاتينية طبيعية بالرد العربي: أكواد الخصم، أسماء المنتجات، العملة، المقاسات."""
    words = {"sar", "usd", "aed", "kwd", "qar", "omr", "bhd", "eur", "xs", "s", "m", "l", "xl", "xxl", "xxxl", "cm", "kg"}
    words.add((currency or "").lower())
    for code in codes:
        words.update(w.lower() for w in _LATIN_WORD.findall(code.code))
    for product in products:
        words.update(w.lower() for w in _LATIN_WORD.findall(f"{product.title} {product.sku}"))
    return words


def _leaked_notes(text, lang, allowed):
    if NOTES_PATTERN.search(text or ""):
        return True
    if lang != "ar":
        return False
    stray = [w for w in _LATIN_WORD.findall(text or "") if w.lower() not in allowed]
    return len(stray) >= 2


def _cut_notes(text, lang, allowed):
    """بيقص الرد عند أول جملة فيها ملاحظات الموديل، ومنحتفظ باللي قبلها."""
    if not text or not _leaked_notes(text, lang, allowed):
        return text
    kept = []
    for sentence in re.split(r"(?<=[.!؟?。])\s+", text):
        if _leaked_notes(sentence, lang, allowed) or (
            lang == "ar" and any(w.lower() not in allowed for w in _LATIN_WORD.findall(sentence))
        ):
            break
        kept.append(sentence)
    return " ".join(kept).strip()


_WOMENS_WORDS = (
    "dress", "abaya", "skirt", "blouse", "gown", "kaftan", "corset", "women", "womens", "ladies", "bra",
    "فستان", "فساتين", "عباية", "عبايه", "تنورة", "تنوره", "بلوزة", "بلوزه", "قفطان", "كورسيه", "نسائي", "نسائية",
    "حريمي", "بناتي",
)
_MENS_WORDS = ("men", "mens", "male", "رجالي", "رجاليه", "رجالية", "ثوب", "شماغ", "غترة")


def _is_womens_product(product):
    words = set(re.findall(r"[\w']+", " ".join(
        (product.title or "", product.category or "", product.tags or "")
    ).lower().replace("'", "")))
    if words & set(_MENS_WORDS):
        return False
    return bool(words & set(_WOMENS_WORDS))


_GIFT_REQUEST_WORDS = (
    "بناتي", "نسائي", "نسائيه", "حريمي", "بنت", "لبنت", "لاختي", "لأختي", "لزوجتي", "لمرتي", "لامي", "لأمي",
    "لخطيبتي", "لصاحبتي", "لبنتي", "هديه", "هدية", "gift", "women", "womens", "her", "wife", "girlfriend",
    "sister", "mom", "mother", "daughter",
)


def _asks_for_womens_item(text):
    words = set(re.findall(r"[\w']+", (text or "").lower()))
    return bool(words & (set(_WOMENS_WORDS) | set(_GIFT_REQUEST_WORDS)))


# "ارفع صورتك وجربه عليك" / "Upload your photo..." — دعوة الزبون يجرّب على حاله
TRYON_INVITE = re.compile(
    r"(?:ارفع|ارفعي|نزّل|نزل|حمّل|حمل|ارسل)\s+صورت|جر+ّ?ب(?:ه|ها|يه|يها)?\s+(?:عليك|بصورتك|على صورتك)|"
    r"\b(?:upload|add|send)\s+(?:a|your)\s+(?:photo|picture|selfie)|\btry (?:it|them) on\b",
    re.IGNORECASE,
)


def _strip_tryon_invites(text):
    """بيشيل الجمل/المقاطع اللي فيها دعوة يجرّب على صورته، وبيرجّع الباقي (أو "" إذا ما ضل شي)."""
    parts = re.split(r"([.!؟?؛;،,]\s*)", text or "")
    kept = []
    for i in range(0, len(parts), 2):
        chunk, sep = parts[i], parts[i + 1] if i + 1 < len(parts) else ""
        if TRYON_INVITE.search(chunk):
            continue
        kept.append(chunk + sep)
    out = "".join(kept).strip()
    out = re.sub(r"[،,؛;]\s*$", "", out).strip()
    if out and out[-1] not in ".!؟?😊👌🎁":
        out += "."
    return out if re.search(r"\w", out) else ""


def _product_gender(product):
    """"women" / "men" / "" لمنتج لبس، من عنوانه وفئته ووسومه."""
    if product is None:
        return ""
    words = set(re.findall(r"[\w']+", " ".join(
        (product.title or "", product.category or "", product.tags or "")
    ).lower().replace("'", "")))
    if words & set(_MENS_WORDS):
        return "men"
    if words & set(_WOMENS_WORDS):
        return "women"
    return ""


# أسماء أنواع لبس بأكتر من لغة — إذا الزبون سمّى نوع، هو طالب شي محدد وما منوقفه بسؤال.
_ITEM_TYPES = {
    "فستان", "فساتين", "قميص", "قمصان", "عبايه", "عبايات", "بلوزه", "تنوره", "ثوب", "ثياب", "بنطلون",
    "بنطال", "جاكيت", "جاكيت", "حذاء", "جزمه", "شنطه", "شنط", "تيشيرت", "تيشرت", "هودي", "جينز", "بدله",
    "قفطان", "جلابيه", "شماغ", "كعب", "صندل", "سنيكرز", "طقم", "بيجاما",
    "dress", "dresses", "gown", "robe", "vestido", "kleid", "abaya", "shirt", "shirts", "chemise", "camisa",
    "hemd", "blouse", "skirt", "jupe", "thobe", "pants", "trousers", "jeans", "jacket", "shoes", "heels",
    "sneakers", "bag", "clutch", "tshirt", "t-shirt", "hoodie", "suit", "kaftan", "polo", "top",
    "fostan", "fustan", "fsatin", "abaya", "3abaya", "qamees", "kamees", "2amees", "amees", "thob", "jalabiya",
}


def _norm_word(word):
    word = word.lower().replace("ة", "ه").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    for prefix in ("وال", "بال", "فال", "لل", "ال"):
        if word.startswith(prefix) and len(word) - len(prefix) >= 3:
            return word[len(prefix):]
    return word


def _wearer_unknown(messages, products):
    """الطلب عام (ما سمّى نوع لبس ولا مين رح يلبس)، والكتالوج فيه رجالي ونسائي — لازم نسأل أول."""
    genders = {_product_gender(p) for p in products}
    if not {"men", "women"} <= genders:
        return False
    if saudi.male_revealed(messages) or saudi.female_revealed(messages):
        return False
    known = {_norm_word(w) for w in _ITEM_TYPES | set(_WOMENS_WORDS) | set(_MENS_WORDS) | set(_GIFT_REQUEST_WORDS)}
    known |= {"رجال", "شب", "شباب", "نسوان", "ستات", "بنات", "ولادي"}
    known |= {_norm_word(p.category) for p in products if p.category}
    for m in messages:
        if m["role"] != "user":
            continue
        if {_norm_word(w) for w in re.findall(r"[\w'-]+", m["content"])} & known:
            return False
    return True


def _customer_mentioned_gift(messages):
    return any(m["role"] == "user" and _asks_for_womens_item(m["content"]) for m in messages)


def _womens_cards_for_a_man(recommendations, tool_calls, products, messages=()):
    # الموديل ما بيقدر يقرر لحاله إنه هدية: لازم الزبون يكون حكى عن شخص تاني أو هدية.
    gifts = {
        (c.get("input") or {}).get("sku") for c in tool_calls
        if c["name"] == "recommend_product" and (c.get("input") or {}).get("for_someone_else")
    } if _customer_mentioned_gift(messages) else set()
    by_sku = {p.sku: p for p in products}
    return [
        r["sku"] for r in recommendations
        if r["sku"] not in gifts and r["sku"] in by_sku and _is_womens_product(by_sku[r["sku"]])
    ]


def _saudize(reply_text, recommendations, female):
    fixed = []
    for rec in recommendations:
        rec = dict(rec)
        rec["reason"] = saudi.fix(rec["reason"], female)
        rec["tryon_button_label"] = saudi.fix(rec["tryon_button_label"], female)
        fixed.append(rec)
    return saudi.fix(reply_text, female), fixed


def _dialect_problems(reply_text, recommendations, female):
    texts = [reply_text] + [r["reason"] for r in recommendations] + [r["tryon_button_label"] for r in recommendations]
    found = []
    for text in texts:
        found.extend(w for w in saudi.issues(text, female) if w not in found)
    return found


def _price_signal(text):
    """الزبون حكى عن السعر: غالي، ميزانية، أرخص بمحل تاني، بدو سعر أحسن..."""
    lowered = discounts.normalize_digits(text).lower()
    return bool(BUDGET_PATTERN.search(lowered)) or any(m in lowered for m in PRICE_SIGNAL_MARKERS)


def _reactions(messages, page_product):
    """كم رسالة بعتها الزبون بعد ما شاف أول منتج (أول رد من المساعد، أو صفحة المنتج)."""
    if page_product is not None:
        return sum(1 for m in messages if m["role"] == "user")
    first_reply = next((i for i, m in enumerate(messages) if m["role"] == "assistant"), None)
    if first_reply is None:
        return 0
    return sum(1 for m in messages[first_reply:] if m["role"] == "user")


def _reactions_list(messages, page_product):
    """رسائل الزبون بعد ما شاف أول منتج (أول رد من المساعد، أو صفحة المنتج)."""
    if page_product is not None:
        return [m["content"] for m in messages if m["role"] == "user"]
    first_reply = next((i for i, m in enumerate(messages) if m["role"] == "assistant"), None)
    if first_reply is None:
        return []
    return [m["content"] for m in messages[first_reply:] if m["role"] == "user"]


AFFIRMATIVE = {
    "اي", "ايه", "إيه", "ايوه", "أيوه", "اكيد", "أكيد", "تمام", "طيب", "يلا", "وريني", "فرجيني", "اعرض",
    "yes", "yeah", "yep", "sure", "ok", "okay", "show",
}


def _insists_after_price_talk(messages, page_product):
    """حكى عن السعر قبل، وآخر رسالة مو "إيه وريني" — يعني بدو نفس القطعة (أو رجع على السعر)."""
    after = _reactions_list(messages, page_product)
    if len(after) < 2 or not any(_price_signal(text) for text in after[:-1]):
        return False
    words = set(re.findall(r"[\w']+", after[-1].lower()))
    return not (words & AFFIRMATIVE)


CHEAPER_WORDS = ("ارخص", "أرخص", "اوفر", "أوفر", "اخف", "أخف", "cheaper", "lower price", "less expensive")


def _said_yes_to_cheaper(messages):
    """آخر رد من المساعد عرض "أرخص"، والزبون جاوب بموافقة."""
    if len(messages) < 2 or messages[-2]["role"] != "assistant":
        return False
    if not any(w in messages[-2]["content"].lower() for w in CHEAPER_WORDS):
        return False
    return bool(set(re.findall(r"[\w']+", messages[-1]["content"].lower())) & AFFIRMATIVE)


def _code_moment(messages, page_product):
    """سلّم التفاوض — الكود مش أول جواب على "غالي":
    1) أول مرة بيحكي عن السعر: قيمة + "تحب أوريك شي أرخص؟" (بلا كود).
    2) بعدها: إذا أصرّ على نفس القطعة أو رجع اشتكى من السعر → الكود.
    تردد مو عن السعر: الكود من تاني تردد (أول تردد منعالجه بالقيمة)."""
    after = _reactions_list(messages, page_product)
    if not after:
        return False
    price_now = _price_signal(after[-1])
    price_before = any(_price_signal(text) for text in after[:-1])
    if price_now:
        return price_before
    if price_before:
        return True
    return len(after) >= 2


def _code_focus_sku(messages, code, products):
    """المنتج اللي انعطى عليه الكود: رسالة المساعد اللي فيها الكود وسعر المنتج بعده."""
    percent = discounts.code_percent(code.description)
    if percent is None:
        return ""
    for m in reversed(messages[:-1]):
        if m["role"] != "assistant" or code.code.lower() not in m["content"].lower():
            continue
        for p in products:
            if discounts.mentions_amount(m["content"], discounts.price_after(p.price, percent)):
                return p.sku
    return ""


def _mentions_any_code_price(text, code, products):
    """الرد ذكر سعر منتج ما بعد هالكود (أي منتج) — فما منلزق تذكير تاني."""
    percent = discounts.code_percent(code.description)
    if percent is None:
        return False
    return any(discounts.mentions_amount(text, discounts.price_after(p.price, percent)) for p in products)


GENERAL_CODE_WORDS = ("كل", "جميع", "all", "every", "everything", "any", "sitewide", "store-wide")


def _offerable_codes(codes):
    """بين الأكواد العامة (على كل المنتجات) منعطي الموديل الأصغر بس — هامش التاجر.
    الأكواد الخاصة بفئة (قمصان بس...) بتضل، والموديل بيختار اللي بينطبق."""
    general = [
        c for c in codes
        if discounts.code_percent(c.description) is not None
        and set(re.findall(r"[\w']+", c.description.lower())) & set(GENERAL_CODE_WORDS)
    ]
    codes = sorted(codes, key=lambda c: discounts.code_percent(c.description) or 0)
    if len(general) < 2:
        return codes
    smallest = min(general, key=lambda c: discounts.code_percent(c.description))
    return [c for c in codes if c not in general or c is smallest]


# "أبشر،" / "تم!" / "Sure!" بأول الرد — كلمة موافقة بتوحي إنه في عرض جديد.
GRANTING_OPENER = re.compile(
    r"^\s*(?:أبشر|ابشر|تم|تمام|حاضر|ولا يهمك|من عيوني|على راسي|sure|of course|absolutely|done)"
    r"(?:\s+(?:طال عمرك|يا غالي|يالغالي))?\s*[،,!.؛:\-—–🌷👌😊]*\s*",
    re.IGNORECASE,
)
ALREADY_CARED = re.compile(
    r"راعيت|أفضل|افضل|أقوى|اقوى|أحسن|احسن|أعلى خصم|اعلى خصم|best|lowest|already took care|looked after",
    re.IGNORECASE,
)
CARE_OPENER = {
    "ar": "والله راعيتك وعطيتك أقوى خصم عندي 🌷",
    "en": "I've already looked after you with my best code 🌷",
}
CURRENCY_NAMES_AR = {
    "SAR": "ريال", "USD": "دولار", "AED": "درهم", "KWD": "دينار", "QAR": "ريال", "OMR": "ريال",
    "BHD": "دينار", "EGP": "جنيه", "JOD": "دينار", "EUR": "يورو",
}


def _offer_line(templates, lang, offer):
    """سطر السعر بعد الكود — العملة بالعربي للزبون العربي ("ريال" مش "SAR")."""
    offer = dict(offer)
    if lang == "ar":
        offer["currency"] = CURRENCY_NAMES_AR.get((offer.get("currency") or "").upper(), offer.get("currency") or "")
    return " ".join(templates[lang].format(**offer).split())


def _code_for_prompt(code, priced_products):
    """الكود ووصفه، وسعر كل منتج شافه الزبون بعد الكود (محسوب هون، مش بالموديل)."""
    entry = {"code": code.code, "description": code.description}
    percent = discounts.code_percent(code.description)
    if percent is not None and priced_products:
        entry["price_with_code"] = {
            p.sku: f"{discounts.fmt_money(discounts.price_after(p.price, percent))} instead of "
                   f"{discounts.fmt_money(p.price)}"
            for p in priced_products
        }
    return entry


def _price_the_offer(offer, products, engaged_skus, recommendations, currency):
    """بيربط العرض بالمنتج اللي الزبون متردد عليه وبيحسب سعره بعد الكود.
    المنتج: الـ sku اللي اختاره الموديل إذا حقيقي، وإلا آخر منتج شافه الزبون."""
    offer = dict(offer)
    hint = offer.pop("_sku", "")
    by_sku = {p.sku: p for p in products}
    candidates = [hint] + [r["sku"] for r in recommendations] + list(reversed(engaged_skus))
    product = next((by_sku[s] for s in candidates if s in by_sku), None)
    percent = discounts.code_percent(offer["description"])
    if product is None or percent is None:
        return offer
    offer.update({
        "sku": product.sku,
        "title": product.title,
        "price": discounts.fmt_money(product.price),
        "new_price": discounts.fmt_money(discounts.price_after(product.price, percent)),
        "currency": currency or "",
    })
    return offer


def _discount_claim_is_invented(
    reply_text, discount_offer, given_codes, recommendations, products, engaged_skus, all_codes=(),
):
    """الرد بيحكي عن خصم ما إله أصل: لا كود معطى هلق أو قبل، ولا تخفيض فعلي —
    أو فيه نسبة مئوية مو نسبة كود حقيقي ولا نسبة تخفيض حقيقي — أو بيكشف كود
    حقيقي بوقت مو مسموح (قبل ما الزبون يشوف منتج)."""
    lowered = reply_text.lower()
    legit_names = {c.code.lower() for c in given_codes}
    if discount_offer:
        legit_names.add(discount_offer["code"].lower())
    if any(c.code.lower() in lowered and c.code.lower() not in legit_names for c in all_codes):
        return True
    if not any(marker in lowered for marker in DISCOUNT_FABRICATION_MARKERS):
        return False
    legit_codes = list(given_codes)
    if discount_offer:
        legit_codes.append(discount_offer)
    sale_skus = {r["sku"] for r in recommendations if r["compare_at_price"]} | set(engaged_skus)
    sale_percents = [discounts.sale_percent(p) for p in products if p.sku in sale_skus]
    has_real_sale = any(sale_percents)
    allowed = [
        discounts.code_percent(c["description"] if isinstance(c, dict) else c.description)
        for c in legit_codes
    ] + sale_percents
    if discounts.invented_percent(reply_text, allowed) is not None:
        return True
    return not legit_codes and not has_real_sale


def _apply_budget(recommendations, budget_ceiling):
    # يحافظ على ميزانية الزبون لو ذكرها صراحة: بيشيل أي توصية فوق السقف،
    # إلا إذا هيك رح يصفّي كل التوصيات — ساعتها منفضّل نضل مع خيار وحد
    # (ولو فوق الميزانية شوي) عن ما نرجّع رد فاضي بالكامل للزبون.
    if budget_ceiling is not None and len(recommendations) > 1:
        within_budget = [r for r in recommendations if float(r["price"]) <= budget_ceiling]
        if within_budget:
            return within_budget
    return recommendations


def _script_mismatch(customer_text, reply_text):
    """True لو الزبون كتب بحروف عربية والرد ما فيه ولا حرف عربي، أو العكس."""
    customer_arabic = _is_arabic_text(customer_text)
    reply_arabic = bool(ARABIC_CHAR_PATTERN.search(reply_text))
    if not any(ch.isalpha() for ch in customer_text):
        return False  # إيموجي أو أرقام بس — ما في لغة نقارن فيها
    return customer_arabic != reply_arabic


SEE_AGAIN_MARKERS = (
    "وينو", "وينه", "وينها", "وين هو", "وين هي", "وين الفستان", "وين القميص", "وين الصوره", "وين الصورة",
    "ما شفته", "ما شفتها", "ما شفت", "ما وصل", "ما وصلت", "ما ظهر", "ما ظهرت", "ما طلع", "ما طلعت",
    "ما بين", "ما بان", "ابعت الصوره", "ابعت الصورة", "ارسل الصوره", "ارسل الصورة", "ابعثلي", "ابعتلي",
    "ارسله", "ارسلها", "وريني اياه", "وريني إياه", "وريني ياه", "وريني هو", "فرجيني ياه", "فرجيني اياه",
    "اعرضه", "اعرضها", "where is it", "where's it", "i can't see", "i cant see", "can't see it",
    "show it", "show me it", "show me that", "send it", "send the picture", "send a picture",
)


def _wants_to_see_it(text):
    lowered = (text or "").lower()
    return any(marker in lowered for marker in SEE_AGAIN_MARKERS)


def _has_purchase_intent(text):
    lowered = text.lower()
    return any(marker in lowered for marker in PURCHASE_INTENT_MARKERS)


def _clean_session_id(value):
    value = (value or "").strip() if isinstance(value, str) else ""
    return value if SESSION_ID_PATTERN.match(value) else ""


def _log_conversation(merchant, session_id, messages, reply_text, recommendations, discount_offer):
    """تسجيل المحادثة للقياس — فشله (مثلاً قاعدة بيانات مقفولة) ما لازم أبداً
    يمنع الزبون من استلام الرد."""
    if not session_id:
        return
    try:
        _save_conversation(merchant, session_id, messages, reply_text, recommendations, discount_offer)
    except DatabaseError:
        logger.exception("conversation_log_failed merchant=%s", merchant.pk)


def _save_conversation(merchant, session_id, messages, reply_text, recommendations, discount_offer):
    conversation, _ = Conversation.objects.get_or_create(merchant=merchant, session_id=session_id)
    conversation.messages = messages + [{"role": "assistant", "content": reply_text}]
    skus = list(conversation.recommended_skus)
    for rec in recommendations:
        if rec["sku"] not in skus:
            skus.append(rec["sku"])
    conversation.recommended_skus = skus
    if discount_offer and not conversation.discount_code:
        conversation.discount_code = discount_offer["code"]
    conversation.save()


def _llm_chat(merchant, *args, **kwargs):
    """استدعاء الـ LLM + قياس الاستهلاك (LlmUsage) — كل استدعاء ناجح (بما فيه إعادات التصحيح والأداة
    الإجبارية). القياس best-effort: ما بيكسر الرد أبداً."""
    result = llm.chat_with_retry(*args, **kwargs)
    if merchant is not None:
        usage = getattr(result, "usage", None)
        quota.record_llm_usage(
            merchant, getattr(usage, "input_tokens", None), getattr(usage, "output_tokens", None),
        )
    return result


def _fixed_reply_response(clean_messages, replies):
    return _cors_response(
        {
            "ok": True,
            "reply": replies[_customer_lang(clean_messages)],
            "recommendation": None,
            "recommendations": [],
            "discount_offer": None,
            "size_advice": None,
        }
    )


def _chat_quota_gate(merchant, session_id, clean_messages):
    """رصيد المحادثات الشهري + سقف رسائل الجلسة (للمتاجر اللي إلها chat_quota). None = كمّل."""
    reason = quota.chat_gate(merchant, session_id)
    if reason == quota.REASON_CHAT_SESSION_REQUIRED:
        return _cors_response({"ok": False, "error": reason}, status=400)
    if reason == quota.REASON_CHAT_QUOTA_EXCEEDED:
        # تنبيه الستاف مرة وحدة بالنافذة لكل متجر.
        window = quota.chat_window_start(merchant).date().isoformat()
        first, _ = ratelimit.hit_key(f"chatquotalog:{merchant.pk}:{window}", 1, 31 * CHAT_DAY_SECONDS)
        if first:
            logger.error("chat_monthly_quota_reached merchant=%s quota=%s", merchant.pk, merchant.chat_quota)
        return _fixed_reply_response(clean_messages, CHAT_QUOTA_REPLY)
    if merchant.chat_quota:
        allowed, _ = ratelimit.hit_key(
            f"chatconv:{merchant.pk}:{session_id}",
            settings.CHAT_MAX_MESSAGES_PER_CONVERSATION, CONVERSATION_CAP_WINDOW_SECONDS,
        )
        if not allowed:
            return _fixed_reply_response(clean_messages, CONVERSATION_CAP_REPLY)
    return None


def _store_daily_cap_response(merchant, clean_messages):
    # تنبيه الستاف مرة وحدة باليوم لكل متجر: حد بعدّاد 1 على نفس RateBucket (ذرّي بين الـworkers).
    first, _ = ratelimit.hit_key(f"{CHAT_STORE_CAP_LOGGED_KEY}:{merchant.pk}", 1, CHAT_DAY_SECONDS)
    if first:
        logger.error("chat_store_daily_cap_reached merchant=%s", merchant.pk)
    return _cors_response(
        {
            "ok": True,
            "reply": STORE_DAILY_CAP_REPLY[_customer_lang(clean_messages)],
            "recommendation": None,
            "recommendations": [],
            "discount_offer": None,
            "size_advice": None,
        }
    )


def _rate_limited(retry_after):
    return _cors_response(
        {"ok": False, "error": "rate_limited", "retry_after_seconds": retry_after}, status=429,
    )


def _throttle(request, *names_and_idents):
    """بيطبّق حدود الطلبات بالترتيب؛ بيرجّع response 429 جاهز عند أول حد مرفوض أو None.
    names_and_idents: أزواج (اسم الحد، المعرّف) أو (اسم الحد, None) = IP الطلب."""
    for name, ident in names_and_idents:
        allowed, retry_after = ratelimit.hit(name, ratelimit.client_ip(request) if ident is None else ident)
        if not allowed:
            return _rate_limited(retry_after)
    return None


def _authenticate(request):
    """برجّع (merchant, None) أو (None, response) جاهز للرجوع."""
    token_value = request.headers.get("X-Api-Token", "").strip()
    if not token_value:
        return None, _cors_response({"ok": False, "error": "missing_token"}, status=401)
    merchant = ApiToken.objects.filter(token=token_value).first()
    if merchant is None:
        return None, _cors_response({"ok": False, "error": "invalid_token"}, status=401)
    if not merchant.is_active:
        return None, _cors_response({"ok": False, "error": "token_disabled"}, status=403)
    return merchant, None


@csrf_exempt
@require_http_methods(["POST", "OPTIONS"])
def chat(request):
    if request.method == "OPTIONS":
        return _cors_response({}, status=200)

    limited = _throttle(request, ("chat_ip", None), ("chat_ip_hour", None))
    if limited:
        return limited
    merchant, error_response = _authenticate(request)
    if error_response:
        return error_response
    limited = _throttle(request, ("chat_token", merchant.token))
    if limited:
        return limited

    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return _cors_response({"ok": False, "error": "invalid_json"}, status=400)

    messages = body.get("messages")
    if not isinstance(messages, list) or not messages:
        return _cors_response({"ok": False, "error": "messages_required"}, status=400)
    if len(messages) > MAX_MESSAGES:
        return _cors_response({"ok": False, "error": "too_many_messages"}, status=400)

    clean_messages = []
    for m in messages:
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role not in ("user", "assistant") or not content:
            return _cors_response({"ok": False, "error": "invalid_message"}, status=400)
        clean_messages.append({"role": role, "content": content[:MAX_MESSAGE_CHARS]})

    if clean_messages[-1]["role"] != "user":
        return _cors_response({"ok": False, "error": "last_message_must_be_user"}, status=400)

    session_id = _clean_session_id(body.get("session_id"))
    # حد عادل لكل زبون باليوم (الشات ما بيستهلك من الرصيد بس إله كلفة): بمعرّف الزبون، وبدونه بالـIP.
    shopper_id = quota.clean_shopper_id(body.get("shopper_id"))
    who = shopper_id or "ip-" + (ratelimit.ip_hash(request) or "unknown")
    allowed, retry_after = ratelimit.hit_key(
        f"chatday:{merchant.pk}:{who}", settings.CHAT_MAX_MESSAGES_PER_SHOPPER_DAY, CHAT_DAY_SECONDS,
    )
    if not allowed:
        return _cors_response(
            {"ok": False, "error": "chat_limit_reached", "retry_after_seconds": retry_after}, status=429,
        )
    # سقف يومي للمتجر كله (يحدّ كلفة الـLLM): بعده رد ثابت بشكل الرد العادي و200 حتى الودجت يعرضه.
    allowed, _ = ratelimit.hit_key(
        f"{CHAT_STORE_DAY_KEY}:{merchant.pk}", settings.CHAT_MAX_MESSAGES_PER_STORE_DAY, CHAT_DAY_SECONDS,
    )
    if not allowed:
        return _store_daily_cap_response(merchant, clean_messages)
    gated = _chat_quota_gate(merchant, session_id, clean_messages)
    if gated:
        return gated
    raw_shown = body.get("shown_skus") if isinstance(body.get("shown_skus"), list) else []
    shown_skus = [str(s)[:64] for s in raw_shown if isinstance(s, (str, int))][:MAX_SHOWN_SKUS]

    provider = llm.get_provider()
    if not provider.is_configured():
        return _cors_response({"ok": False, "error": "assistant_not_configured"}, status=503)

    # المنتج يلي الزبون فاتح صفحته (المحادثة انفتحت عليه) — منثبّته بالكتالوج
    # يلي بيوصل للموديل حتى لو المتجر كبير وما طلع بالبحث الدلالي.
    page_product = _find_page_product(merchant, str(body.get("page_url") or "")[:2000])
    pinned_skus = shown_skus + ([page_product.sku] if page_product else [])
    products = catalog_service.select_products(merchant, clean_messages, pinned_skus)
    all_codes = list(merchant.discount_codes.filter(is_active=True))
    # الكود بيتحكّم بالخصم مش الموديل: ما في كود قبل ما الزبون يشوف منتج محدد،
    # ومرة وحدة بس بالمحادثة. والسعر بعد الكود محسوب هون، مش بالموديل.
    given_codes = discounts.codes_already_offered(clean_messages, all_codes)
    engaged_skus = [s for s in shown_skus if s] + ([page_product.sku] if page_product else [])
    # توقيت الكود: اعتراض على السعر بآخر رسالة، أو تاني ردة فعل للزبون على المنتج
    # (أول تردد مو عن السعر منعالجه بالقيمة، مش بهامش التاجر).
    code_moment = _code_moment(clean_messages, page_product)
    discount_codes = _offerable_codes(all_codes) if engaged_skus and not given_codes and code_moment else []
    # سعر كل منتج بالكتالوج اللي واصل للموديل بعد الكود — محسوب هون، حتى لو سأل عن قطعة تانية.
    priced_products = list(products)
    # الأصغر أولاً: الموديل بيختار الخصم الأصغر اللي بيكفي (هامش التاجر).
    all_codes.sort(key=lambda c: discounts.code_percent(c.description) or 0)
    discount_codes_section = ""
    tools = [RECOMMEND_TOOL, SIZE_TOOL]
    if discount_codes:
        discount_codes_section = (
            "\nDiscount codes you can offer (rule 10 says when), with each product's exact price "
            "with the code:\n"
            + json.dumps([_code_for_prompt(d, priced_products) for d in discount_codes], ensure_ascii=False)
            + "\n"
        )
        tools.append(DISCOUNT_TOOL)
    elif given_codes:
        discount_codes_section = (
            "\nA discount code was ALREADY given in this conversation — you can't offer another one "
            "or a bigger discount (rule 10). Remind them of it if price comes up again:\n"
            + json.dumps([_code_for_prompt(d, priced_products) for d in given_codes], ensure_ascii=False)
            + "\n"
        )

    store_info_section = ""
    if merchant.store_info.strip():
        store_info_section = (
            "\nStore information (shipping, returns, payments, sizing — written by the store; "
            "it may be in any language, always answer in the customer's):\n"
            + merchant.store_info.strip()[:6000] + "\n"
        )
    shown_section = ""
    if shown_skus:
        shown_section = (
            "\nProducts already shown in this conversation (don't show them again unless the "
            "customer wants to buy one): " + ", ".join(shown_skus) + "\n"
        )
    if page_product:
        shown_section += (
            f"\nThe customer is browsing the product page of {page_product.sku} "
            f"({page_product.title}), and the chat opened by showing them that product with a "
            "try-on invitation. Treat it as the item they're asking about when they say \"it\" or "
            "\"this\". If they say they don't like it or want something else, ask nothing more and "
            "recommend 1-3 close alternatives (same kind of item and occasion, changing what they "
            f"disliked) with recommend_product. Don't recommend {page_product.sku} again unless they "
            "want to buy it.\n"
        )

    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        catalog_json=json.dumps(
            catalog_service.catalog_for_prompt(products, shown_skus), ensure_ascii=False
        ),
        currency=merchant.currency or "the store's currency",
        store_info_section=store_info_section,
        discount_codes_section=discount_codes_section,
        shown_section=shown_section,
    )

    try:
        result = _llm_chat(merchant, provider, system_prompt, clean_messages, tools)
    except llm.LLMError:
        return _cors_response({"ok": False, "error": "assistant_unavailable"}, status=502)
    if not result.reply_text and not result.tool_calls:
        # الموديل رجّع ولا شي (بيصير نادراً، خصوصاً بعد timeout): محاولة وحدة كمان قبل أي رد احتياطي.
        try:
            result = _llm_chat(merchant, provider, system_prompt, clean_messages, tools)
        except llm.LLMError:
            pass

    last_user_text = clean_messages[-1]["content"]
    purchase_intent = _has_purchase_intent(last_user_text)
    # "وينو؟ ما شفته" — الزبون بدو يشوف كرت منتج انحكى عنه: منسمح نعيد عرضه.
    see_again = _wants_to_see_it(last_user_text)
    # منتج سبق وانعرض ما منعيد كرته — إلا لما الزبون بدو يشتريه (الكرت فيه زر الشراء).
    blocked_skus = () if purchase_intent or see_again else shown_skus

    # بعض الموديلات أحياناً بتذكر منتج أو كود خصم بالنص العادي بدل ما تستخدم
    # الأداة المناسبة، رغم تعليمات واضحة بالبرومبت — هاد بيمنع ظهور كارت
    # المنتج/زر التجربة أو حقل discount_offer نهائياً. لما نكتشف هيك، منعيد
    # الطلب مع إجبار نفس الأداة، ومنحافظ على نص الرد الأصلي ونلزق عليه نتيجة الأداة.
    has_recommendation = any(c["name"] == "recommend_product" for c in result.tool_calls)
    names_a_product = any(
        p.title.lower() in result.reply_text.lower() for p in products if p.sku not in blocked_skus
    )
    force_tool = None
    if (
        discount_codes and not has_recommendation and not purchase_intent
        and not any(c["name"] == "offer_discount_code" for c in result.tool_calls)
        and _insists_after_price_talk(clean_messages, page_product)
    ):
        # الخطوة 2 من السلّم: حكى عن السعر، عرضنا عليه أرخص، وهو مصرّ على نفس القطعة — هون الكود.
        force_tool = "offer_discount_code"
    elif not has_recommendation and _said_yes_to_cheaper(clean_messages):
        # سألناه "تحب أوريك أرخص؟" وقال إيه: لازم يطلع كرت، مش بس حكي.
        force_tool = "recommend_product"
    elif result.tool_calls and not has_recommendation and names_a_product:
        # استدعى أداة تانية (غالباً الخصم) وسمّى منتج بالنص بدون كرت.
        force_tool = "recommend_product"
    elif not result.tool_calls:
        if purchase_intent or see_again:
            force_tool = "recommend_product"
        elif any(d.code in result.reply_text for d in discount_codes):
            force_tool = "offer_discount_code"
        else:
            no_exact_match_phrases = (
                "ما عنا", "ما عندنا", "ما في", "مو متوفر", "غير متوفر", "لا يوجد", "ليس لدينا", "للأسف",
            )
            if any(
                p.title.lower() in result.reply_text.lower()
                for p in products
                if p.sku not in blocked_skus
            ) or any(phrase in result.reply_text for phrase in no_exact_match_phrases):
                force_tool = "recommend_product"

    if force_tool:
        original_reply_text = result.reply_text
        try:
            # بالاستدعاء الإجباري الموديل بيكتب الـ reason بس، وبلا تذكير صريح كان
            # أحياناً يكتبه بلغة عشوائية (إسباني/كتالوني لزبون كاتب إنجليزي).
            forced_messages = clean_messages + (
                [{"role": "assistant", "content": original_reply_text}] if original_reply_text else []
            )
            forced_result = _llm_chat(
                merchant,
                provider,
                system_prompt + (
                    "\n\nThe customer's latest message is: "
                    + json.dumps(clean_messages[-1]["content"], ensure_ascii=False)
                    + ". Write every tool field in that message's language (Saudi dialect only if it's Arabic)."
                ),
                forced_messages,
                tools,
                force_tool=force_tool,
            )
            result = llm.LLMResult(
                reply_text=original_reply_text,
                tool_calls=result.tool_calls + forced_result.tool_calls,
            )
        except llm.LLMError:
            pass  # نضل مع الرد الأصلي بدل ما نفشّل الطلب كله

    lang = _customer_lang(clean_messages)
    recommendations, discount_offer, blocked_reason = _process_tool_calls(
        result.tool_calls, products, discount_codes, lang, blocked_skus, merchant.currency
    )
    reply_text = result.reply_text

    budget_ceiling = _extract_budget_ceiling(clean_messages)
    recommendations = _apply_budget(recommendations, budget_ceiling)

    # لو الموديل ذكر كلام خصم بالنص العادي بدون ما ينتج discount_offer حقيقي
    # من كود فعلي موجود — هاد اختلاق، مش مجرد نسيان استخدام الأداة (هيك مغطّى
    # فوق بـ force_tool). منعيد الطلب مرة وحدة مع تصحيح صريح إنه ما في خصم
    # فعلي، ومنستخدم نتيجة هالمحاولة كاملة بدل الرد الأصلي المختلق.
    # استثناء: تخفيض حقيقي على منتج (was_price) مش اختلاق.
    if _discount_claim_is_invented(
        reply_text, discount_offer, given_codes, recommendations, products, engaged_skus, all_codes,
    ):
        corrected_system_prompt = system_prompt + (
            "\n\nCORRECTION — read before replying: your previous reply mentioned a discount, "
            "code, or percentage-off that doesn't actually apply to this customer right now. Rewrite "
            "your reply to their last message WITHOUT any discount, code or percentage that isn't "
            "listed above — address what they actually asked using the product's real value, or "
            "a genuine alternative, instead."
        )
        try:
            corrected = _llm_chat(merchant, provider, corrected_system_prompt, clean_messages, tools)
            recommendations, discount_offer, blocked_reason = _process_tool_calls(
                corrected.tool_calls, products, discount_codes, lang, blocked_skus, merchant.currency
            )
            recommendations = _apply_budget(recommendations, budget_ceiling)
            reply_text = corrected.reply_text or reply_text
        except llm.LLMError:
            pass  # نضل مع الرد الأصلي بدل ما نفشّل الطلب كله

    size_advice = _size_advice(
        result.tool_calls, merchant, products, page_product, shown_skus, lang,
    )

    if not reply_text:
        # لو الموديل رجع بس tool_use بدون نص، منضمن إنه الزبون ما يستنى رد
        # فاضي أو رد عام مالوش علاقة بالسياق بالشات. قبل شبكة اللغة، لأنه الـ reason
        # نفسه ممكن يطلع بلغة غلط.
        if recommendations and purchase_intent:
            reply_text = PURCHASE_REPLY[lang]
            recommendations[0]["reason"] = reply_text
        elif any(r["reason"].strip() for r in recommendations):
            reply_text = next(r["reason"] for r in recommendations if r["reason"].strip())
        elif recommendations:
            # كرت بلا نص ولا سبب: منطلب من الموديل نص الرد مرة وحدة، وإلا جملة ثابتة.
            reply_text = _text_for_silent_card(
                provider, system_prompt, clean_messages, tools, recommendations[0], lang, merchant=merchant,
            )
            recommendations[0]["reason"] = reply_text
        elif blocked_reason:
            reply_text = blocked_reason
        elif discount_offer:
            reply_text = FALLBACK_DISCOUNT_REPLY[lang].format(**discount_offer)
        elif size_advice:
            reply_text = size_advice["text"]
        elif any(c["name"] == "recommend_size" for c in result.tool_calls):
            # الموديل نادى أداة المقاس قبل ما ياخد القياسات — منسأل عنها بدل رد عام.
            reply_text = SIZE_REPLY[lang]["ask"]
        else:
            reply_text = FALLBACK_REPHRASE_REPLY[lang]

    # شبكة أمان للغة: زبون كاتب بحروف عربية لازم يجيه رد فيه حروف عربية، والعكس.
    # (الموديلات الرخيصة نادراً بتغلط وبترد بلغة تانية.) منعيد مرة وحدة بتصحيح صريح.
    if reply_text and _script_mismatch(last_user_text, reply_text):
        corrected_system_prompt = system_prompt + (
            "\n\nCORRECTION — your previous reply was written in the wrong language. The customer's "
            "last message is: " + json.dumps(last_user_text, ensure_ascii=False) + ". Reply ONLY in "
            "that exact language and script (Saudi dialect if it's Arabic) — including every tool `reason`."
        )
        try:
            corrected = _llm_chat(merchant, provider, corrected_system_prompt, clean_messages, tools)
            new_recs, new_offer, new_blocked_reason = _process_tool_calls(
                corrected.tool_calls, products, discount_codes, lang, blocked_skus, merchant.currency
            )
            # التصحيح كمان ممكن يرجع كرت بلا نص — وقتها الـ reason تبعه هو الرد.
            new_reply = corrected.reply_text or (new_recs[0]["reason"] if new_recs else new_blocked_reason)
            if new_reply and not _script_mismatch(last_user_text, new_reply):
                blocked_reason = new_blocked_reason
                reply_text = new_reply
                recommendations = _apply_budget(new_recs, budget_ceiling) or recommendations
                discount_offer = new_offer or discount_offer
        except llm.LLMError:
            pass

    # ملاحظات الموديل لنفسه طلعت بالرد ("Avoid English. Could ask category..."): إعادة صياغة وحدة،
    # وإذا ضلت، منقص الرد عند أول ملاحظة. ما بيوصل للزبون ولا حرف منها.
    allowed_latin = _allowed_latin_words(products, all_codes, merchant.currency)
    if reply_text and _leaked_notes(reply_text, lang, allowed_latin):
        corrected_system_prompt = system_prompt + (
            "\n\nCORRECTION — your previous reply included your own notes/planning to yourself. Write ONLY "
            "the message the customer should read, in their language, nothing else."
        )
        try:
            corrected = _llm_chat(merchant, provider, corrected_system_prompt, clean_messages, tools)
            new_recs, new_offer, new_blocked_reason = _process_tool_calls(
                corrected.tool_calls, products, discount_codes, lang, blocked_skus, merchant.currency
            )
            new_reply = corrected.reply_text or (new_recs[0]["reason"] if new_recs else new_blocked_reason)
            if new_reply and not _script_mismatch(last_user_text, new_reply) and \
                    not _leaked_notes(new_reply, lang, allowed_latin):
                reply_text, recommendations = new_reply, _apply_budget(new_recs, budget_ceiling)
                discount_offer = new_offer or discount_offer
                result = llm.LLMResult(reply_text=new_reply, tool_calls=corrected.tool_calls)
        except llm.LLMError:
            pass
        reply_text = _cut_notes(reply_text, lang, allowed_latin) or FALLBACK_REPHRASE_REPLY[lang]
        for rec in recommendations:
            rec["reason"] = _cut_notes(rec["reason"], lang, allowed_latin)

    by_sku_all = {p.sku: p for p in products}
    # أول "غالي" (الخطوة 1 من السلّم): منسأل "تحب أوريك أرخص؟" قبل ما نعرض شي — إلا إذا قال ميزانية.
    if (
        recommendations and engaged_skus and not given_codes and not purchase_intent and not see_again
        and _price_signal(last_user_text) and not code_moment
        and not BUDGET_PATTERN.search(discounts.normalize_digits(last_user_text).lower())
    ):
        corrected_system_prompt = system_prompt + (
            "\n\nCORRECTION — this is the FIRST time they pushed back on price (rule 8a step 1). Don't show "
            "any product yet: acknowledge it, reframe the value of the product they're looking at in one "
            "sentence, and ask ONE short question — would they like to see something cheaper?"
        )
        try:
            corrected = _llm_chat(merchant, provider, corrected_system_prompt, clean_messages, tools)
            new_reply = (corrected.reply_text or "").strip()
        except llm.LLMError:
            new_reply = ""
        recommendations = []
        reply_text = new_reply if new_reply and not _script_mismatch(last_user_text, new_reply) \
            else STEP1_REPLY[lang]

    # زبون قال إنه رجال: ما منعرضله لبس نسائي إلا كهدية. إعادة صياغة وحدة، وإذا ضل، منشيل الكرت.
    if saudi.male_revealed(clean_messages):
        wrong = _womens_cards_for_a_man(recommendations, result.tool_calls, products, clean_messages)
        if wrong and _asks_for_womens_item(last_user_text):
            # رجال طالب شي بناتي/نسائي: أكيد هدية. الزر بيصير لصاحبة الهدية، وأي دعوة
            # يرفع صورته هو بتنشال من الرد.
            for rec in recommendations:
                if rec["sku"] in wrong:
                    rec["tryon_button_label"] = TRYON_BUTTON_LABELS[lang]["gift"]
                    rec["reason"] = _strip_tryon_invites(rec["reason"]) or rec["reason"]
            reply_text = _strip_tryon_invites(reply_text) or GIFT_REPLY[lang]
        elif wrong:
            corrected_system_prompt = system_prompt + (
                "\n\nCORRECTION — the customer told you he is a man, and your reply showed women's "
                "clothing (" + ", ".join(wrong) + ") as if for him. Rewrite your reply: show only men's "
                "items, or if nothing fits say so briefly and ask whether it's a gift (rule 2b)."
            )
            try:
                corrected = _llm_chat(merchant, provider, corrected_system_prompt, clean_messages, tools)
                new_recs, new_offer, new_blocked_reason = _process_tool_calls(
                    corrected.tool_calls, products, discount_codes, lang, blocked_skus, merchant.currency
                )
                new_reply = corrected.reply_text or (new_recs[0]["reason"] if new_recs else new_blocked_reason)
                if new_reply and not _script_mismatch(last_user_text, new_reply):
                    reply_text, recommendations = new_reply, _apply_budget(new_recs, budget_ceiling)
                    discount_offer = new_offer or discount_offer
                    result = llm.LLMResult(reply_text=new_reply, tool_calls=corrected.tool_calls)
            except llm.LLMError:
                pass
            still = set(_womens_cards_for_a_man(recommendations, result.tool_calls, products, clean_messages))
            recommendations = [r for r in recommendations if r["sku"] not in still]

    # ما منعرف مين رح يلبسها والمتجر فيه رجالي ونسائي: ما منعرض لبس إله جنس قبل ما نسأل.
    elif page_product is None and _wearer_unknown(clean_messages, products):
        gendered = [r["sku"] for r in recommendations if _product_gender(by_sku_all.get(r["sku"]))]
        if gendered:
            corrected_system_prompt = system_prompt + (
                "\n\nCORRECTION — you don't know yet whether this is for a man or a woman (they haven't "
                "said), and you showed gendered clothing. Don't show any product now: reply with ONE short "
                "question asking whether they want men's or women's."
            )
            try:
                corrected = _llm_chat(merchant, provider, corrected_system_prompt, clean_messages, tools)
                new_reply = (corrected.reply_text or "").strip()
            except llm.LLMError:
                new_reply = ""
            recommendations = [r for r in recommendations if r["sku"] not in gendered]
            reply_text = new_reply if new_reply and not _script_mismatch(last_user_text, new_reply) \
                else WHO_IS_IT_FOR_REPLY[lang]

    # اللهجة والمخاطبة بالعربي: «هال» والأفعال المؤنثة الشائعة بتتصلّح بالكود، وأي كلمة
    # شامية/مصرية أو فعل مؤنث ضل بالرد → إعادة صياغة وحدة، ومنآخد الأنظف.
    if lang == "ar" and reply_text:
        female = saudi.female_revealed(clean_messages)
        reply_text, recommendations = _saudize(reply_text, recommendations, female)
        problems = _dialect_problems(reply_text, recommendations, female)
        if problems:
            corrected_system_prompt = system_prompt + (
                "\n\nCORRECTION — your previous reply used words that aren't everyday Saudi dialect or "
                "addressed the customer in the feminine without any sign she's a woman: "
                + "، ".join(problems) + ". Rewrite your reply (and every tool `reason`) in everyday "
                "Saudi dialect, addressing the customer in the masculine/neutral form."
            )
            try:
                corrected = _llm_chat(merchant, provider, corrected_system_prompt, clean_messages, tools)
                new_recs, new_offer, new_blocked_reason = _process_tool_calls(
                    corrected.tool_calls, products, discount_codes, lang, blocked_skus, merchant.currency
                )
                new_reply = corrected.reply_text or (new_recs[0]["reason"] if new_recs else new_blocked_reason)
                if new_reply and not _script_mismatch(last_user_text, new_reply):
                    new_reply, new_recs = _saudize(new_reply, _apply_budget(new_recs, budget_ceiling), female)
                    if len(_dialect_problems(new_reply, new_recs, female)) < len(problems):
                        reply_text = new_reply
                        recommendations = new_recs or recommendations
                        discount_offer = new_offer or discount_offer
            except llm.LLMError:
                pass

    # دعوة "ارفع صورتك" مرة وحدة بس: إذا انعرضت قبل وما في كرت جديد هالمرة، منشيلها.
    already_invited = any(
        m["role"] == "assistant" and TRYON_INVITE.search(m["content"]) for m in clean_messages[:-1]
    )
    if already_invited and not recommendations and reply_text and TRYON_INVITE.search(reply_text):
        reply_text = _strip_tryon_invites(reply_text) or reply_text

    # بعد ما انعطى الكود، "راعينا" ما بتنجاوب بـ"أبشر" وبعدين نفس العرض — منشيل كلمة الموافقة من أول الرد.
    if given_codes and not discount_offer and reply_text and _price_signal(last_user_text):
        reply_text = GRANTING_OPENER.sub("", reply_text, count=1).lstrip() or reply_text
        if not ALREADY_CARED.search(reply_text):
            # الزبون لازم يحس إنه انراعى أصلاً، مش إنه عم ياخد نفس العرض ببرود.
            reply_text = CARE_OPENER[lang] + " " + reply_text

    # الرد النصي لازم يطابق العرض المنظّم: لو في discount_offer حقيقي بس
    # الموديل ما ذكره بالنص، منضيف جملة مبنية من بيانات الكود الفعلية بس.
    # بعد الـ fallback: لما الموديل يرجّع أدوات بلا نص، الرد بيتعبّى من reason
    # البطاقة وما فيه الكود.
    if discount_offer:
        discount_offer = _price_the_offer(
            discount_offer, products, engaged_skus, recommendations, merchant.currency
        )
    elif given_codes and reply_text:
        # تذكير بكود انعطى قبل: إذا الرد ذكره، منحط سعره الصحيح جنبه.
        reminded = next((c for c in given_codes if c.code.lower() in reply_text.lower()), None)
        if reminded is None and _price_signal(last_user_text):
            # الزبون رجع حكى عن السعر/الخصم والرد نسي الكود اللي معه: منذكّره فيه بسعره الصحيح.
            reminder = _price_the_offer(
                {"code": given_codes[0].code, "description": given_codes[0].description,
                 "_sku": _code_focus_sku(clean_messages, given_codes[0], products)},
                products, engaged_skus, recommendations, merchant.currency,
            )
            if _mentions_any_code_price(reply_text, given_codes[0], products):
                # السعر موجود بس الكود مكتوب غلط (مثلاً "هلا عشرة"): منحط الكود بحروفه الصح بس.
                reply_text = reply_text + " " + CODE_ONLY_LINE[lang].format(code=given_codes[0].code)
            elif reminder.get("new_price"):
                reply_text = reply_text + " " + _offer_line(DISCOUNT_REMINDER_LINE, lang, reminder)
        elif reminded is not None and not _mentions_any_code_price(reply_text, reminded, products):
            reminder = _price_the_offer(
                {"code": reminded.code, "description": reminded.description,
                 "_sku": _code_focus_sku(clean_messages, reminded, products)},
                products, engaged_skus, recommendations, merchant.currency,
            )
            if reminder.get("new_price") and not discounts.mentions_amount(reply_text, reminder["new_price"]):
                reply_text = reply_text + " " + _offer_line(DISCOUNT_PRICE_LINE, lang, reminder)
    if discount_offer and reply_text and discount_offer["code"] not in reply_text:
        reply_text = reply_text + "\n\n" + DISCOUNT_APPENDIX[lang].format(**discount_offer)
    # السعر بعد الكود محسوب بالكود — لو الموديل ما ذكره صح، منضيفه نحنا.
    if (
        discount_offer and reply_text and discount_offer.get("new_price")
        and not discounts.mentions_amount(reply_text, discount_offer["new_price"])
    ):
        reply_text = reply_text + " " + _offer_line(DISCOUNT_PRICE_LINE, lang, discount_offer)
    # المقاس من الحساب بالكود — الموديل ممنوع يذكره بنفسه، فمنضيفه للرد.
    if size_advice and size_advice["text"] not in reply_text:
        reply_text = reply_text + "\n\n" + size_advice["text"]

    _log_conversation(merchant, session_id, clean_messages, reply_text, recommendations, discount_offer)

    return _cors_response(
        {
            "ok": True,
            "reply": reply_text,
            "recommendation": recommendations[0] if recommendations else None,
            "recommendations": recommendations,
            "discount_offer": discount_offer,
            "size_advice": {k: v for k, v in size_advice.items() if k != "text"} if size_advice else None,
        }
    )


def _measurement(call_input, key, measure):
    try:
        value = float(call_input.get(key))
    except (TypeError, ValueError):
        return None
    low, high = MEASUREMENT_BOUNDS[measure]
    return value if low <= value <= high else None


def _size_chart_for(merchant, product):
    """جدول الفئة إذا التاجر عامله، وإلا جدوله العام، وإلا الجدول القياسي."""
    charts = list(merchant.size_charts.all())
    category = (product.category or "").lower()
    for chart in charts:
        if chart.category and chart.category.lower() in category:
            return chart.chart, False
    general = next((c for c in charts if not c.category), None)
    if general:
        return general.chart, False
    return sizing.DEFAULT_CHART, True


def _size_advice(tool_calls, merchant, products, page_product, shown_skus, lang):
    call = next((c for c in tool_calls if c["name"] == "recommend_size"), None)
    if call is None:
        return None
    call_input = call.get("input") or {}
    measurements = {
        measure: _measurement(call_input, key, measure)
        for measure, key in (("height", "height_cm"), ("weight", "weight_kg"), ("waist", "waist_cm"))
    }
    measurements = {k: v for k, v in measurements.items() if v is not None}
    if not measurements:
        return None
    sku = call_input.get("sku", "")
    product = next((p for p in products if p.sku == sku), None) or (
        merchant.products.filter(sku=sku).first() if sku else None
    )
    if product is None:
        # الموديل ما حدد المنتج — منحسب لمنتج الصفحة أو آخر منتج انعرض.
        product = page_product or (
            merchant.products.filter(sku=shown_skus[-1]).first() if shown_skus else None
        )
    if product is None:
        return None
    chart, approximate = _size_chart_for(merchant, product)
    available_sizes = sizing.product_sizes(product)
    chart_sizes = {str(row["size"]).strip().upper() for row in chart}
    if available_sizes and not chart_sizes & {s.strip().upper() for s in available_sizes}:
        # مقاسات المنتج من نظام تاني (أحذية 36-45 مثلاً) — الجدول ما بينطبق عليه.
        return None
    advice = sizing.advise(chart, measurements, available_sizes)
    if advice is None:
        return None
    texts = SIZE_REPLY[lang]
    if advice["available"]:
        text = texts["fit"].format(title=product.title, size=advice["size"])
    elif advice["alternative"]:
        text = texts["missing"].format(title=product.title, **advice)
    else:
        text = texts["missing_none"].format(title=product.title, size=advice["size"])
    if approximate:
        text += texts["approx"]
    if advice["available"]:
        text += texts["cta"]
    card = {
        **_product_card(product, merchant.currency),
        "reason": "",
        "tryon_supported": product.supports_tryon,
        "tryon_button_label": TRYON_BUTTON_LABELS[lang]["self"],
    }
    return {**advice, "sku": product.sku, "approximate": approximate, "text": text, "card": card}


@csrf_exempt
@require_http_methods(["POST", "OPTIONS"])
def event(request):
    """أحداث من الودجت لقياس البيع: ضغطة شراء، إضافة للسلة."""
    if request.method == "OPTIONS":
        return _cors_response({}, status=200)
    limited = _throttle(request, ("event_ip", None))
    if limited:
        return limited
    merchant, error_response = _authenticate(request)
    if error_response:
        return error_response
    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return _cors_response({"ok": False, "error": "invalid_json"}, status=400)
    field = WIDGET_EVENTS.get(body.get("type"))
    session_id = _clean_session_id(body.get("session_id"))
    if not field or not session_id:
        return _cors_response({"ok": False, "error": "invalid_event"}, status=400)
    conversation = Conversation.objects.filter(merchant=merchant, session_id=session_id).first()
    if conversation is not None:
        setattr(conversation, field, getattr(conversation, field) + 1)
        update_fields = [field, "updated_at"]
        cart_id = str(body.get("cart_id") or "").strip()[:64]
        if cart_id:
            conversation.platform_cart_id = cart_id
            update_fields.append("platform_cart_id")
        sku = str(body.get("sku") or "").strip()[:64]
        # بس SKU من كتالوج هالتاجر — حتى ما يكتب الودجت (علني) قيم عشوائية بالمحادثة.
        if sku and sku not in conversation.acted_skus and merchant.products.filter(sku=sku).exists():
            conversation.acted_skus = [*conversation.acted_skus, sku]
            update_fields.append("acted_skus")
        conversation.save(update_fields=update_fields)
    return _cors_response({"ok": True})


def _bare_host(value):
    host = (value or "").strip().lower()
    if "://" in host:
        host = urlsplit(host).netloc
    host = host.split("/")[0].split(":")[0]
    return host[4:] if host.startswith("www.") else host


@require_http_methods(["GET", "OPTIONS"])
def zid_store_key(request):
    """سكربت زد (نفسه لكل المتاجر) بيبعت دومين الصفحة — منرجّع مفتاح الودجت
    للمتجر يلي رابطه (store_url من زد) بنفس الدومين."""
    if request.method == "OPTIONS":
        return _cors_response({}, status=200)
    host = _bare_host(request.GET.get("host", ""))[:255]
    connection = None
    if host:
        for candidate in ZidConnection.objects.filter(
            is_active=True, store_url__icontains=host,
        ).select_related("merchant"):
            if _bare_host(candidate.store_url) == host:
                connection = candidate
                break
    if connection is None or not connection.merchant.is_active:
        return _cors_response({"ok": False, "error": "store_not_connected"}, status=404)
    response = _cors_response({"ok": True, "store_key": connection.merchant.token})
    response["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return response


@require_http_methods(["GET", "OPTIONS"])
def shopify_store_key(request):
    """Shopify app embed block (نفسه لكل المتاجر) بيبعت نطاق myshopify.com —
    منرجّع مفتاح الودجت للمتجر المثبّت. المفتاح أصلاً علني (بينحط بصفحات المتجر)."""
    if request.method == "OPTIONS":
        return _cors_response({}, status=200)
    shop = (request.GET.get("shop") or "").strip().lower()
    if not shopify_service.is_valid_shop_domain(shop):
        return _cors_response({"ok": False, "error": "invalid_shop"}, status=400)
    connection = (
        ShopifyConnection.objects.filter(
            shop_domain=shop, is_active=True, uninstalled_at__isnull=True,
        )
        .select_related("merchant")
        .first()
    )
    if connection is None or not connection.merchant.is_active:
        return _cors_response({"ok": False, "error": "store_not_connected"}, status=404)
    response = _cors_response({"ok": True, "store_key": connection.merchant.token})
    response["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return response


@require_http_methods(["GET", "OPTIONS"])
def salla_store_key(request, store_id):
    """سكربت سلة (نفسه لكل المتاجر) بيعرف بس رقم المتجر — منرجّعله مفتاح
    الودجت تبع هالمتجر. المفتاح أصلاً علني (بينحط بصفحات المتجر)."""
    if request.method == "OPTIONS":
        return _cors_response({}, status=200)
    connection = (
        SallaConnection.objects.filter(salla_merchant_id=str(store_id)[:32], is_active=True)
        .select_related("merchant")
        .first()
    )
    if connection is None or not connection.merchant.is_active:
        return _cors_response({"ok": False, "error": "store_not_connected"}, status=404)
    response = _cors_response({"ok": True, "store_key": connection.merchant.token})
    response["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return response



# Shopify (وسلة لاحقاً) بيحطوا المنتج نفسه على أكتر من مسار: /products/x،
# /collections/y/products/x، /ar/products/x — الـ handle هو الثابت بينهم.
PRODUCT_HANDLE_PATTERN = re.compile(r"/products/([^/]+)")
# سلة: صفحة المنتج بتنتهي برقمه (/ar/اسم-المنتج/p123456) — الاسم واللغة بيتغيّروا،
# الرقم ثابت.
SALLA_PRODUCT_ID_PATTERN = re.compile(r"/p(\d+)$")


def _url_path(url):
    try:
        path = urlsplit(url or "").path
    except ValueError:
        return ""
    return unquote(path).rstrip("/").lower()


def _find_page_product(merchant, page_url):
    """المنتج يلي الزبون فاتح صفحته، أو None. منطابق على المسار بس (بدون
    الدومين) لأنه نفس المتجر ممكن ينفتح من دومينه الخاص أو من myshopify.com،
    والمنتجات أصلاً محصورة بتاجر هالتوكن."""
    path = _url_path(page_url)
    if not path:
        return None
    products = merchant.products.filter(in_stock=True).exclude(product_url="")
    handle_match = PRODUCT_HANDLE_PATTERN.search(path)
    if handle_match:
        handle = handle_match.group(1)
        for product in products.filter(product_url__icontains=handle):
            product_match = PRODUCT_HANDLE_PATTERN.search(_url_path(product.product_url))
            if product_match and product_match.group(1) == handle:
                return product
        return None
    salla_match = SALLA_PRODUCT_ID_PATTERN.search(path)
    if salla_match:
        product_id = salla_match.group(1)
        for product in products.filter(product_url__icontains=f"/p{product_id}"):
            product_match = SALLA_PRODUCT_ID_PATTERN.search(_url_path(product.product_url))
            if product_match and product_match.group(1) == product_id:
                return product
        # منتج من غير رابط محفوظ بس رقمه معروف (من المزامنة)
        return merchant.products.filter(in_stock=True, external_id=product_id).first()
    return next((p for p in products if _url_path(p.product_url) == path), None)


@csrf_exempt
@require_http_methods(["POST", "OPTIONS"])
def page_product(request):
    """الودجت بيسأل عند التحميل: هالصفحة صفحة منتج من الكتالوج؟ لو إيه
    منرجّع كرته حتى يفتح المحادثة عليه مباشرة. وكمان هل التجربة متاحة لهالزبون (رصيد، سقف يومي، حده)."""
    if request.method == "OPTIONS":
        return _cors_response({}, status=200)
    limited = _throttle(request, ("pageproduct_ip", None))
    if limited:
        return limited
    merchant, error_response = _authenticate(request)
    if error_response:
        return error_response
    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return _cors_response({"ok": False, "error": "invalid_json"}, status=400)
    page_url = str(body.get("page_url") or "")[:2000]
    availability = quota.availability(
        merchant, quota.clean_shopper_id(body.get("shopper_id")), ratelimit.ip_hash(request),
    )
    tryon_state = {
        "shopper_tryons_left": availability["shopper_tryons_left"],
        "tryon_available": availability["tryon_available"],
        "tryon_retry_after_seconds": availability["retry_after_seconds"],
    }
    product = _find_page_product(merchant, page_url)
    if product is None:
        return _cors_response({"ok": True, "product": None, **tryon_state})
    return _cors_response(
        {
            "ok": True,
            "product": {
                **_product_card(product, merchant.currency),
                "tryon_supported": product.supports_tryon,
                "tryon_button_label": TRYON_BUTTON_LABELS["ar"]["self"],
            },
            **tryon_state,
        }
    )

TRYON_PROMPT = (
    "A photorealistic, high-quality photo of the exact same person from the first image, now "
    "wearing the exact clothing item shown in the second image, fitted naturally and accurately "
    "to their body. Keep the person's face, identity, body shape, and pose completely unchanged — "
    "only change the outfit. Preserve the same framing and zoom level as the first image — if it "
    "is a close-up face photo, keep it a natural close-up portrait and do not zoom in further or "
    "enlarge the face disproportionately; if it shows more of the body, keep that same amount of "
    "body visible. Flattering, professional e-commerce studio lighting, sharp focus, "
    "true-to-life fabric color and texture, no distortion or warping. The result should look like "
    "a real photo the customer would be excited to see of themselves — polished enough to convince "
    "them to buy."
)


def _record_tryon_event(merchant, session_id, product, sku, success, error="", shopper_id="", ip_hash=""):
    """بنسجّل محاولة التجربة للإحصائيات — أي خطأ بالتسجيل ما لازم يكسر الرد."""
    try:
        with transaction.atomic():
            TryOnEvent.objects.create(
                merchant=merchant, session_id=session_id or "", shopper_id=shopper_id or "",
                ip_hash=ip_hash or "", product=product, sku=sku[:64], success=success, error=error,
            )
    except Exception:
        logger.exception("tryon_event_record_failed merchant=%s sku=%s", merchant.pk, sku)


def _notify_quota_alerts(merchant):
    """تنبيه التاجر بالرصيد بعد تجربة ناجحة — ما لازم يكسر الرد أبداً."""
    try:
        from .services import quota_alerts

        quota_alerts.maybe_send_quota_alerts(merchant)
    except Exception:
        logger.exception("quota_alert_failed merchant=%s", merchant.pk)


@csrf_exempt
@require_http_methods(["POST", "OPTIONS"])
def tryon(request):
    if request.method == "OPTIONS":
        return _cors_response({}, status=200)

    # حد الـIP قبل أي شغل تقيل (رفع الصورة واستعلامات القاعدة).
    limited = _throttle(request, ("tryon_ip", None))
    if limited:
        return limited

    token_value = request.headers.get("X-Api-Token", "").strip()
    if not token_value:
        return _cors_response({"ok": False, "error": "missing_token"}, status=401)

    sku = (request.POST.get("sku") or "").strip()
    photo = request.FILES.get("photo")
    if not sku or not photo:
        return _cors_response({"ok": False, "error": "sku_and_photo_required"}, status=400)
    if photo.size > MAX_PHOTO_BYTES:
        return _cors_response({"ok": False, "error": "photo_too_large"}, status=400)

    if not settings.KIEAI_API_KEY:
        return _cors_response({"ok": False, "error": "tryon_not_configured"}, status=503)

    merchant = ApiToken.objects.filter(token=token_value).first()
    if merchant is None:
        return _cors_response({"ok": False, "error": "invalid_token"}, status=401)
    if not merchant.is_active:
        return _cors_response({"ok": False, "error": "token_disabled"}, status=403)
    limited = _throttle(request, ("tryon_token", merchant.token))
    if limited:
        return limited

    product = Product.objects.filter(merchant=merchant, sku=sku).first()
    if product is None:
        return _cors_response({"ok": False, "error": "product_not_found"}, status=404)

    session_id = _clean_session_id(request.POST.get("session_id"))
    shopper_id = quota.clean_shopper_id(request.POST.get("shopper_id"))
    ip_hash = ratelimit.ip_hash(request)

    # حجز ذرّي من الحوض المشترك قبل التوليد (بيمنع تجاوز الرصيد مع الطلبات المتزامنة).
    reserved = quota.reserve(merchant.pk, shopper_id, ip_hash)
    if not reserved.ok:
        if reserved.reason == quota.REASON_TOKEN_DISABLED:
            return _cors_response({"ok": False, "error": "token_disabled"}, status=403)
        if reserved.reason == quota.REASON_INVALID_TOKEN:
            return _cors_response({"ok": False, "error": "invalid_token"}, status=401)
        if reserved.reason == quota.REASON_QUOTA_EXCEEDED:
            return _cors_response({"ok": False, "error": "quota_exceeded", "remaining": 0}, status=200)
        if reserved.reason == quota.REASON_STORE_DAILY_LIMIT:
            return _cors_response(
                {"ok": False, "error": "store_daily_limit", "retry_after_seconds": reserved.retry_after_seconds},
                status=200,
            )
        return _cors_response(
            {
                "ok": False, "error": "shopper_limit_reached", "shopper_remaining": 0,
                "retry_after_seconds": reserved.retry_after_seconds,
            },
            status=200,
        )

    try:
        try:
            image_url = kieai.generate_tryon(
                api_key=settings.KIEAI_API_KEY,
                person_photo=photo,
                person_filename=photo.name,
                product_image_url=product.image_url,
                prompt=TRYON_PROMPT,
            )
        except kieai.TryOnError as exc:
            quota.release(reserved.reservation)
            _record_tryon_event(
                merchant, session_id, product, sku, success=False, error=str(exc)[:120],
                shopper_id=shopper_id, ip_hash=ip_hash,
            )
            return _cors_response({"ok": False, "error": str(exc)}, status=502)

        # الحجز بيتحوّل لخصم فعلي بمعاملة وحدة مع تسجيل التجربة الناجحة.
        merchant, _consume = quota.finalize_success(
            merchant.pk, reserved.reservation, shopper_id, ip_hash, session_id, sku, product,
        )
    except Exception:
        logger.exception("tryon_failed merchant=%s sku=%s", merchant.pk, sku)
        quota.release(reserved.reservation)
        _record_tryon_event(
            merchant, session_id, product, sku, success=False, error="internal_error",
            shopper_id=shopper_id, ip_hash=ip_hash,
        )
        return _cors_response({"ok": False, "error": "tryon_failed"}, status=502)

    if session_id:
        conversation = Conversation.objects.filter(merchant=merchant, session_id=session_id).first()
        if conversation is not None:
            conversation.tryons += 1
            conversation.save(update_fields=["tryons", "updated_at"])

    _notify_quota_alerts(merchant)

    return _cors_response(
        {
            "ok": True,
            "image_url": image_url,
            "remaining": quota.quota_status(merchant)["remaining"],
            "shopper_remaining": quota.shopper_status(merchant, shopper_id, ip_hash)["remaining"],
        }
    )
