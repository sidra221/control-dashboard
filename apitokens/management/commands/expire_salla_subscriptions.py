from django.core.management.base import BaseCommand

from apitokens.services import salla as salla_service


class Command(BaseCommand):
    help = "يقفل اشتراكات سلة اللي عدّى تاريخ انتهائها (شبكة أمان لو ضاع إشعار الانتهاء). شغّليه يومياً بـ cron."

    def handle(self, *args, **options):
        count = salla_service.expire_overdue_subscriptions()
        self.stdout.write(f"expired {count} salla subscription(s)")
