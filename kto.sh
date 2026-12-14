#!/bin/bash
# Сводка посещаемости investtools.pro по журналу nginx.
#
#   stat        — за сегодня
#   stat 1      — за вчера
#   stat 3      — за позавчерашний день и так далее (до 14, глубже журнал не хранит)
#
# Считаются только обращения к страницам сайта. Запросы к данным биржи,
# картинкам, скриптам и явные роботы отброшены. Числа сопоставимы между собой,
# но не равны «живым людям»: часть роботов не представляется.

D=${1:-0}
L=/var/log/nginx/access.log
BOTS='bot|crawl|spider|slurp|Yandex|Google|bing|ahrefs|semrush|mj12|dotbot|petal|bytespider|headless|python-requests|curl|wget|Go-http|zgrab|censys|masscan|facebookexternalhit|Expanse'

if [ "$D" = "0" ]; then
  SRC="cat $L"; LABEL="сегодня"
elif [ "$D" = "1" ]; then
  SRC="cat $L.1"; LABEL="вчера"
else
  SRC="zcat $L.$D.gz"; LABEL="$D дней назад"
fi

TMP=$(mktemp)
eval "$SRC" 2>/dev/null | awk -v b="$BOTS" '$7 ~ /html|^\/$/ && $0 !~ b' > "$TMP"

if [ ! -s "$TMP" ]; then
  echo "Нет данных за период: $LABEL"
  rm -f "$TMP"; exit 0
fi

echo "=== Посещаемость · $LABEL ==="
echo
printf "Посетителей (уникальных адресов): %s\n" "$(awk '{print $1}' "$TMP" | sort -u | wc -l)"
printf "Просмотров страниц:               %s\n" "$(wc -l < "$TMP")"
echo
echo "--- Что читали (топ-10) ---"
awk '{print $7}' "$TMP" | sed 's/?.*//' | sort | uniq -c | sort -rn | head -10 |
  awk '{printf "%6s  %s\n", $1, $2}'
echo
echo "--- Откуда пришли (топ-8) ---"
awk -F'"' '{print $4}' "$TMP" | grep -v '^-$' | grep -v 'investtools\.pro' |
  sed 's#https\?://##; s#/.*##' | sort | uniq -c | sort -rn | head -8 |
  awk '{printf "%6s  %s\n", $1, $2}'
echo
echo "--- По часам ---"
awk '{print substr($4,14,2)}' "$TMP" | sort | uniq -c |
  awk '{printf "%6s  %s:00\n", $1, $2}'

rm -f "$TMP"
