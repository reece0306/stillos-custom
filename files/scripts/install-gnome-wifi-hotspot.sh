#!/usr/bin/env bash
set -euo pipefail

tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

git clone https://github.com/erhanzeyrek/gnome-wifi-hotspot.git "$tmp_dir/gnome-wifi-hotspot-src"
make -C "$tmp_dir/gnome-wifi-hotspot-src" install PREFIX=/usr
