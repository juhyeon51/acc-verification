# 시나리오 형식 설명

{format_doc}

# 요구사항 정의 (입력, 출력, 초기 상태, 용어)

```yaml
{definitions}
```

# 전체 요구사항 목록 (맥락 참고용)

{requirements}

# 작업

대상 요구사항: **{req_id}** — {req_title}

> {req_text}

이 요구사항을 검증하는 시나리오를 **서로 다른 {n}개** 만든다.
- `target`은 `"{target}"`, `origin`은 `"ai"`로 쓴다.
- `verifies`에는 {req_id}를 반드시 넣는다.
- 시나리오마다 다른 상황(경계값, 조건의 성립·불성립, 다른 진입 경로 등)을 다룬다.
- 응답은 `{{"scenarios": [ ... ]}}` 형태의 JSON 객체 하나이며, 배열 길이는 {n}이다.
