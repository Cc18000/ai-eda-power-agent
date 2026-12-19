#!/usr/bin/env bash
# 全量回归：所有设计计算/规则/Skill/BOM/固件主机测试/语法检查/仿真
# 相对仓库根定位；PY/GCC 可由环境变量覆盖（AI_EDA_PY / AI_EDA_GCC），未找到时自动探测
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 2

PY="${AI_EDA_PY:-D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe}"
if [ ! -x "$PY" ]; then
  PY="$(command -v python3 || command -v python || true)"
fi
GCC="${AI_EDA_GCC:-D:/tool/soft/mingw64/mingw64/bin/gcc.exe}"
if [ ! -x "$GCC" ]; then
  GCC="$(command -v gcc || true)"
fi

FAIL=0
run() { echo "=== $* ==="; "$@" || { echo "FAILED: $*"; FAIL=1; }; }

if [ -z "$PY" ] || [ ! -x "$PY" ]; then
  echo "FAILED: python not found (set AI_EDA_PY or PATH)"; exit 2
fi
if [ -z "$GCC" ] || [ ! -x "$GCC" ]; then
  echo "FAILED: gcc not found (set AI_EDA_GCC or PATH)"; exit 2
fi

run "$PY" tools/calc/power_calc.py
run "$PY" -m unittest discover -s tools/calc -p "test_*.py"
run "$PY" tools/skill/power-design-skill/scripts/rule_check.py
run "$PY" -m unittest discover -s tools/skill/power-design-skill/tests -p "test_*.py"
run "$PY" tools/bom/gen_bom.py
run "$PY" tools/bom/gen_bom_v20.py
run "$PY" tools/sim/gen_fw_params.py
mkdir -p build

echo "=== compile & run core host test ==="
if "$GCC" -std=c99 -Wall -Wextra -Werror -Ifirmware/app -Ifirmware/core tools/test/test_ps_ctrl_core.c firmware/core/ps_ctrl_core.c -o build/test_ps_ctrl_core.exe -lm; then
  ./build/test_ps_ctrl_core.exe || FAIL=1
else
  echo "FAILED: gcc core test"; FAIL=1
fi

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

if [ -f tools/test/test_bsp_logic.c ]; then
  echo "=== compile & run bsp/cmd/control/adc host test (HAL 桩: 非真实 HAL) ==="
  if "$GCC" -std=c99 -Wall -Wextra -Werror -Itools/test/hal_stub -Ifirmware/app -Ifirmware/core -Ifirmware/bsp \
      tools/test/test_bsp_logic.c tools/test/hal_stub/hal_stub.c \
      firmware/core/ps_ctrl_core.c firmware/app/app_logic.c firmware/app/app_control.c firmware/app/app_cmd.c \
      firmware/bsp/bsp_uart.c firmware/bsp/bsp_pwm.c firmware/bsp/bsp_gpio.c firmware/bsp/bsp_adc.c \
      -o build/test_bsp_logic.exe -lm; then
    ./build/test_bsp_logic.exe || FAIL=1
  else
    echo "FAILED: gcc bsp_logic test"; FAIL=1
  fi
fi

if [ -f tools/test/syntax_check.sh ]; then
  echo "=== syntax_check (非真实 HAL 桩，仅语法检查) ==="
  bash tools/test/syntax_check.sh || { echo "FAILED: syntax_check"; FAIL=1; }
fi

if [ -f tools/test/test_pcb_place.py ]; then
  echo "=== pcb 前置（封装锁实表重建 + 占位核算/摆位/骑跨审计校验） ==="
  run "$PY" tools/pcb/build_lock.py
  run "$PY" -m unittest discover -s tools/test -p "test_pcb_place.py"
fi

if [ -f tools/test/test_pcb_probe.py ]; then
  echo "=== pcb 探针（EDA CLI 建板副本产物校验：链接导入/4层/板框/粗摆/网表） ==="
  run "$PY" -m unittest discover -s tools/test -p "test_pcb_probe.py"
fi

if [ -f tools/test/test_pcb_autoroute.py ]; then
  echo "=== pcb 探针 Step 2.8（官方极速自动布线器 ULTRA_FAST 作业模型产物校验） ==="
  run "$PY" -m unittest discover -s tools/test -p "test_pcb_autoroute.py"
fi

if [ -f tools/test/test_pcb_plane_class.py ]; then
  echo "=== pcb 探针 Step 2.9（极速引擎网络类线宽 + 内电层平面 use=plane 产物校验） ==="
  run "$PY" -m unittest discover -s tools/test -p "test_pcb_plane_class.py"
fi

if [ -f tools/test/test_pcb_dir_pref.py ]; then
  echo "=== pcb 探针 Step 2.10（极速引擎层方向偏好 layers[].dir/bias 取向量化产物校验） ==="
  run "$PY" -m unittest discover -s tools/test -p "test_pcb_dir_pref.py"
fi

if [ -f tools/test/test_bom_v20.py ]; then
  echo "=== BOM v2.0 产物校验（ECO-012 全立创现货化：88 器件/0603 化/L2L3 锁型/F1·C2C3 库可解析替换/E12-01） ==="
  run "$PY" -m unittest discover -s tools/test -p "test_bom_v20.py"
fi

run "$PY" tools/sim/sim_loops.py
run "$PY" tools/sim/sim_system.py
echo "================ RESULT: $([ $FAIL -eq 0 ] && echo ALL_PASS || echo FAILED) ================"
exit $FAIL
