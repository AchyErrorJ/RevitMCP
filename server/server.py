import uvicorn
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import asyncio
import httpx  # <--- NEW: Needed to talk to Revit
import json

# Connect to your Orchestrator
from client_orchestrator import create_orchestrator

app = FastAPI()

# --- 1. NEW: Global Log Queue ---
# This holds messages waiting to be sent to the UI
log_queue = asyncio.Queue()

async def broadcast_log(message: str, type: str = "info"):
    """Push a log message to the UI"""
    payload = json.dumps({"type": type, "message": message})
    await log_queue.put(f"data: {payload}\n\n")

    # Also print to terminal so you don't lose that visibility
    print(f"[{type.upper()}] {message}")

# 1. CORS Setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"],
)

# Initialize the Brain
print(" Initializing Orchestrator...")
orchestrator = create_orchestrator()

class ChatRequest(BaseModel):
    message: str
    history: Optional[List[Dict[str, Any]]] = []
    image: Optional[str] = None

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    print(f"\n[UI Request]: {request.message}")
    if request.image:
         print(f"   📎 Image attached ({len(request.image)} bytes)")

    try:
        # Pass the image data to execute
        result = await orchestrator.execute(request.message, image_data=request.image)
        
        # Format response
        if result.get("success"):
            if result.get("strategy") == "template":
                return {"reply": f" **Template Executed:** {result.get('template_name')}\n\nCheck Revit for the results."}
            elif result.get("strategy") == "llm_plan":
                steps = len(result.get("execution_results", {}).get("results", []))
                return {"reply": f" **Plan Complete:** Executed {steps} steps."}
            else:
                return {"reply": result.get("final_response", "Command executed.")}
        else:
            return {"reply": f" **Error:** {result.get('error', 'Unknown failure')}"}
            
    except Exception as e:
        print(f" Server Error: {e}")
        return {"reply": f"Critical Server Error: {str(e)}"}

# --- 3. UPDATED: Real Log Stream ---
@app.get("/log-stream")
async def log_stream():
    async def event_generator():
        while True:
            # Wait for a new message in the queue
            data = await log_queue.get()
            yield data
            # No sleep needed here; queue.get() waits automatically
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")

# --- 🛑 THE FIX: PROXY ROUTE ---
# This catches ANY request to /revit_mcp/... and forwards it to port 48884
# Replace the old proxy_to_revit function with this one:
#@app.api_route("/revit_mcp/{path_name:path}", methods=["GET", "POST", "PUT", "DELETE"])
#async def proxy_to_revit(path_name: str, request: Request):
#    
#    # 1. Build the destination URL (Revit Port 48884)
#    revit_url = f"http://localhost:48884/revit_mcp/{path_name}"
#    
#    # 2. Grab the original Method (e.g., POST) and Body (Raw Data)
#    method = request.method
#    body = await request.body()
#    
#    print(f"   🔄 Proxying {method} request to: {revit_url}")
#    
#    async with httpx.AsyncClient() as client:
#        try:
#            # 3. Forward the request exactly as is (Wait up to 90 seconds)
#            resp = await client.request(
#                method=method,
#                url=revit_url,
#                content=body,
#                timeout=90.0
#           )
#            
#            # Check for errors from Revit
#            if resp.status_code != 200:
#                print(f"   ⚠️ Revit Error {resp.status_code}: {resp.text}")
#                
#            return resp.json()
#           
#        except httpx.ReadTimeout:
#             print(f"   ⏳ Revit timed out (it might be busy processing geometry).")
#             # We return a fake success to stop the UI from crashing, 
#             # assuming Revit is just slow but working.
#             return {"status": "processing", "message": "Revit is taking a long time, check the window."}
#             
#        except Exception as e:
#             print(f"   ❌ Proxy Connection Error: {e}")
#             return {"error": str(e)}

if __name__ == "__main__":
    print("\n Revit AI Server Running on http://localhost:8001")
    uvicorn.run(app, host="0.0.0.0", port=8001)