#!/bin/bash
# Сводка посещаемости investtools.pro по журналу nginx.
#
#   kto        — за сегодня
#   kto 1      — за вчера
#   kto 3      — три дня назад, и так до 14 (глубже журнал не хранит)
#
# Считаются только живые браузеры. Признак: открыв страницу, браузер следом
# грузит /nav.js — робот почти никогда этого не делает. Поэтому в счёт идут
# обращения к страницам только с тех адресов, которые в этот же день брали
# nav.js. Запросы к данным биржи, картинкам и собственные запросы сервера
# отброшены.
#
# Телеграм источник перехода не передаёт: читатели из канала попадают
# в «прямые заходы», отдельной строкой.

D=${1:-0}
L=/var/log/nginx/access.log
SRV=186.246.1.203

if [ "$D" = "0" ]; then
  SRC="cat $L"; LABEL="сегодня"
elif [ "$D" = "1" ]; then
  SRC="cat $L.1"; LABEL="вчера"
else
  SRC="zcat $L.$D.gz"; LABEL="$D дней назад"
fi

RAW=$(mktemp); TMP=$(mktemp)
eval "$SRC" 2>/dev/null > "$RAW"

if [ ! -s "$RAW" ]; then
  echo "Нет данных за период: $LABEL"; rm -f "$RAW" "$TMP"; exit 0
fi

awk -v srv="$SRV" '
  NR==FNR { if ($7 ~ /nav\.js/ && $1 != srv) live[$1]=1; next }
  ($1 in live) && $7 ~ /html|^\/$/ { print }
' "$RAW" "$RAW" > "$TMP"

VSEGO=$(grep -c 'html\|GET / ' "$RAW")
STRANIC=$(wc -l < "$TMP")

echo "=== Посещаемость · $LABEL ==="
echo
if [ ! -s "$TMP" ]; then
  echo "Живых браузеров не нашлось. Все обращения к страницам ($VSEGO) — роботы."
  rm -f "$RAW" "$TMP"; exit 0
fi
printf "Читателей (браузеров):   %s\n" "$(awk '{print $1}' "$TMP" | sort -u | wc -l)"
printf "Просмотров страниц:      %s\n" "$STRANIC"
printf "Из них прямых заходов:   %s   (в основном Телеграм)\n" \
  "$(awk -F'"' '$4=="-"' "$TMP" | wc -l)"
echo
echo "--- Что читали (топ-10) ---"
awk '{print $7}' "$TMP" | sed 's/?.*//' | sort | uniq -c | sort -rn | head -10 |
  awk '{printf "%6s  %s\n", $1, $2}'
echo
echo "--- Откуда пришли, кроме прямых (топ-8) ---"
awk -F'"' '{print $4}' "$TMP" | grep -v '^-$' |
  sed 's#https\?://##; s#/.*##; s#:.*##' |
  grep -v "investtools\.pro\|^$SRV\$" | sort | uniq -c | sort -rn | head -8 |
  awk '{printf "%6s  %s\n", $1, $2}'
echo
echo "--- По часам ---"
awk '{print substr($4,14,2)}' "$TMP" | sort | uniq -c |
  awk '{printf "%6s  %s:00\n", $1, $2}'
echo
printf "Отсеяно как роботы: %s обращений к страницам из %s\n" \
  "$((VSEGO - STRANIC))" "$VSEGO"

rm -f "$RAW" "$TMP"
