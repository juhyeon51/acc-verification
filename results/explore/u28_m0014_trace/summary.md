# U28 M0014 주기별 모드 (발표 사례 수치 확인, RQ 판정에 쓰지 않음)

- 실행: `.venv/bin/python tools/explore/u28/trace_m0014.py`. M0014(`rule_off_button` 173:33, `prev_mode != OFF && btn_off` → `||`)를 재생성해 mutants.csv와 일치를 확인하고, U27과 같이 `build_lib`로 `build-explore/u28/{orig,M0014}/`에 빌드했다. 주기 루프는 `trace()`와 같고(mode·target_accel 열 대조 일치), 판정은 `_judge`·`run_scenario`.
- trace.csv의 inputs는 그 주기에 true인 btn_*·driver_brake, expect는 그 주기에 검사하는 모든 기대값, pass_*는 그 주기 검사의 AND.
- 정합 확인: 원본 BL-004-01 pass·AI-0001 pass, M0014 BL-004-01 pass·AI-0001 fail. mutants.csv(killed_by_base 비어 있음, killed_by_ai에 0001 포함)와 같다.
- 결함 동작: 직전 모드가 OFF가 아니면 버튼과 무관하게 OFF로 간다. 그래서 ON 다음 주기(cycle 1)에 바로 OFF가 된다.
- BL-004-01(3주기): 결함은 cycle 1(SET 펄스)에 ACTIVE_SPEED(0.125) 대신 OFF(0.0)가 된다. 기대값은 cycle 2의 mode eq OFF 하나뿐이고 cycle 2에는 원본도 OFF이므로 통과한다(중간 주기 미검사).
- AI-0001(8주기): cycle 1–3 "STANDBY 유지"에서 결함이 OFF가 되어 mode eq STANDBY 3개 주기가 실패한다. cycle 4 이후는 원본도 OFF라 같다. target_accel 차이 0.
