from django.test import TestCase, override_settings
from django.urls import reverse


class TermsPageTests(TestCase):
    def test_public_bilingual_page(self):
        res = self.client.get(reverse("terms"))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode()
        self.assertIn("الشروط والأحكام", html)
        self.assertIn("Terms of Service", html)
        self.assertIn(f'href="{reverse("privacy")}"', html)

    @override_settings(PRODUCT_NAME="PEPLO")
    def test_product_name_comes_from_settings(self):
        self.assertContains(self.client.get(reverse("terms")), "PEPLO")

    @override_settings(TERMS_COMPANY_NAME="", TERMS_GOVERNING_LAW="")
    def test_no_company_or_governing_law_when_not_configured(self):
        html = self.client.get(reverse("terms")).content.decode()
        self.assertNotIn("القانون الواجب التطبيق", html)
        self.assertNotIn("Governing law", html)

    @override_settings(TERMS_COMPANY_NAME="Acme Co", TERMS_GOVERNING_LAW="أنظمة X")
    def test_company_and_governing_law_shown_when_configured(self):
        html = self.client.get(reverse("terms")).content.decode()
        self.assertIn("Acme Co", html)
        self.assertIn("أنظمة X", html)

    @override_settings(SUPPORT_EMAIL="support@example.com")
    def test_contact_email(self):
        self.assertContains(self.client.get(reverse("terms")), "support@example.com")

    @override_settings(
        TERMS_COMPANY_NAME="شركة س", TERMS_GOVERNING_LAW="أنظمة المملكة",
        TERMS_COMPANY_NAME_EN="Co S", TERMS_GOVERNING_LAW_EN="the laws of KSA",
    )
    def test_english_article_uses_english_values(self):
        html = self.client.get(reverse("terms")).content.decode()
        en = html.split('<article lang="en">')[1]
        self.assertIn("provided by Co S", en)
        self.assertIn("governed by the laws of KSA", en)
        self.assertNotIn("أنظمة المملكة", en)

    def test_head_requests_allowed_on_public_policy_pages(self):
        for name in ("terms", "privacy"):
            self.assertEqual(self.client.head(reverse(name)).status_code, 200)
            self.assertEqual(self.client.post(reverse(name)).status_code, 405)
