"""Local-only Agent Lab API and worker lifecycle."""
import asyncio
from office import Office, routes
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from lab import Lab, LabError, Workers, TOPICS, replay_usage

class Submit(BaseModel):
    topic:Literal["reliable-apis","distributed-queues","agent-guardrails"]
    mode:Literal["normal","research_once","bad_citation"]="normal"
class Review(BaseModel):
    etag:str=Field(min_length=1,max_length=100)
    decision:Literal["approve","reject"]
    reviewer:str=Field(min_length=1,max_length=80)

def create_app(path,provider=None,*, runner=None):
    office = Office(path, runner=runner)
    lab=Lab(path,provider);workers=Workers(lab)
    @asynccontextmanager
    async def lifespan(app):
        workers.start()
        office.recover()
        loops = [asyncio.create_task(office.loop(i)) for i in range(4)]
        try:yield
        finally:
            for job in loops:
                job.cancel()
            await asyncio.gather(*loops, return_exceptions=True)
            workers.stop()
    app=FastAPI(title="Agent Office",version="0.1.0",lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost","testserver"])
    @app.middleware("http")
    async def local_boundary(request:Request,call_next):
        origin=request.headers.get("origin");host=request.headers.get("host")
        if request.method=="POST" and origin and origin not in (f"http://{host}",f"https://{host}"):
            return JSONResponse({"detail":"Cross-origin changes are blocked."},status_code=403)
        response=await call_next(request);response.headers["Cache-Control"]="no-store";response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        return response
    @app.exception_handler(RequestValidationError)
    async def invalid_request(request:Request, exc:RequestValidationError):
        # Framework validation errors normally echo the bad field, including accidental secrets.
        if request.url.path.startswith("/api/office"):
            return JSONResponse({"detail":"Check the supplied fields, sizes and supported values."}, status_code=422)
        return await request_validation_exception_handler(request, exc)
    @app.exception_handler(LabError)
    async def error(request,exc):return JSONResponse({"detail":str(exc)},status_code=409)
    @app.get("/lab",response_class=HTMLResponse)
    def dashboard():return Path(__file__).with_name("dashboard.html").read_text(encoding="utf8")
    @app.get("/health")
    def health():return {"status":"ok","mode":"synthetic-local"}
    @app.get("/api/state")
    def state():return {"runs":lab.runs(),"metrics":lab.metrics(),"topics":[{"id":k,"title":t["title"]} for k,t in TOPICS.items()]}
    @app.post("/api/runs",status_code=201)
    def submit(request:Submit):
        result=lab.submit(request.topic,request.mode);workers.wake();return result
    @app.get("/api/runs/{id}")
    def get(id:str):return lab.get(id)
    @app.post("/api/runs/{id}/retry")
    def retry(id:str):
        result=lab.retry(id);workers.wake();return result
    @app.post("/api/runs/{id}/review")
    def review(id:str,request:Review):return lab.review(id,request.etag,request.decision,request.reviewer)
    @app.get("/api/runs/{id}/export")
    def export(id:str):
        result=lab.export(id)
        return JSONResponse(result,headers={"Content-Disposition":'attachment; filename="agent-lab-draft.json"'})
    @app.get("/api/replay-fixture")
    def replay():
        path=Path(__file__).with_name("fixtures")/"codex-usage-demo.jsonl"
        return {"mode":"synthetic JSONL replay (not live session usage)","usage":replay_usage(path.read_text().splitlines())}
    from essays import mount
    mount(app,path)
    routes(app, office)
    from studio_routes import mount_studio
    mount_studio(app)
    return app

def main():
    import argparse,uvicorn,os
    from model_provider import LocalModel
    p=argparse.ArgumentParser()
    p.add_argument("--db",default="agent-lab.db");p.add_argument("--port",type=int,default=8767)
    args=p.parse_args()
    model=os.environ.get("AGENT_LAB_LOCAL_MODEL","").strip()
    endpoint=os.environ.get("AGENT_LAB_MODEL_ENDPOINT","http://127.0.0.1:11434/v1/chat/completions")
    provider=LocalModel(model,endpoint) if model else None
    uvicorn.run(create_app(args.db,provider),host="127.0.0.1",port=args.port)
if __name__=="__main__":main()
