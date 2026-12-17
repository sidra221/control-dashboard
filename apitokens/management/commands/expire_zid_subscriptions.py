from django.core.management.base import BaseCommand

from apitokens.services import zid as zid_service


class Command(BaseCommand):
    help = "يقفل اشتراكات زد اللي عدّى تاريخ انتهائها (شبكة أمان لو ضاع إشعار الانتهاء). شغّليه يومياً بـ cron."

    def handle(self, *args, **options):
        count = zid_service.expire_overdue_subscriptions()
        self.stdout.write(f"expired {count} zid subscription(s)")
