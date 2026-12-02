#!/usr/bin/env bash
# Allow root vnutri Docker risovat v X11 (window experiment).
# Vyzov: one raz after login v graphical session — dobavte v ~/.xprofile:
#   [ -f .../scripts/xhost_allow_docker.sh ] && . .../scripts/xhost_allow_docker.sh
#
# Not zapuskaet Docker i not otkryvaet window experiment.

if [ -z "${DISPLAY:-}" ]; then
  exit 0
fi
command -v xhost >/dev/null 2>&1 || exit 0
xhost +SI:localuser:root 2>/dev/null || true
xhost +local:docker 2>/dev/null || true
