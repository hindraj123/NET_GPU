#!/bin/sh
set -eu
: "${TINYGPU_RTL:?set TINYGPU_RTL to the upstream tiny-gpu checkout}"
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
python_bin=${PYTHON:-python3}
if [ -z "${PYTHON:-}" ] && [ -x .venv/bin/python ]; then
    python_bin=.venv/bin/python
fi
"$python_bin" -m tinygpu 4 4 4 > "$work/program.hex"
# Fill the unused ROM so readmemh receives exactly 256 words.
awk 'END {for (i=NR; i<256; i++) print "0000"}' "$work/program.hex" > "$work/padding"
cat "$work/padding" >> "$work/program.hex"
"${SV2V:-sv2v}" "$TINYGPU_RTL"/src/*.sv > "$work/gpu.v"
iverilog -g2012 -s matmul_tb -o "$work/sim" "$work/gpu.v" tests/matmul_tb.sv
(cd "$work" && vvp sim)
