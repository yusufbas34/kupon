#!/bin/sh
# Hangi ajanın çalıştığını ofis.html'e bildirir: sh engine/durum.sh arastirmaci|analizci|risk|sef|bitti
# Hata olursa asıl işi durdurmaz.
case "$1" in arastirmaci|analizci|risk|sef|bitti) ;; *) echo "bilinmeyen: $1"; exit 1;; esac
cd "$(dirname "$0")/.." || exit 0
printf '{"ajan":"%s","zaman":"%s"}\n' "$1" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > data/auto/durum.json
[ "$1" = bitti ] && exit 0   # son iş commit'iyle birlikte gider
git add data/auto/durum.json && git commit -qm "Ajan durumu: $1" -- data/auto/durum.json && git pull -q --rebase --autostash origin main && git push -q origin HEAD:main
[ $? = 0 ] && echo "durum: $1" || echo "durum gönderilemedi, işe devam et"
exit 0
