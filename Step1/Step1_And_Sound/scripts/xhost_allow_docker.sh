#!/bin/bash
# Allow Docker/X11 when vkhode v graphical session (not zapuskaet experiment).
# Dobavte v ~/.xprofile:
#   [ -f .../Step1_And_Sound/scripts/xhost_allow_docker.sh ] && . .../Step1_And_Sound/scripts/xhost_allow_docker.sh

command -v xhost >/dev/null 2>&1 || exit 0
xhost +SI:localuser:root 2>/dev/null || true
xhost +local:docker 2>/dev/null || true
