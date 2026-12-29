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
  printf 'CK Cameron / Calendar — %s %d\n' "${months[m]}" $y
  print -r -- 'Pacific Time (America/Los_Angeles) · offline public personal calendar'
  print -r -- ' Mon  Tue  Wed  Thu  Fri  Sat  Sun'
  for (( cell=0; cell<offset; cell++ )); do printf '     '; done
  for (( day=1; day<=max; day++ )); do
    printf -v event_date '%02d' $day; mark=' '
    [[ -n ${event_days[$event_date]-} ]] && mark='*'
    if (( day == d )); then printf '[%2d]%s' $day "$mark"; else printf ' %2d %s' $day "$mark"; fi
    (( ++cell % 7 == 0 )) && printf '\n'
  done
  (( cell % 7 != 0 )) && printf '\n'
  printf '\nSelected: %s    [ ] selected · * public event\nSnapshot checked: %s\n' "$selected" "$checked"
  case $mode in
    unconfigured) print -r -- 'No verified public personal calendar configured.';;
    unavailable) print -r -- 'Public feed unavailable; only explicitly curated public entries may appear.';;
    current|empty) (( ${#entries} )) || print -r -- 'No public personal events listed for this month in the offline snapshot.';;
    *) print -r -- 'Public calendar snapshot unavailable or invalid.';;
  esac
  if (( ${#entries} )); then print -r -- 'Public events this month:'; for event_title in "${entries[@]}"; do print -r -- "$event_title"; done; fi
  printf '\nusage:\n'
  print -r -- 'calendar YYYY-MM[-DD] | next | prev | today'
}
