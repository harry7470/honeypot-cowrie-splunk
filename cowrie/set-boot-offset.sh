#!/bin/sh
# Keeps the emulated boot time fixed across Cowrie restarts.
# Cowrie otherwise picks a random boot_offset (1-90 days) on every start,
# so the "boot date" jumps whenever the service restarts.
BOOT_EPOCH=$(date -d '2026-11-17 04:12:37 UTC' +%s)
OFF=$(( $(date +%s) - BOOT_EPOCH ))
CFG=/home/cowrie/cowrie/etc/cowrie.cfg
if grep -q '^boot_offset' "$CFG"; then
  sed -i "s/^boot_offset.*/boot_offset = $OFF/" "$CFG"
else
  sed -i "/^\[honeypot\]/a boot_offset = $OFF" "$CFG"
fi
chown cowrie:cowrie "$CFG" 2>/dev/null || true
