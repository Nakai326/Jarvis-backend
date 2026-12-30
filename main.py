from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import os
from groq import Groq

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

class JarvisRequest(BaseModel):
    input: str
    source: str = "unknown"

@app.post("/jarvis")
async def jarvis_endpoint(req: JarvisRequest):
    if req.input == "__ping__":
        return {"reply": "pong"}

    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": "You are Jarvis, a helpful personal AI assistant. Be concise and direct."},
            {"role": "user", "content": req.input}
        ]
    )
    reply_text = completion.choices[0].message.content
    return {"reply": reply_text}

@app.get("/", response_class=HTMLResponse)
async def root():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()
