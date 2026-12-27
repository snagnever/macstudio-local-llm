#!/usr/bin/env bash
# Open the live page of ab.py as a browser does, again and again until Ctrl-C. Run it on another computer than the rig.
# usage: watch.sh [host]    default mac-studio
while true; do curl -sN "http://${1:-mac-studio}:4013/api/events" >/dev/null || true; sleep 0.3; done
