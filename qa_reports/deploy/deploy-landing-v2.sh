#!/usr/bin/env bash
# نشر الصفحة الجديدة /welcome/v2/ — شغّله كـ root على السيرفر، والملف landing-v2-files.tar.gz بنفس المجلد.
# الخطوات حسب docs/OPERATIONS.md. بيوقف عند أي خطأ.
set -euo pipefail
APP=/opt/control-dashboard
HERE="$(cd "$(dirname "$0")" && pwd)"
TS=$(date +%Y%m%d-%H%M%S); B=/root/release-backup-$TS

echo "== 1) نسخة احتياطية: $B"
mkdir -p "$B"
DB=$(grep -E '^POSTGRES_DB=' "$APP/.env" | cut -d= -f2- | tr -d '"')
sudo -u postgres pg_dump "$DB" > "$B/db.sql"
tar -czf "$B/code.tar.gz" --exclude=control-dashboard/venv --exclude=control-dashboard/staticfiles --exclude=control-dashboard/.git -C /opt control-dashboard
cp "$APP/.env" "$B/.env"

echo "== 2) نسخ الملفات (7 ملفات، ما بيلمس /welcome/ القديمة)"
OWNER=$(stat -c '%U:%G' "$APP/config/urls.py")
tar -xzf "$HERE/landing-v2-files.tar.gz" -C "$APP" --no-same-owner
chown -R "$OWNER" "$APP/apitokens" "$APP/config"

echo "== 3) فحص + collectstatic (بمستخدم التطبيق حتى ما تنتج ملفات بملكية root)"
cd "$APP"
RUNAS="${OWNER%%:*}"
run() { if [ "$RUNAS" != "root" ]; then sudo -u "$RUNAS" "$@"; else "$@"; fi; }
run venv/bin/python manage.py check
run venv/bin/python manage.py collectstatic --noinput

echo "== 4) إعادة التشغيل"
systemctl restart control-dashboard
sleep 3
systemctl is-active control-dashboard

echo "== 5) فحص الروابط"
for u in /welcome/ /welcome/v2/ /portal/login/; do
  printf '%s -> ' "$u"; curl -s -o /dev/null -w '%{http_code}\n' "https://control.datarecovery-sa.com$u" || true
done
echo "تمّ. الرجوع: فك $B/code.tar.gz وأعد تشغيل الخدمة."
