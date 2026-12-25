"""Tests for the create_review_account management command."""
from io import StringIO

from django.contrib.auth.hashers import check_password
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse

from .models import ApiToken, MerchantAccount, ShopifyConnection

PHONE = "+966500000042"


def run(*args):
    out = StringIO()
    call_command("create_review_account", *args, stdout=out)
    return out.getvalue()


def password_from(output):
    return next(l for l in output.splitlines() if l.startswith("password: ")).split(": ", 1)[1]


class CreateReviewAccountTests(TestCase):
    def setUp(self):
        self.merchant = ApiToken.objects.create(label="Review store", token="REVIEWTOKEN001", image_quota=5)
        ShopifyConnection.objects.create(merchant=self.merchant, shop_domain="review-dev.myshopify.com")

    def test_requires_confirm(self):
        with self.assertRaises(CommandError):
            run()
        with self.assertRaises(CommandError):
            run("--shop", "review-dev.myshopify.com")
        self.assertFalse(MerchantAccount.objects.exists())

    def test_create_verified_linked_with_printed_password(self):
        out = run("--confirm", "--shop", "review-dev.myshopify.com")
        acc = MerchantAccount.objects.get()
        self.assertEqual(acc.phone, PHONE)
        self.assertTrue(acc.phone_verified)
        self.assertIsNotNone(acc.phone_verified_at)
        self.assertEqual(acc.merchant, self.merchant)
        password = password_from(out)
        self.assertGreaterEqual(len(password), 20)
        self.assertTrue(check_password(password, acc.password))
        self.assertNotIn(password, acc.password)

    def test_can_log_in_without_otp_and_reach_portal(self):
        password = password_from(run("--confirm", "--shop", "review-dev.myshopify.com"))
        resp = self.client.post(reverse("portal:login"), {"phone": PHONE, "password": password})
        self.assertEqual(resp.status_code, 302)
        self.assertNotIn("verify", resp["Location"])
        self.assertTrue(MerchantAccount.objects.get().phone_verified)

    def test_idempotent_reset(self):
        p1 = password_from(run("--confirm", "--shop", "review-dev.myshopify.com"))
        MerchantAccount.objects.update(failed_logins=3, is_active=False)
        p2 = password_from(run("--confirm", "--shop", "review-dev.myshopify.com"))
        self.assertNotEqual(p1, p2)
        self.assertEqual(MerchantAccount.objects.count(), 1)
        acc = MerchantAccount.objects.get()
        self.assertTrue(check_password(p2, acc.password))
        self.assertFalse(check_password(p1, acc.password))
        self.assertTrue(acc.is_active)
        self.assertEqual(acc.failed_logins, 0)
        self.assertTrue(acc.phone_verified)

    def test_unknown_shop_fails_without_creating(self):
        with self.assertRaises(CommandError):
            run("--confirm", "--shop", "nope.myshopify.com")
        self.assertFalse(MerchantAccount.objects.exists())

    def test_refuses_to_take_over_store_with_other_account(self):
        MerchantAccount.objects.create(merchant=self.merchant, name="Real", phone="+966500000099", password="x")
        with self.assertRaises(CommandError):
            run("--confirm", "--shop", "review-dev.myshopify.com")
        self.assertEqual(MerchantAccount.objects.count(), 1)

    def test_without_shop_creates_pending_account(self):
        run("--confirm")
        acc = MerchantAccount.objects.get()
        self.assertIsNone(acc.merchant)
        self.assertTrue(acc.phone_verified)

    def test_no_otp_bypass_for_other_accounts(self):
        other = MerchantAccount.objects.create(name="Other", phone="+966500000077", password="x")
        run("--confirm", "--shop", "review-dev.myshopify.com")
        other.refresh_from_db()
        self.assertFalse(other.phone_verified)
        self.assertIsNone(other.phone_verified_at)
        # a new unverified account is still sent to OTP verification after login
        from django.contrib.auth.hashers import make_password
        MerchantAccount.objects.filter(pk=other.pk).update(password=make_password("Zq9!vLm2#xTr"))
        resp = self.client.post(reverse("portal:login"), {"phone": "+966500000077", "password": "Zq9!vLm2#xTr"})
        self.assertEqual(resp.status_code, 302)
        self.assertIn("verify", resp["Location"])
