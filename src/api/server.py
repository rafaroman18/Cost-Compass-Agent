import os
import json
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from src.agent.cost_compass_agent import CostCompassAgent

load_dotenv()
logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / 'static'
CHARTS_DIR = Path('output/charts')


class ChatRequest(BaseModel):
    question: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    # The agent is created once, inside the event loop: loading BM25 and opening the DB is slow
    app.state.agent = CostCompassAgent(f"openai:{os.getenv('GPT_LIGHT_MODEL')}")
    # The agent keeps state (the charts of the current question), so one question at a time
    app.state.lock = asyncio.Lock()
    yield


app = FastAPI(title='Cost Compass', lifespan=lifespan)


@app.get('/')
async def index():
    return FileResponse(STATIC_DIR / 'index.html')


@app.get('/charts/{name}')
async def chart(name: str):
    path = (CHARTS_DIR / name).resolve()
    if path.parent != CHARTS_DIR.resolve() or not path.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(path)


@app.post('/api/chat')
async def chat(req: ChatRequest):
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail='Empty question')

    async def events():
        async with app.state.lock:
            try:
                async for ev in app.state.agent.ask_stream(question):
                    yield f"data: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n"
            except Exception as e:
                logger.exception('Error answering the question')
                yield f"data: {json.dumps({'type': 'error', 'message': f'{type(e).__name__}: {e}'[:300]})}\n\n"

    return StreamingResponse(events(), media_type='text/event-stream', headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})
