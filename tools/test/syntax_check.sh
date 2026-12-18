#!/usr/bin/env bash
# 语法检查（非真实 HAL，仅语法/类型检查，不能替代 STM32CubeF1 HAL + ARM 编译与上板验证）
# 用 tools/test/hal_stub/stm32f1xx_hal.h 检查 firmware 全部源文件；失败返回非 0，不伪装通过。
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
GCC="${AI_EDA_GCC:-D:/tool/soft/mingw64/mingw64/bin/gcc.exe}"
if [ ! -x "$GCC" ]; then
  GCC="$(command -v gcc || true)"
fi
if [ -z "$GCC" ] || [ ! -x "$GCC" ]; then
  echo "syntax_check: gcc not found (set AI_EDA_GCC or PATH)" >&2
  exit 2
fi
echo "=== syntax_check (非真实 HAL 桩，仅语法检查；不等价于 ARM 真实 HAL 编译/上板) ==="
"$GCC" -std=c99 -Wall -Wextra -Werror -fsyntax-only \
  -I"$ROOT/tools/test/hal_stub" -I"$ROOT/firmware/app" -I"$ROOT/firmware/core" -I"$ROOT/firmware/bsp" \
  "$ROOT/firmware/core/ps_ctrl_core.c" \
  "$ROOT/firmware/app/app_logic.c" \
  "$ROOT/firmware/app/app_control.c" \
  "$ROOT/firmware/app/app_cmd.c" \
  "$ROOT/firmware/bsp/bsp_adc.c" \
  "$ROOT/firmware/bsp/bsp_pwm.c" \
  "$ROOT/firmware/bsp/bsp_gpio.c" \
  "$ROOT/firmware/bsp/bsp_uart.c" \
  "$ROOT/firmware/bsp/bsp_oled.c" \
  "$ROOT/firmware/main.c"
rc=$?
if [ $rc -eq 0 ]; then
  echo "syntax_check: PASS (非真实 HAL，仅语法检查)"
else
  echo "syntax_check: FAIL (exit $rc)" >&2
fi
exit $rc
