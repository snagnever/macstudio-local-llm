#!/usr/bin/env bash
# Provider-recommended parameters of each pack (plan §3.1), in one place. bash 3.2 (the rig's); `source` it.
#   profile_xargs <pack> <geral|agente> [high|xhigh]   Splash flags: --reasoning-effort E and one
#                                                      --sampling-default NAME=VALUE per sampling parameter
#   profile_sampling <pack> <geral|agente>             the same sampling as flags of tool_loop.py / ab-battery.sh
# Packs: k2 (effort xhigh), q8 q6 q4 (high), sp (high; agent T 0.6), lq (high; T 0.6 in both profiles).
# An unknown pack, profile or effort returns 64 (exit 64 when run as a script: profiles.sh <function> <args>).

_profile_load() {  # _profile_load <pack> <profile> [effort] -> P_EFFORT P_TEMP P_TOP_P P_TOP_K P_MIN_P P_PRES P_FREQ P_REP
  local pack="${1:-}" profile="${2:-}" effort="${3:-}"
  P_TOP_P=0.95; P_TOP_K=20; P_MIN_P=0; P_PRES=0; P_FREQ=0; P_REP=1.0; P_TEMP=1.0
  case "$pack" in
    k2) P_EFFORT=xhigh ;;
    q8|q6|q4) P_EFFORT=high ;;
    sp) P_EFFORT=high ;;
    lq) P_EFFORT=high; P_TEMP=0.6 ;;
    *) echo "profiles: unknown pack: $pack" >&2; return 64 ;;
  esac
  case "$profile" in
    geral) ;;
    agente) [[ "$pack" == sp ]] && P_TEMP=0.6 ;;
    *) echo "profiles: unknown profile: $profile" >&2; return 64 ;;
  esac
  if [[ -n "$effort" ]]; then
    case "$effort" in high|xhigh) P_EFFORT="$effort" ;; *) echo "profiles: effort must be high or xhigh: $effort" >&2; return 64 ;; esac
  fi
  return 0
}

profile_xargs() {
  _profile_load "$@" || return $?
  echo "--reasoning-effort $P_EFFORT --sampling-default temperature=$P_TEMP --sampling-default top_p=$P_TOP_P" \
       "--sampling-default top_k=$P_TOP_K --sampling-default min_p=$P_MIN_P --sampling-default presence_penalty=$P_PRES" \
       "--sampling-default frequency_penalty=$P_FREQ --sampling-default repetition_penalty=$P_REP"
}

profile_sampling() {
  _profile_load "${1:-}" "${2:-}" || return $?
  echo "--temperature $P_TEMP --top-p $P_TOP_P --top-k $P_TOP_K --min-p $P_MIN_P --presence-penalty $P_PRES --repetition-penalty $P_REP"
}

profile_effort() {  # profile_effort <pack>: the pack's default effort
  _profile_load "${1:-}" geral || return $?
  echo "$P_EFFORT"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  fn="${1:-}"; shift || true
  case "$fn" in profile_xargs|profile_sampling|profile_effort) "$fn" "$@"; exit $? ;; *) echo "usage: $0 profile_xargs|profile_sampling|profile_effort ..." >&2; exit 64 ;; esac
fi
