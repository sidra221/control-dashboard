from django.test import TestCase, override_settings


class TrustFilesTests(TestCase):
    def test_robots_and_sitemap(self):
        r = self.client.get("/robots.txt")
        self.assertEqual(r.status_code, 200)
        body = r.content.decode()
        self.assertIn("Sitemap: http://testserver/sitemap.xml", body)
        self.assertIn("Disallow: /portal/", body)
        s = self.client.get("/sitemap.xml")
        self.assertEqual(s.status_code, 200)
        text = s.content.decode()
        for path in ("/ar/", "/en/", "/privacy/", "/terms/"):
            self.assertIn(f"<loc>http://testserver{path}</loc>", text)

    @override_settings(SUPPORT_EMAIL="support@example.com")
    def test_security_txt(self):
        r = self.client.get("/.well-known/security.txt")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Contact: mailto:support@example.com", r.content.decode())

    @override_settings(SUPPORT_EMAIL="")
    def test_security_txt_404_without_email(self):
        self.assertEqual(self.client.get("/.well-known/security.txt").status_code, 404)

    def test_post_not_allowed(self):
        self.assertEqual(self.client.post("/robots.txt").status_code, 405)

    @override_settings(SUPPORT_EMAIL="support@example.com", TERMS_COMPANY_NAME="شركة تجريبية")
    def test_footer_shows_contact_terms_company(self):
        html = self.client.get("/ar/").content.decode()
        self.assertIn('href="/terms/"', html)
        self.assertIn("mailto:support@example.com", html)
        self.assertIn("شركة تجريبية", html)

    @override_settings(SUPPORT_EMAIL="", TERMS_COMPANY_NAME="")
    def test_footer_without_settings(self):
        html = self.client.get("/ar/").content.decode()
        self.assertNotIn("mailto:", html)
        self.assertEqual(self.client.get("/ar/").status_code, 200)
