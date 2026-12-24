import re

from django.test import TestCase


def _visible_arabic(html):
    html = re.sub(r"<!--.*?-->|<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
    return set(re.findall(r"[؀-ۿ]+", html))


class LandingLanguagePathsTests(TestCase):
    def test_arabic_path(self):
        res = self.client.get("/ar/")
        html = res.content.decode()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Language"], "ar")
        self.assertIn('<html lang="ar" dir="rtl">', html)
        self.assertIn('<link rel="canonical" href="http://testserver/ar/">', html)
        self.assertIn('hreflang="en" href="http://testserver/en/"', html)
        self.assertIn('href="/en/"', html)  # زر التبديل

    def test_english_path_is_translated_on_server(self):
        res = self.client.get("/en/")
        html = res.content.decode()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Language"], "en")
        self.assertIn('<html lang="en" dir="ltr">', html)
        self.assertIn("<title>PEPLO — a smart sales assistant for your online store</title>", html)
        self.assertIn('<link rel="canonical" href="http://testserver/en/">', html)
        self.assertIn('href="/ar/"', html)
        # ما بيضل عربي ظاهر إلا زر التبديل نفسه
        self.assertEqual(_visible_arabic(html), {"عربي", "التبديل", "إلى", "العربية"})
        # {privacy} اتبدّل برابط حقيقي
        self.assertNotIn("{privacy}", html)
        self.assertIn('href="/privacy/"', html)

    def test_root_picks_language(self):
        # الافتراضي إنجليزي (بدون إشارة لغة، أو لغة غير مدعومة)
        self.assertEqual(self.client.get("/").headers["Location"], "/en/")
        self.assertEqual(self.client.get("/", HTTP_ACCEPT_LANGUAGE="fr-FR").headers["Location"], "/en/")
        # متصفح عربي -> عربي
        self.assertEqual(self.client.get("/", HTTP_ACCEPT_LANGUAGE="ar-SA,ar;q=0.9").headers["Location"], "/ar/")
        self.assertEqual(self.client.get("/?lang=ar", HTTP_ACCEPT_LANGUAGE="en").headers["Location"], "/ar/")

    def test_cookie_beats_browser_language(self):
        self.client.get("/ar/")  # بيحفظ الاختيار
        res = self.client.get("/", HTTP_ACCEPT_LANGUAGE="en-US")
        self.assertEqual(res.headers["Location"], "/ar/")


class PolicyPagesLanguageOrderTests(TestCase):
    def test_english_article_first_by_default(self):
        for path in ("/privacy/", "/terms/"):
            html = self.client.get(path).content.decode()
            self.assertIn('<main class="en-first">', html)
            self.assertRegex(html, r"<title>(Privacy Policy|Terms of Service) — ")

    def test_arabic_browser_keeps_arabic_first(self):
        for path in ("/privacy/", "/terms/"):
            res = self.client.get(path, HTTP_ACCEPT_LANGUAGE="ar-SA,ar;q=0.9")
            html = res.content.decode()
            self.assertNotIn("en-first", html.split("</style>")[1])
            self.assertIn("Accept-Language", res["Vary"])

    def test_head_works_and_post_rejected(self):
        for path in ("/", "/ar/", "/en/"):
            self.assertIn(self.client.head(path).status_code, (200, 302))
        self.assertEqual(self.client.post("/en/").status_code, 405)

    def test_legacy_v2_still_serves_arabic(self):
        res = self.client.get("/welcome/v2/")
        self.assertEqual(res.status_code, 200)
        self.assertIn('<html lang="ar" dir="rtl">', res.content.decode())
