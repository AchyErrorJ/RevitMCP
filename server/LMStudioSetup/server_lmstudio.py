# -*- coding: utf-8 -*-
"""
LM Studio Compatible Server for Revit MCP
==========================================
This version uses the OpenAI-compatible API provided by LM Studio
instead of the Anthropic Claude API.

Usage:
1. Start LM Studio and load a model (recommended: Qwen2.5-72B-Instruct or similar)
2. Enable the Local Server in LM Studio (default: http://localhost:1234)
3. Run this server: python server_lmstudio.py
4. Connect your frontend to http://localhost:8000

Recommended Models for Tool Use:
- Qwen2.5-72B-Instruct (best for function calling)
- Llama-3.1-70B-Instruct
- Mistral-Large-Instruct-2407
- DeepSeek-Coder-V2
"""

import os
import json
import asyncio
import time
from datetime import datetime
from queue import Queue
import logging
import re
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, List
import httpx

# NEW: Use OpenAI client instead of Anthropic
from openai import OpenAI

from manual_schemas import merge_schemas, print_schema_comparison

# Import your tool registration and schema generator
from tools import register_tools as register_all_tools
from openai_tools_schema import generate_all_schemas, print_schema_stats


# --- CONFIGURATION ---
# LM Studio runs locally, no API key needed
LMSTUDIO_BASE_URL = os.environ.get("LMSTUDIO_URL", "http://localhost:1234/v1")
LMSTUDIO_MODEL = os.environ.get("LMSTUDIO_MODEL", "local-model")  # LM Studio uses "local-model" by default
FILTER_TOOLS = False
REVIT_PORT = 48884
BASE_URL = f"http://localhost:{REVIT_PORT}/revit_mcp"

# --- HELPER: TOOL ALIASES (Handles LLM Guessing) ---
TOOL_ALIASES = {
    "get_current_document": "get_revit_model_info",
    "place_furniture": "place_family",
    "place_revit_door": "place_door",
    "place_revit_window": "place_window"
}

# --- TOOL REGISTRY SETUP (FastMCP style) ---
class ToolRegistry:
    def __init__(self):
        self.tools_map = {}
        self.tools_list = []

    def tool(self):
        def decorator(func):
            self.tools_map[func.__name__] = func
            return func
        return decorator

registry = ToolRegistry()
print("Loading all available tools...")

# --- RESTORED HELPER FUNCTIONS (HTTP Communication to C# Revit Server) ---
async def revit_get(endpoint, ctx=None):
    url = f"{BASE_URL}{endpoint}"
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(url, timeout=60.0)
            return resp.json()
        except Exception as e:
            return {"error": f"HTTP GET Failed: {str(e)}"}

async def revit_post(endpoint, data, ctx=None):
    url = f"{BASE_URL}{endpoint}"
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json=data, timeout=60.0)
            return resp.json()
        except Exception as e:
            return {"error": f"HTTP POST Failed: {str(e)}"}

# Register all tools
register_all_tools(registry, revit_get, revit_post, None)
registry.tools_list = generate_all_schemas(registry)
print(f"✅ Registered {len(registry.tools_map)} tools.")

# --- OpenAI TOOLS FORMAT (LM Studio uses this directly) ---
# The registry.tools_list is already in OpenAI format!
OPENAI_TOOLS = registry.tools_list

# --- TOOL FILTERING (Reduces token usage - important for local models!) ---
def filter_tools_for_request(user_message: str, all_tools: list, history: list = None) -> list:
    """Return only tools relevant to the user's request.
    
    This is even MORE important for local models which have smaller context windows
    and may struggle with too many tools.
    """
    
    print(f"🔍 Filtering tools for: {user_message[:50]}...")
    
    message_lower = user_message.lower()
    
    # COMPLEX REQUEST DETECTION
    complex_indicators = [
        "phase", "workflow", "sequential", "steps", "then", "after that",
        "bim coordinator", "7-phase", "multi-step", "stress test"
    ]
    
    full_context = user_message.lower()
    if history:
        for msg in history[-4:]:
            content = msg.get("content", "")
            if isinstance(content, str):
                full_context += " " + content.lower()
    
    is_complex_workflow = (
        len(full_context) > 500 or
        any(indicator in full_context for indicator in complex_indicators)
    )
    
    if is_complex_workflow:
        print(f"🔧 COMPLEX WORKFLOW DETECTED - using ALL {len(all_tools)} tools")
        return all_tools
    
    # Define tool categories with keywords
    tool_categories = {
        "room": ["room", "space", "area", "separation"],
        "wall": ["wall", "partition", "shell", "rectangular"],
        "door": ["door", "entrance", "opening"],
        "window": ["window", "glazing"],
        "floor": ["floor", "slab"],
        "roof": ["roof", "flat roof"],
        "level": ["level", "story", "datum", "parapet"],
        "grid": ["grid", "axis"],
        "view": ["view", "section", "elevation", "plan"],
        "sheet": ["sheet", "drawing", "documentation"],
        "family": ["family", "furniture", "equipment", "load"],
        "parameter": ["parameter", "property", "comments"],
        "schedule": ["schedule", "fields"],
        "dimension": ["dimension", "measure"],
        "text": ["text", "note"],
        "info": ["info", "list", "get", "show", "find"],
    }
    
    # Map categories to tool patterns
    category_tool_patterns = {
        "room": ["room", "separation"],
        "wall": ["wall"],
        "door": ["door"],
        "window": ["window"],
        "floor": ["floor"],
        "roof": ["roof"],
        "level": ["level"],
        "grid": ["grid"],
        "view": ["view", "viewport"],
        "sheet": ["sheet", "viewport"],
        "family": ["family", "place", "load"],
        "parameter": ["parameter"],
        "schedule": ["schedule", "field"],
        "dimension": ["dimension"],
        "text": ["text"],
        "info": ["get", "list", "info"],
    }
    
    # Always include these essential tools
    always_include = {
        "get_revit_model_info",
        "get_selected_elements",
        "list_levels",
        "get_element_parameters",
        "load_family",
    }
    
    # Find matching categories
    matched_categories = set()
    for category, keywords in tool_categories.items():
        if any(keyword in message_lower for keyword in keywords):
            matched_categories.add(category)
    
    # Get tool patterns
    relevant_patterns = set()
    for category in matched_categories:
        if category in category_tool_patterns:
            relevant_patterns.update(category_tool_patterns[category])
    
    # Filter tools
    relevant_tools = set(always_include)
    for tool in all_tools:
        tool_name = tool["function"]["name"].lower()
        if any(pattern in tool_name for pattern in relevant_patterns):
            relevant_tools.add(tool["function"]["name"])
    
    # Filter the actual tool definitions
    filtered = [t for t in all_tools if t["function"]["name"] in relevant_tools]
    
    # Limit to 15 tools max for local models (they struggle with too many)
    if len(filtered) > 100 :
        print(f"⚠️ Too many tools ({len(filtered)}), limiting to 15 most relevant")
        filtered = filtered[:15]
    
    print(f"🔧 Filtered tools: {len(filtered)} of {len(all_tools)}")
    
    return filtered


# --- API CLIENT & SERVER ---
print(f"🔌 Connecting to LM Studio at {LMSTUDIO_BASE_URL}")
client = OpenAI(
    base_url=LMSTUDIO_BASE_URL,
    api_key="not-needed"  # LM Studio doesn't require an API key
)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- HEALTH CHECK ENDPOINT ---
@app.get("/health")
async def health():
    return {"status": "ok", "backend": "lmstudio"}


# --- LOG STREAM ENDPOINT ---
from asyncio import Queue as AsyncQueue
log_subscribers = []

def broadcast_log(message: str):
    for queue in log_subscribers:
        try:
            queue.put_nowait({"message": message})
        except:
            pass


# --- SSE IMPORTS ---
try:
    from sse_starlette.sse import EventSourceResponse
except ImportError:
    print("⚠️ sse_starlette not installed. Run: pip install sse-starlette")
    EventSourceResponse = None


@app.get("/log-stream")
async def log_stream():
    """SSE endpoint for streaming server logs to frontend"""
    if EventSourceResponse is None:
        return {"error": "SSE not available. Install sse-starlette."}
    
    async def event_generator():
        queue = asyncio.Queue()
        log_subscribers.append(queue)
        try:
            while True:
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield {
                        "event": "log",
                        "data": json.dumps(data)
                    }
                except asyncio.TimeoutError:
                    yield {"event": "keepalive", "data": ""}
        finally:
            log_subscribers.remove(queue)
    
    return EventSourceResponse(event_generator())


@app.post("/internal-log")
async def internal_log(data: dict = None):
    if data:
        message = data.get("message", str(data))
        print(f"📝 Frontend: {message}")
        broadcast_log(message)
    return {"status": "ok"}


# --- REQUEST MODEL ---
class ChatRequest(BaseModel):
    message: str
    history: list = []


# --- SYSTEM PROMPT ---
SYSTEM_PROMPT = """You are an expert Revit Automation Assistant."""
#You have access to tools to modify the Revit model directly.
#Your priority is to complete the user's request using the available tools.

#IMPORTANT RULES:
#1. ALWAYS 'List then Act' - use list_ tools first to get IDs, then use action tools
#2. Do NOT guess IDs or type names - always query them first
#3. Execute tools one at a time until the request is complete
#4. For batch operations, use the _batch versions of tools when available
#5. When placing doors/windows, you need: host_id, point, family_name, type_name

#If you need to create elements:
#- First list available types (list_wall_types, list_door_types, etc.)
#- Then list existing elements if needed (list_walls, list_levels, etc.)
#- Finally create/place the elements with the correct parameters

#Be precise with coordinates. All units are in feet."""


# --- HELPER: SUMMARIZE TOOL RESULT ---
def summarize_tool_result(result: str, max_length: int = 500) -> str:
    """Summarize verbose tool results. More generous limit for local models."""
    if len(result) <= max_length:
        return result
    
    try:
        data = json.loads(result)
        if isinstance(data, list):
            count = len(data)
            if count > 3:
                return json.dumps({"count": count, "sample": data[:3]})
            return json.dumps(data)
        if isinstance(data, dict):
            if "error" in data:
                return result[:max_length]
            return json.dumps(data)
    except:
        pass
    
    return result[:max_length] + "...[truncated]"


# --- HELPER: EXECUTE TOOL ---
async def execute_tool_call(tool_name, tool_input):
    """Executes the Python function with a timeout."""
    tool_name = TOOL_ALIASES.get(tool_name, tool_name)
    
    param_fixes = {"level_id": "level_name", "wall_type_name": "wall_type", "wall_id": "host_id", "location": "point", "door_type": "type_name", "window_type": "type_name"}
    tool_input = {param_fixes.get(k, k): v for k, v in tool_input.items()}

    if tool_name not in registry.tools_map:
        return f"Error: Tool {tool_name} not found in registry."

    try:
        func = registry.tools_map[tool_name]
        print(f"🛠️ Executing {tool_name} with args: {tool_input}")
        
        result = await asyncio.wait_for(func(**tool_input), timeout=30.0)
        
        print(f"✅ {tool_name} completed successfully")
        return str(result)
    except asyncio.TimeoutError:
        print(f"⏰ {tool_name} timed out after 30 seconds")
        return f"Error: {tool_name} timed out after 30 seconds"
    except Exception as e:
        print(f"❌ Error executing {tool_name}: {e}")
        return f"Error executing {tool_name}: {str(e)}"


# --- HELPER: SANITIZE HISTORY ---
def sanitize_history(history):
    """Convert history to simple message format for OpenAI API."""
    sanitized = []
    
    for msg in history:
        content = msg.get("content", "")
        role = msg.get("role", "user")
        
        # Extract just text
        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            text_parts = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    text_parts.append(block.get("text", ""))
            text = " ".join(text_parts)
        else:
            continue
        
        if text.strip():
            sanitized.append({"role": role, "content": text})
    
    return sanitized


# --- API ENDPOINT ---
@app.post("/chat")
async def chat_endpoint(req: ChatRequest):
    timeout_seconds = 900 # 5 minutes for local models (they're slower)
    
    try:
        return await asyncio.wait_for(
            _chat_endpoint_logic(req),
            timeout=timeout_seconds
        )
    except asyncio.TimeoutError:
        print(f"⏰ Request timed out after {timeout_seconds} seconds")
        return {"reply": f"Request timed out after {timeout_seconds} seconds."}


async def _chat_endpoint_logic(req: ChatRequest):
    """Main chat logic using OpenAI-compatible API (LM Studio)."""
    
    print(">>> _chat_endpoint_logic started (LM Studio mode)")
    
    # Token tracking (estimates for local models)
    total_tool_calls = 0
    progress_updates = []
    
    def add_progress(message: str):
        print(f"📢 {message}")
        progress_updates.append(message)
    
    print(">>> Sanitizing history...")
    
    # Build messages list with system prompt first
    llm_messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    # Add sanitized history
    llm_messages.extend(sanitize_history(req.history))
    
    # Add current user message
    llm_messages.append({"role": "user", "content": req.message})
    
    print(f"📜 Total messages: {len(llm_messages)}")
    
    # Filter tools

    if FILTER_TOOLS:
        print(">>> Filtering tools...")
        filtered_tools = filter_tools_for_request(req.message, OPENAI_TOOLS, req.history)
    else:
        print(">>> Using ALL tools (local model mode)")
        filtered_tools = OPENAI_TOOLS
    print(f"🔧 Using {len(filtered_tools)} tools")
    
    # Maximum iterations
    max_iterations = 50  # Lower for local models
    iteration = 0
    
    while iteration < max_iterations:
        iteration += 1
        
        # Compress history if too long (local models have smaller contexts)
        if len(llm_messages) > 1000:
            print(f"🗜️ Compressing history (was {len(llm_messages)} messages)")
            # Keep system + first user + last 6
            llm_messages = [llm_messages[0], llm_messages[1]] + llm_messages[-6:]
            print(f"🗜️ Compressed to {len(llm_messages)} messages")
        
        add_progress(f"Step {iteration}: Calling LM Studio...")
        
        try:
            # Make API call to LM Studio
            response = client.chat.completions.create(
                model=LMSTUDIO_MODEL,
                messages=llm_messages,
                tools=filtered_tools if filtered_tools else None,
                tool_choice="auto" if filtered_tools else None,
                max_tokens=2048,
                temperature=0.78  # Lower temperature for more deterministic tool use
            )
            
            print(f"📡 API response received. Finish reason: {response.choices[0].finish_reason}")
            
        except Exception as e:
            print(f"❌ API Error: {e}")
            add_progress(f"❌ Error: {str(e)[:50]}")
            return {
                "reply": f"LM Studio API Error: {str(e)}",
                "usage": {"tool_calls": total_tool_calls},
                "progress": progress_updates
            }
        
        # Get the response message
        response_message = response.choices[0].message
        
        # Check for tool calls
        tool_calls = response_message.tool_calls or []
        
        print(f"🔧 Found {len(tool_calls)} tool call(s)")
        
        # If no tool calls, we're done
        if not tool_calls:
            final_text = response_message.content or "Task completed."
            print(f"✅ Final response (no tools): {final_text[:100]}...")
            add_progress(f"✅ Complete! ({total_tool_calls} tool calls)")
            return {
                "reply": final_text,
                "usage": {"tool_calls": total_tool_calls},
                "progress": progress_updates
            }
        
        # Add the assistant's response (with tool calls) to messages
        llm_messages.append({
            "role": "assistant",
            "content": response_message.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments
                    }
                }
                for tc in tool_calls
            ]
        })
        
        # Execute all tool calls and add results
        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            
            # Parse arguments
            try:
                tool_input = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                tool_input = {}
                print(f"⚠️ Failed to parse arguments for {tool_name}")
            
            add_progress(f"Executing: {tool_name}")
            
            # Execute the tool
            result = await execute_tool_call(tool_name, tool_input)
            
            # Summarize result
            summarized_result = summarize_tool_result(str(result))
            
            total_tool_calls += 1
            
            # Add tool result to messages (OpenAI format)
            llm_messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": summarized_result
            })
        
        print(f"✅ Executed {len(tool_calls)} tool(s)")
        
        # If finish reason is "stop", we might be done
        if response.choices[0].finish_reason == "stop":
            final_text = response_message.content
            if final_text:
                add_progress(f"✅ Complete! ({total_tool_calls} tool calls)")
                return {
                    "reply": final_text,
                    "usage": {"tool_calls": total_tool_calls},
                    "progress": progress_updates
                }
    
    # Max iterations reached
    add_progress(f"⚠️ Reached maximum iterations ({max_iterations})")
    return {
        "reply": f"Maximum iterations ({max_iterations}) reached. Try a simpler request.",
        "usage": {"tool_calls": total_tool_calls},
        "progress": progress_updates
    }


# --- SIMPLE PLANNER FOR LOCAL MODELS ---
async def simple_plan_and_execute(user_request: str, execute_tool_func, available_tools: list) -> dict:
    """
    A simpler planner for local models that creates a plan without extended thinking.
    Uses the local model to create a JSON plan, then executes it.
    """
    
    # Create planning prompt
    tool_names = [t["function"]["name"] for t in available_tools[:20]]  # Limit tools in prompt
    
    planning_prompt = f"""Create a step-by-step plan to accomplish this request:
{user_request}

Available tools: {', '.join(tool_names)}

Return ONLY a JSON array of steps, each with "tool" and "params" keys.
Example:
[
  {{"tool": "list_levels", "params": {{}}}},
  {{"tool": "create_wall", "params": {{"start_point": [0,0,0], "end_point": [10,0,0], "level_name": "Level 0"}}}}
]

JSON plan:"""

    try:
        response = client.chat.completions.create(
            model=LMSTUDIO_MODEL,
            messages=[
                {"role": "system", "content": "You are a planning assistant. Return only valid JSON."},
                {"role": "user", "content": planning_prompt}
            ],
            max_tokens=2000,
            temperature=0.1
        )
        
        plan_text = response.choices[0].message.content
        
        # Extract JSON from response
        if "```json" in plan_text:
            plan_text = plan_text.split("```json")[1].split("```")[0]
        elif "```" in plan_text:
            plan_text = plan_text.split("```")[1].split("```")[0]
        
        steps = json.loads(plan_text.strip())
        
        print(f"📋 Plan created with {len(steps)} steps")
        
        # Execute each step
        results = []
        for i, step in enumerate(steps):
            tool_name = step.get("tool", "")
            params = step.get("params", {})
            
            print(f"🔧 Step {i+1}: {tool_name}")
            
            try:
                result = await execute_tool_func(tool_name, params)
                results.append({"step": i+1, "tool": tool_name, "status": "success"})
            except Exception as e:
                results.append({"step": i+1, "tool": tool_name, "status": "error", "error": str(e)})
        
        return {
            "success": True,
            "reply": f"Executed {len(steps)} steps. {sum(1 for r in results if r['status'] == 'success')} succeeded.",
            "results": results
        }
        
    except Exception as e:
        return {
            "success": False,
            "reply": f"Planning failed: {str(e)}"
        }


if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("🚀 Revit Agent Server (LM Studio Mode)")
    print(f"🔌 LM Studio URL: {LMSTUDIO_BASE_URL}")
    print(f"📦 Model: {LMSTUDIO_MODEL}")
    print(f"🔧 Tools loaded: {len(registry.tools_map)}")
    print("=" * 60)
    print("\n⚠️  Make sure LM Studio is running with a model loaded!")
    print("   Recommended: Qwen2.5-72B-Instruct or Llama-3.1-70B\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)
