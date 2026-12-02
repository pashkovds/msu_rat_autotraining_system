#!/bin/bash
command -v xhost >/dev/null 2>&1 || exit 0
xhost +SI:localuser:root 2>/dev/null || true
xhost +local:docker 2>/dev/null || true
