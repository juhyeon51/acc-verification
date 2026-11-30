# U27 M0146 주기별 궤적 (발표 사례 수치 확인, RQ 판정에 쓰지 않음)

- 실행: `.venv/bin/python tools/explore/u27/trace_m0146.py`. M0146(`apply_rate_limit` 482:49, 상한 `a_ref + da_max` → `a_ref - da_max`)을 `mutation.mutants.generate`로 재생성해 mutants.csv와 줄·열·원본·치환 일치를 확인하고, 관문 ②와 같은 `build_lib`로 `build-explore/u27/{orig,M0146}/`에 빌드했다. 궤적은 `runner.trace_scenario.trace`, 판정은 `runner.scenario_runner`.
- trace.csv의 expect_*·pass_*는 그 주기의 target_accel 검사만 적는다(AI-0041의 mode 검사는 mode_orig·mode_mut가 모든 주기에서 같아 결과가 같다). da_max = J_max(v_ego)·T.
- 정합 확인: 시나리오 판정 원본 AI-0041 pass·BL-025-04 pass, M0146 AI-0041 pass·BL-025-04 fail. mutants.csv(killed_by_base = BL-025-04, killed_by_ai에 0041 없음)와 같다.
- 결함 궤적: 두 시나리오 모두 cycle 1부터 target_accel이 원본의 부호 반대로 주기당 da_max씩 내려간다. mode는 차이 0.
- AI-0041: 결함 출력이 cycle 20에 −2.5로, 기대 구간 [−2.5, 2.0]의 하한에 정확히 닿아 여유 0으로 통과한다.
- BL-025-04: v_ego 10(cycle 1–31)에서 결함은 cycle 22부터 −4.5 = −D_max(10), 원본은 cycle 16부터 3.333… = A_max(10)에 머문다.
- BL-025-04 마지막 주기(cycle 32, v_ego 20): D_max 3.5, A_max 2.0, da_max 0.125. 원본은 허용 구간 [3.208, 3.458]이 A_max 위라 2.0 = A_max(빈 구간), 결함 출력 −3.5는 a_ref − da_max = −4.625를 절대 한계로 자른 −D_max(20)이다. 기대 eq 2.0에 대해 실패.
