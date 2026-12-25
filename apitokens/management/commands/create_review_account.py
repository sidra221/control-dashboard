"""Create or reset ONE dedicated merchant-portal account for Shopify App Store reviewers.

Reviewers cannot receive a WhatsApp OTP (Shopify requirements 4.5.4/4.5.5), so this account is
created pre-verified (phone_verified=True). There is NO global OTP bypass: every other account
still has to verify its phone. The password is random, printed ONCE to stdout and never stored
anywhere except as a Django password hash. Re-running resets the password (and unlocks the account).

    python manage.py create_review_account --confirm [--shop my-store.myshopify.com] [--phone +9665...]

Give the printed credentials only to the Partner Dashboard test-instructions field.
"""
import secrets

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone

from apitokens.models import MerchantAccount, ShopifyConnection
from apitokens.portal_auth import normalize_phone, password_error_key

DEFAULT_PHONE = "+966500000042"
DEFAULT_NAME = "Shopify App Review"


def generate_password():
    while True:
        password = secrets.token_urlsafe(18)  # 24 chars, ~144 bits
        if password_error_key(password) is None:
            return password


class Command(BaseCommand):
    help = "Create or reset the single pre-verified Shopify App Store review portal account"

    def add_arguments(self, parser):
        parser.add_argument("--confirm", action="store_true", help="required: acknowledge this creates a pre-verified account")
        parser.add_argument("--shop", default="", help="myshopify domain of an existing ShopifyConnection to link")
        parser.add_argument("--phone", default=DEFAULT_PHONE, help=f"login phone (E.164, default {DEFAULT_PHONE}); never receives an OTP")

    def handle(self, *args, **options):
        if not options["confirm"]:
            raise CommandError(
                "Refusing to run without --confirm. This creates a portal account with phone_verified=True "
                "(no OTP) and prints its password once."
            )
        phone = normalize_phone(options["phone"])
        if phone is None:
            raise CommandError("--phone is not a valid international (E.164) number")

        shop = (options["shop"] or "").strip().lower()
        merchant = None
        if shop:
            conn = ShopifyConnection.objects.select_related("merchant").filter(shop_domain__iexact=shop).first()
            if conn is None:
                raise CommandError(f"No ShopifyConnection for shop {shop!r}")
            merchant = conn.merchant

        password = generate_password()
        now = timezone.now()
        with transaction.atomic():
            if merchant is not None:
                other = MerchantAccount.objects.filter(merchant=merchant).exclude(phone=phone).first()
                if other is not None:
                    raise CommandError(
                        f"That store already has a different portal account ({other.phone}); "
                        "refusing to take it over. Use --phone with that number or unlink it first."
                    )
            account = MerchantAccount.objects.select_for_update().filter(phone=phone).first()
            created = account is None
            if created:
                account = MerchantAccount(phone=phone)
            account.name = DEFAULT_NAME
            account.password = make_password(password)
            account.is_active = True
            account.phone_verified = True
            account.phone_verified_at = now
            account.failed_logins = 0
            account.locked_until = None
            if merchant is not None:
                account.merchant = merchant
            account.save()

        self.stdout.write(f"{'created' if created else 'reset'} review account")
        self.stdout.write(f"phone: {account.phone}")
        store = account.merchant.label if account.merchant_id else "(none: pending account, no store linked)"
        self.stdout.write(f"store: {store}")
        self.stdout.write(f"password: {password}")
        self.stdout.write("The password is shown only once. Put it in the Partner Dashboard test instructions, not in the repo.")
