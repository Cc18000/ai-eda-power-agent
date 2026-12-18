#!/usr/bin/env bash
# 全量回归：所有设计计算/规则/Skill/BOM/固件主机测试/仿真
set -u
ROOT="D:/work/AI_EDA"
cd "$ROOT" || exit 2
PY="D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
GCC="D:/tool/soft/mingw64/mingw64/bin/gcc.exe"
FAIL=0
run() { echo "=== $* ==="; "$@" || { echo "FAILED: $*"; FAIL=1; }; }

run "$PY" tools/calc/power_calc.py
run "$PY" -m unittest discover -s tools/calc -p "test_*.py"
run "$PY" tools/skill/power-design-skill/scripts/rule_check.py
run "$PY" -m unittest discover -s tools/skill/power-design-skill/tests -p "test_*.py"
run "$PY" tools/bom/gen_bom.py
run "$PY" tools/sim/gen_fw_params.py
mkdir -p build
echo "=== compile & run core host test ==="
if "$GCC" -std=c99 -Wall -Wextra -Werror -Ifirmware/app -Ifirmware/core tools/test/test_ps_ctrl_core.c firmware/core/ps_ctrl_core.c -o build/test_ps_ctrl_core.exe -lm; then
  ./build/test_ps_ctrl_core.exe || FAIL=1
else
  echo "FAILED: gcc core test"; FAIL=1
fi
# 若固件 Agent 增加了 app 逻辑主机测试，一并编译运行
if [ -f tools/test/test_app_logic.c ]; then
  echo "=== compile & run app logic host test ==="
  if "$GCC" -std=c99 -Wall -Wextra -Werror -Ifirmware/app -Ifirmware/core -Ifirmware/bsp \
      tools/test/test_app_logic.c firmware/core/ps_ctrl_core.c firmware/app/app_logic.c \
      -o build/test_app_logic.exe -lm; then
    ./build/test_app_logic.exe || FAIL=1
  else
    echo "FAILED: gcc app_logic test"; FAIL=1
  fi
fi
run "$PY" tools/sim/sim_loops.py
run "$PY" tools/sim/sim_system.py
echo "================ RESULT: $([ $FAIL -eq 0 ] && echo ALL_PASS || echo FAILED) ================"
exit $FAIL
