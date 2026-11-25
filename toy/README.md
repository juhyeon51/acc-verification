# toy/ — 장난감 검증 대상 (온도 조절기)

ACC 코드가 요구사항 v1.0 이후에 나오기 전까지 도구(W1 추적성, W2 러너, W3 변이)를 개발·시험하는 대상이다. ACC와 같은 구조를 흉내 낸다: 순수 함수 `thermo_step(prev, in, next)`, 전역 변수 없음, 열거형 출력, 변화율 제한 출력, 래치되는 고장, 펄스 버튼.

| 파일 | 내용 |
|---|---|
| `thermo.h`, `thermo.c` | 대상 코드. 함수 4개에 `@implements` 태그 |
| `requirements.yaml` | 요구사항 7개 (ACC 요구사항 형식을 흉내 냄) |
| `thermo.target.json` | 대상 기술자 (C1 부록 A) |
| `scenarios/*.json` | 시나리오 예제 3개 (C1) |
| `tests/test_toy_smoke.py` | ctypes 직접 호출 확인 + 기술자-헤더 배치 검사(필드별 offset·크기) + 검사기 자체의 망가뜨리기 시험 |

```bash
make toy        # build-toy/libthermo.so
make toy-test   # 빌드 + toy/tests + contracts/tests
make toy-clean
```

도구를 시험할 때 쓸 만한 성질:

- 요구사항 하나에 함수 여러 개(REQ-TOY-005 → `rate_limit`, `next_power`), 함수 하나에 요구사항 여러 개(`next_mode` → 6개). 추적 매트릭스(W1)가 다대다를 다뤄야 한다.
- 태그 없는 함수(`thermo_step`, `thermo_init`, `thermo_sizeof_*`, `thermo_layout_*`)가 있다. 표적 변이(W3)는 이들을 건드리지 않아야 한다.
- 경계 값: `temp < set_point - 0.5`의 `<`를 `<=`로 바꾸는 변이는 TC-TOY-0002(19.4)로는 잡히지 않는다. 19.5를 넣는 시나리오가 있어야 한다. 변이 도구 시험용으로 일부러 남겨 둔 빈틈이다.
