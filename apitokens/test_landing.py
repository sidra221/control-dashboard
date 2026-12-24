from django.test import TestCase, override_settings
from django.urls import reverse


class LandingPageTests(TestCase):
    def test_public_page_renders_without_login(self):
        res = self.client.get(reverse("landing"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "PEPLO")
        self.assertContains(res, 'lang="ar"')

    def test_primary_links(self):
        res = self.client.get(reverse("landing"))
        self.assertContains(res, reverse("portal:register"))
        self.assertContains(res, reverse("portal:login"))
        self.assertContains(res, reverse("privacy"))

    @override_settings(SUPPORT_WHATSAPP="966530307054")
    def test_whatsapp_link(self):
        res = self.client.get(reverse("landing"))
        self.assertContains(res, "https://wa.me/966530307054")

    @override_settings(SUPPORT_WHATSAPP="")
    def test_no_whatsapp_link_when_not_configured(self):
        res = self.client.get(reverse("landing"))
        self.assertNotContains(res, "wa.me")

    @override_settings(DEMO_STORE_KEY="")
    def test_demo_button_hidden_without_demo_store(self):
        res = self.client.get(reverse("landing"))
        self.assertNotContains(res, reverse("demo-home"))

    @override_settings(DEMO_STORE_KEY="some-token")
    def test_demo_button_shown_with_demo_store(self):
        res = self.client.get(reverse("landing"))
        self.assertContains(res, reverse("demo-home"))

    def test_tryon_comparison_and_assets(self):
        res = self.client.get(reverse("landing"))
        self.assertContains(res, "data-ba")
        for name in ("tryon-before.webp", "tryon-after.webp", "product-blue-shirt.webp", "landing.js", "landing.css"):
            self.assertContains(res, name)

    def test_static_assets_exist(self):
        from pathlib import Path

        base = Path(__file__).parent / "static" / "apitokens" / "landing"
        for name in ("tryon-before.webp", "tryon-after.webp", "product-blue-shirt.webp", "peplo-logo.webp", "peplo-head.webp",
                     "favicon.png", "apple-touch-icon.png", "og.png", "landing.js", "landing.css"):
            self.assertTrue((base / name).is_file(), name)

    def test_post_not_allowed(self):
        self.assertEqual(self.client.post(reverse("landing")).status_code, 405)


class LandingAssetVersionTests(TestCase):
    def test_landing_assets_carry_a_version_so_caches_refresh_after_deploy(self):
        import re

        html = self.client.get("/welcome/").content.decode()
        refs = re.findall(r'/static/apitokens/landing/[^"\s?]+(\?v=\d+)?', html)
        self.assertTrue(refs)
        self.assertTrue(all(r for r in refs), "every landing asset link has ?v=")


class LandingV2Tests(TestCase):
    """النسخة الجديدة على /welcome/v2/ — منفصلة عن /welcome/ للمقارنة."""

    def test_v2_renders_and_is_separate_from_v1(self):
        v2 = self.client.get(reverse("landing-v2"))
        self.assertEqual(v2.status_code, 200)
        self.assertContains(v2, "landing_v2.css")
        self.assertContains(v2, "landing_v2.js")
        self.assertNotContains(v2, "landing/landing.css")
        v1 = self.client.get(reverse("landing"))
        self.assertContains(v1, "landing.css")
        self.assertNotContains(v1, "landing_v2")
        self.assertNotEqual(reverse("landing"), reverse("landing-v2"))

    def test_v2_not_indexed_and_has_primary_links(self):
        res = self.client.get(reverse("landing-v2"))
        self.assertContains(res, 'name="robots" content="noindex, nofollow"')
        self.assertContains(res, reverse("portal:register"))
        self.assertContains(res, reverse("portal:login"))
        self.assertContains(res, reverse("privacy"))
        self.assertContains(res, "data-ba")

    def test_v2_post_not_allowed(self):
        self.assertEqual(self.client.post(reverse("landing-v2")).status_code, 405)

    def test_v2_assets_exist(self):
        from pathlib import Path

        base = Path(__file__).parent / "static" / "apitokens" / "landing"
        for name in ("landing_v2.css", "landing_v2.js"):
            self.assertTrue((base / name).is_file(), name)


class RootLandingTests(TestCase):
    """الجذر / = صفحة الهبوط v2؛ لوحة الستاف على /dashboard/ ومحمية."""

    def test_root_redirects_to_language_path_and_pages_are_public(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res["Location"], "/en/")
        res = self.client.get("/ar/")
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, "apitokens/landing/landing_v2.html")

    def test_staff_dashboard_moved_and_still_protected(self):
        self.assertEqual(reverse("apitokens:dashboard"), "/dashboard/")
        res = self.client.get("/dashboard/")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/admin/login/", res["Location"])
