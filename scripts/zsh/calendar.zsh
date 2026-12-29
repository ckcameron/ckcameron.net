# Native, fast calendar renderer. Build pipeline creates only public-personal
# event TSV and source freshness values; no networking or private feed.
_portfolio_month_end() {
  local y=$1 m=$2
  case $m in
    2) (( REPLY = 28 + (y % 4 == 0 && (y % 100 != 0 || y % 400 == 0)) ));;
    4|6|9|11) REPLY=30;;
    *) REPLY=31;;
  esac
}
calendar() {
  emulate -L zsh
  (( $# <= 1 )) || { print -u2 'Usage: calendar YYYY-MM[-DD] | next | prev | today'; return 2; }
  local snapshot=/opt/portfolio/public-calendar.tsv
  local selected=${PORTFOLIO_CALENDAR_DATE:-$(TZ=America/Los_Angeles date +%F)} value=${1:-${PORTFOLIO_CALENDAR_DATE:-today}}
  local -a months=(January February March April May June July August September October November December)
  local days=' Mon  Tue  Wed  Thu  Fri  Sat  Sun'
  local calendar_title='CK Cameron / Calendar' timezone_label='Pacific Time (America/Los_Angeles) · offline public personal calendar'
  local selected_label='Selected' checked_label='Snapshot checked' event_key='[ ] selected · * public event' event_list='Public events this month:'
  local unconfigured='No verified public personal calendar configured.'
  local unavailable='Public feed unavailable; only explicitly curated public entries may appear.'
  local empty='No public personal events listed for this month in the offline snapshot.'
  local invalid='Public calendar snapshot unavailable or invalid.'
  case "${PORTFOLIO_LANGUAGE:-en}" in
    de)
      months=(Januar Februar März April Mai Juni Juli August September Oktober November Dezember)
      days='  Mo   Di   Mi   Do   Fr   Sa   So'; calendar_title='CK Cameron / Kalender'
      timezone_label='Pazifikzeit (America/Los_Angeles) · öffentlicher persönlicher Kalender'; selected_label='Ausgewählt'; checked_label='Stand'; event_key='[ ] ausgewählt · * öffentlicher Termin'
      unconfigured='Kein bestätigter öffentlicher persönlicher Kalender eingerichtet.'; unavailable='Öffentlicher Kalender derzeit nicht verfügbar.'; empty='Keine öffentlichen persönlichen Termine für diesen Monat.'; invalid='Kalenderstand nicht verfügbar oder ungültig.'; event_list='Öffentliche Termine dieses Monats:';;
    ja)
      months=(1月 2月 3月 4月 5月 6月 7月 8月 9月 10月 11月 12月)
      days='  月   火   水   木   金   土   日'; calendar_title='CK Cameron / カレンダー'
      timezone_label='太平洋時間 (America/Los_Angeles) · 個人の公開カレンダー'; selected_label='選択日'; checked_label='確認日時'; event_key='[ ] 選択日 · * 公開イベント'
      unconfigured='確認済みの個人公開カレンダーは設定されていません。'; unavailable='公開カレンダーは現在利用できません。'; empty='今月の個人公開イベントはありません。'; invalid='カレンダーのデータが利用できないか無効です。'; event_list='今月の公開イベント:';;
    es)
      months=(enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre)
      days='  Lu   Ma   Mi   Ju   Vi   Sá   Do'; calendar_title='CK Cameron / Calendario'
      timezone_label='Hora del Pacífico (America/Los_Angeles) · calendario personal público'; selected_label='Selección'; checked_label='Última consulta'; event_key='[ ] seleccionado · * evento público'
      unconfigured='No hay un calendario personal público verificado configurado.'; unavailable='Calendario público no disponible.'; empty='No hay eventos personales públicos para este mes.'; invalid='Datos del calendario no disponibles o no válidos.'; event_list='Eventos públicos del mes:';;
  esac
  local -a parts
  local y m d max sy sm offset cell day mark event_date event_title mode=unknown checked=unknown REPLY
  local -A event_days
  local -a entries
  case $value in
    today) selected=$(TZ=America/Los_Angeles date +%F);;
    next|prev)
      parts=(${(s:-:)selected}); (( y=10#${parts[1]}, m=10#${parts[2]}, d=10#${parts[3]} ))
      if [[ $value == next ]]; then (( m++ )); if (( m > 12 )); then m=1; (( y++ )); fi
      else (( m-- )); if (( m < 1 )); then m=12; (( y-- )); fi; fi
      _portfolio_month_end $y $m; (( d = d < REPLY ? d : REPLY ))
      printf -v selected '%04d-%02d-%02d' $y $m $d;;
    *)
      if [[ $value =~ '^[0-9]{4}-[0-9]{2}(-[0-9]{2})?$' ]]; then
        selected=$value; (( ${#selected} == 7 )) && selected+=-01
      else print -u2 'Use YYYY-MM, YYYY-MM-DD, today, next or prev.'; return 2; fi;;
  esac
  [[ $selected =~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' ]] || return 2
  parts=(${(s:-:)selected}); (( y=10#${parts[1]}, m=10#${parts[2]}, d=10#${parts[3]} ))
  if (( y < 1900 || y > 2100 || m < 1 || m > 12 )); then print -u2 'Calendar date outside supported range 1900–2100.'; return 2; fi
  _portfolio_month_end $y $m; max=$REPLY
  if (( d < 1 || d > max )); then print -u2 'Invalid calendar day.'; return 2; fi
  typeset -g PORTFOLIO_CALENDAR_DATE=$selected
  # First two lines are build-time metadata, rest public events only.
  if [[ -r $snapshot ]]; then
    {
      IFS= read -r mode
      IFS= read -r checked
      if [[ $mode == current || $mode == unavailable ]]; then
        while IFS=$'\t' read -r event_date event_title; do
          if [[ $event_date =~ '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} (PST|PDT)$' && ${event_date[1,7]} == ${selected[1,7]} && -n $event_title ]]; then
            event_days[${event_date[9,10]}]=1; entries+=("$event_date  $event_title")
          fi
        done
      fi
    } < "$snapshot"
  fi
  # Zeller congruence, normalized to Monday-first weekdays.
  (( sy=y, sm=m ))
  if (( sm < 3 )); then (( sm+=12, sy-- )); fi
  (( offset=(1+13*(sm+1)/5+sy+sy/4-sy/100+sy/400+5)%7 ))
  printf '%s — %s %d\n' "$calendar_title" "${months[m]}" $y
  print -r -- "$timezone_label"
  print -r -- "$days"
  for (( cell=0; cell<offset; cell++ )); do printf '     '; done
  for (( day=1; day<=max; day++ )); do
    printf -v event_date '%02d' $day; mark=' '
    [[ -n ${event_days[$event_date]-} ]] && mark='*'
    if (( day == d )); then printf '[%2d]%s' $day "$mark"; else printf ' %2d %s' $day "$mark"; fi
    (( ++cell % 7 == 0 )) && printf '\n'
  done
  (( cell % 7 != 0 )) && printf '\n'
  printf '\n%s: %s    %s\n%s: %s\n' "$selected_label" "$selected" "$event_key" "$checked_label" "$checked"
  case $mode in
    unconfigured) print -r -- "$unconfigured";;
    unavailable) print -r -- "$unavailable";;
    current|empty) (( ${#entries} )) || print -r -- "$empty";;
    *) print -r -- "$invalid";;
  esac
  if (( ${#entries} )); then print -r -- "$event_list"; for event_title in "${entries[@]}"; do print -r -- "$event_title"; done; fi
  printf '\nusage:\n'
  print -r -- 'calendar YYYY-MM[-DD] | next | prev | today'
}
