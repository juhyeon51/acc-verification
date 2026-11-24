# 결정 기록

## 결정 000 (보류): MC/DC 측정 여부

- 기록일: 2026-11-24
- 상태: **보류**
- 내용: 현재 gcc 13.3은 `-fcondition-coverage` 미지원. 요구사항 v1.0 동결 시점까지 gcc-14 도입 여부를 결정한다.

### 확인 사항
- `gcc -fcondition-coverage` → `unrecognized command-line option` (gcc 13.3.0)
- gcovr 8.8 의 `--txt-metric condition` 은 지원되지만, gcc 13 데이터로는 조건 수가 0으로 나온다.
- gcovr `--decisions` 는 gcc 13에서도 동작하지만 소스 텍스트 기반 휴리스틱이라 MC/DC를 대신할 수 없다 (상세: [environment.md](environment.md)).

### gcc-14 설치 가능 여부 (`apt-cache policy gcc-14`, 설치하지 않음)

```
gcc-14:
  Installed: (none)
  Candidate: 14.2.0-4ubuntu2~24.04.1
  Version table:
     14.2.0-4ubuntu2~24.04.1 500
        500 http://archive.ubuntu.com/ubuntu noble-updates/universe amd64 Packages
        500 http://security.ubuntu.com/ubuntu noble-security/universe amd64 Packages
     14-20240412-0ubuntu1 500
        500 http://archive.ubuntu.com/ubuntu noble/universe amd64 Packages
```

→ Ubuntu 공식 저장소(universe)의 `gcc-14` 14.2.0 패키지로 설치할 수 있다.

### 도입 시 예상 변경
- `CC=gcc-14`, `CFLAGS += -fcondition-coverage`
- gcovr `--txt-metric condition` 추가
- 컴파일러가 바뀌므로 기존 커버리지 결과와 비교할 때 컴파일러 버전을 함께 기록해야 한다.
