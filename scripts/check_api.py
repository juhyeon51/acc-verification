"""API 연결 확인용 최소 스크립트."""
from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()
client = Anthropic()

resp = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=200,
    messages=[{"role": "user", "content": "ACC(Adaptive Cruise Control)를 한 문장으로 설명해줘."}],
)

print(resp.content[0].text)
print("---")
print("model:", resp.model)
print("tokens in/out:", resp.usage.input_tokens, resp.usage.output_tokens)