#!/usr/bin/env bash
set -euo pipefail

# Sets the right permissions
chmod 755 /usr/libexec/bluefin-swapfile-init
chmod 644 /usr/lib/systemd/system/bluefin-swapfile-init.service
chmod 644 /usr/lib/systemd/system/var-swap-swapfile.swap

# Enables the swap service
install -d "/usr/lib/systemd/system/swap.target.wants"
ln -sf "/usr/lib/systemd/system/var-swap-swapfile.swap" "/usr/lib/systemd/system/swap.target.wants/var-swap-swapfile.swap"
