#!/usr/bin/env bash
cd "$(dirname "$(readlink -f "$0")")" || exit 1
DISPLAY=${DISPLAY:-:0} python3 mockup2.py
