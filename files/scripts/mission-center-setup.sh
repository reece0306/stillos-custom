#!/usr/bin/env bash
# Removed since the capabilities might already have been removed
#set -euo pipefail

powercap_file="/etc/udev/rules.d/99-powercap.rules"
nethogs=$(which nethogs 2>/dev/null)

setcap -r "$nethogs"
rm -f $powercap_file
