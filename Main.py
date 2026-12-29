from fastapi import FastAPI
from pydantic import BaseModel
import os
from anthropic import Anthropic

app = FastAPI()
client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

class JarvisRequest(BaseModel):
    input: str
    source: str = "unknown"

@app.post("/jarvis")
async def jarvis_endpoint(req: JarvisRequest):
    if req.input == "__ping__":
        return {"reply": "pong"}

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        messages=[{"role": "user", "content": req.input}]
    )
    reply_text = message.content[0].text
    return {"reply": reply_text}

@app.get("/")
async def root():
    return {"status": "Jarvis is running"}
