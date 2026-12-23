"""Explicit opt-in loopback-only OpenAI-compatible structured claim adapter."""
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
import json
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError("Model redirects are not allowed.")
class LocalModel:
    def __init__(self,model,endpoint="http://127.0.0.1:11434/v1/chat/completions"):
        parsed=urlsplit(endpoint)
        if parsed.scheme!="http" or parsed.hostname!="127.0.0.1" or parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment or parsed.path!="/v1/chat/completions" or parsed.port is None:
            raise ValueError("Use an explicit http://127.0.0.1:PORT/v1/chat/completions endpoint.")
        if not isinstance(model,str) or not model.strip() or len(model)>120:raise ValueError("Set a configured local model name.")
        self.model=model;self.endpoint=endpoint
    def __call__(self,sources):
        body={"model":self.model,"stream":False,"temperature":0,"max_tokens":300,"response_format":{"type":"json_object"},"messages":[{"role":"system","content":"Return JSON object with only claims, an array of {text,citations}. Use every supplied synthetic source exactly once. Text must equal the source claim verbatim; citations must be a list with that source ID. No extra content or actions."},{"role":"user","content":json.dumps({"sources":sources})}]}
        opener=build_opener(ProxyHandler({}),NoRedirect())
        with opener.open(Request(self.endpoint,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"},method="POST"),timeout=5) as response:
            raw=response.read(100001)
            if len(raw)>100000:raise ValueError("Response too large.")
        result=json.loads(json.loads(raw)["choices"][0]["message"]["content"])
        if not isinstance(result,dict) or set(result)!={"claims"} or not isinstance(result["claims"],list) or len(result["claims"])>10:raise ValueError("Malformed structured claims.")
        for c in result["claims"]:
            if not isinstance(c,dict) or set(c)!={"text","citations"} or not isinstance(c["text"],str) or len(c["text"])>240 or not isinstance(c["citations"],list) or any(not isinstance(i,str) or len(i)>50 for i in c["citations"]):raise ValueError("Malformed claim.")
        return result["claims"]
