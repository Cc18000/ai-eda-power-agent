# v4.3 整机仿真门禁汇总（8 工况）

| 工况 | 结果 | Vbus avg (V) | Vboost avg (V) | Vboost max (V) | Vboost pp (V) | Vout_term avg (V) | Vout max (V) | Iload avg (A) | IL2 max (A) | BKIN min (V) | flt_max | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cold_0p5v_R | PASS | 21.209 | 64.748 | 65.472 | 0.462 | 0.495 | 0.613 | 0.940 | 0.58 | 3.300 | 0.00 | ok |
| cold_5v_R | PASS | 21.207 | 65.001 | 65.472 | 0.299 | 5.000 | 5.203 | 0.951 | 0.57 | 3.300 | 0.00 | ok |
| cold_24v_R | PASS | 21.208 | 65.002 | 65.470 | 0.312 | 23.999 | 24.250 | 0.553 | 0.97 | 3.300 | 0.00 | ok |
| cold_55v_R | PASS | 21.212 | 65.008 | 65.605 | 0.285 | 55.003 | 55.246 | 0.241 | 1.10 | 3.300 | 0.00 | ok |
| cold_22v_24v_R | PASS | 21.207 | 64.993 | 65.474 | 0.287 | 24.003 | 24.232 | 0.553 | 0.94 | 3.300 | 0.00 | ok |
| cold_26v_24v_R | PASS | 21.207 | 65.017 | 65.471 | 0.298 | 24.002 | 24.254 | 0.553 | 0.95 | 3.300 | 0.00 | ok |
| ocp_5v_2ohm | PASS | 21.248 | 63.839 | 65.472 | 0.153 | 0.000 | 2.442 | 0.000 | 0.58 | 0.038 | 1.00 | ok |
| ovp_59v_hw | PASS | 21.134 | 64.177 | 65.851 | 0.154 | 41.573 | 57.855 | 0.068 | 0.71 | 1.121 | 1.00 | ok |

时间点（raw 提取）：
- cold_0p5v_R：t_ben=191.6 ms, t_hoff=181.6 ms, t_run=214.0 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_5v_R：t_ben=191.6 ms, t_hoff=181.6 ms, t_run=222.9 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_24v_R：t_ben=191.4 ms, t_hoff=181.4 ms, t_run=261.9 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_55v_R：t_ben=191.4 ms, t_hoff=181.4 ms, t_run=329.2 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_22v_24v_R：t_ben=192.0 ms, t_hoff=182.0 ms, t_run=262.6 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_26v_24v_R：t_ben=191.3 ms, t_hoff=181.3 ms, t_run=261.8 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- ocp_5v_2ohm：t_ben=191.5 ms, t_hoff=181.6 ms, t_run=- ms, t_flt=196.7 ms, ovs 触发 0 次, guard 触发 0 次
- ovp_59v_hw：t_ben=191.3 ms, t_hoff=181.4 ms, t_run=- ms, t_flt=316.6 ms, ovs 触发 0 次, guard 触发 0 次
