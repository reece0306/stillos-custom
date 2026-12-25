#!/usr/bin/env bash
set -euo pipefail

# Remove zram
dnf remove -y zram-generator
