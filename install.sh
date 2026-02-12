#!/usr/bin/env bash
# Quick install script for puzzle-worker on Linux/macOS
set -e

echo "============================================"
echo "  Bitcoin Puzzle Worker - Installer"
echo "============================================"
echo

# Check Python
if ! command -v python3 &>/dev/null; then
    echo "ERROR: Python 3 not found. Install Python 3.10+."
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "Installing puzzle-worker..."
pip3 install "$SCRIPT_DIR" --quiet

echo
echo "Installation complete!"
echo
echo "Usage:"
echo "  puzzle-worker --server http://YOUR-SERVER:9000 --bitcrack ./cuBitCrack"
echo
echo "Make sure cuBitCrack is in your PATH or specify the full path."
