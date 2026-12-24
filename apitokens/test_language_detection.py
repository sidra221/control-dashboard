from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from .i18n import detect_language, get_translations, t


def _req(accept=None, session=None):
    kw = {"HTTP_ACCEPT_LANGUAGE": accept} if accept is not None else {}
    r = RequestFactory().get("/", **kw)
    r.session = session if session is not None else {}
    return r


class DetectLanguageTests(SimpleTestCase):
    def test_missing_header_defaults_to_english(self):
        self.assertEqual(detect_language(_req()), "en")

    def test_english_and_arabic_headers(self):
        self.assertEqual(detect_language(_req("en-US,en;q=0.9")), "en")
        self.assertEqual(detect_language(_req("ar")), "ar")
        self.assertEqual(detect_language(_req("ar-SA,ar;q=0.9,en;q=0.8")), "ar")

    def test_first_supported_by_quality_wins(self):
        self.assertEqual(detect_language(_req("fr-FR,ar;q=0.8,en;q=0.5")), "ar")
        self.assertEqual(detect_language(_req("en;q=0.4,ar;q=0.9")), "ar")
        self.assertEqual(detect_language(_req("ar;q=0,en;q=0.1")), "en")

    def test_unsupported_or_garbage_falls_back_to_english(self):
        for header in ("fr-FR,de;q=0.7", "*", "", ";;;,,q=x", "ar;q=abc", "\x00\xff garbage"):
            self.assertEqual(detect_language(_req(header)), "en", header)

    def test_explicit_session_choice_is_authoritative(self):
        self.assertEqual(detect_language(_req("ar", {"lang": "en"})), "en")
        self.assertEqual(detect_language(_req("en", {"lang": "ar"})), "ar")
        self.assertEqual(detect_language(_req("ar", {"lang": "xx"})), "ar")

    def test_custom_default(self):
        self.assertEqual(detect_language(_req(), default="ar"), "ar")
        self.assertEqual(detect_language(_req("en"), default="ar"), "en")

    def test_t_and_get_translations_default_english(self):
        self.assertEqual(t("copy", "zz"), "Copy")
        self.assertEqual(get_translations(None)["copy"], "Copy")
        self.assertEqual(t("copy", "ar"), "نسخ")


class PortalLanguageIntegrationTests(TestCase):
    def test_login_page_follows_accept_language(self):
        url = reverse("portal:login")
        self.assertIn('lang="en" dir="ltr"', self.client.get(url).content.decode())
        r = self.client.get(url, HTTP_ACCEPT_LANGUAGE="ar-SA,ar;q=0.9")
        self.assertIn('lang="ar" dir="rtl"', r.content.decode())

    def test_session_choice_beats_header(self):
        self.client.post("/set-language/", {"lang": "en"})
        r = self.client.get(reverse("portal:login"), HTTP_ACCEPT_LANGUAGE="ar")
        self.assertIn('lang="en" dir="ltr"', r.content.decode())


class ZidAppLanguageTests(TestCase):
    def test_zid_error_page_arabic_by_default_english_on_request(self):
        with self.settings(ZID_CLIENT_ID=""):
            ar = self.client.get(reverse("zid-install")).content.decode()
            en = self.client.get(reverse("zid-install"), HTTP_ACCEPT_LANGUAGE="en-US").content.decode()
        self.assertIn('lang="ar" dir="rtl"', ar)
        self.assertIn("الخدمة غير متاحة مؤقتاً", ar)
        self.assertIn('lang="en" dir="ltr"', en)
        self.assertIn("Service temporarily unavailable", en)
