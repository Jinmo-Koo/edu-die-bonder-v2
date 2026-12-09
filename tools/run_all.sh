#!/usr/bin/env bash
# 전체 검증 파이프라인: 해석 3종 + 펌웨어 SIL 7개 시나리오
set -euo pipefail
cd "$(dirname "$0")/.."
python3 sim/thermal.py > /dev/null && echo "[OK] thermal"
python3 sim/force.py   > /dev/null && echo "[OK] force"
python3 sim/vision.py  > /dev/null && echo "[OK] vision"
python3 sim/fea3d.py   > /dev/null && echo "[OK] fea3d (약 5분)"
mkdir -p firmware/build data/sil
g++ -std=c++17 -O2 -Wall -Wextra -Ifirmware/core firmware/core/bonder_core.cpp firmware/test/sim_host.cpp -o firmware/build/sim_host
fail=0
for s in normal tc_open overload vacuum_lost estop door heater_fail; do
  ./firmware/build/sim_host "$s" "data/sil/run_$s.csv" || fail=1
done
exit $fail
