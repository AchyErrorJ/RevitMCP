# -*- coding: utf-8 -*-
import os
import json
import asyncio
import time
from datetime import datetime
from queue import Queue
import logging
import re # For regex parsing the tool calls
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from anthropic import Anthropic 
from typing import Dict, Any, List
import httpx

from manual_schemas import merge_schemas, print_schema_comparison
from planner_executor import plan_and_execute

# Import your tool registration and schema generator
from tools import register_tools as register_all_tools
from openai_tools_schema import generate_all_schemas, print_schema_stats


# --- CONFIGURATION ---
# IMPORTANT: You must replace the placeholder with your key or use the environment variable
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY") 

REVIT_PORT = 48884
BASE_URL = f"http://localhost:{REVIT_PORT}/revit_mcp"

# --- HELPER: TOOL ALIASES (Handles LLM Guessing) ---
# When the LLM guesses a non-existent tool name, redirect it to the correct one.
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
        self.tools_list = [] # For OpenAI JSON Schema

    def tool(self):
        def decorator(func):
            # CRITICAL FIX: Use dictionary assignment syntax and return func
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
# --- END RESTORED HELPERS ---


# Register all tools, passing the restored helpers
register_all_tools(registry, revit_get, revit_post, None) 
registry.tools_list = generate_all_schemas(registry)
print(f"✅ Registered {len(registry.tools_map)} tools.")

# --- CONVERSION HELPER ---
def convert_to_anthropic_tools(openai_schemas):
    """Converts OpenAI-style JSON schemas to Anthropic's format."""
    anthropic_tools = []
    for schema in openai_schemas:
        func = schema["function"]
        # Anthropic requires 'input_schema' instead of 'parameters'
        anthropic_tools.append({
            "name": func["name"],
            "description": func["description"],
            "input_schema": func["parameters"]
        })
    return anthropic_tools

# --- MODEL SELECTION ---
CLAUDE_MODEL_SONNET = "claude-sonnet-4-20250514"    # For complex reasoning
CLAUDE_MODEL_HAIKU = "claude-haiku-4-5-20251001"    # For simple tool calls (cheaper/faster)

def select_model_for_task(user_message: str, iteration: int, last_tool_count: int = 0) -> str:
    """
    Select the appropriate model based on task complexity.
    
    Use Haiku for:
    - Simple queries (list, get, show)
    - Follow-up tool calls in a chain (iterations 2+)
    - Single tool operations
    
    Use Sonnet for:
    - Complex multi-step planning (first iteration)
    - Analysis and reasoning
    - When user asks "why", "how", "explain"
    """
    message_lower = user_message.lower()
    
    # Always use Sonnet for first iteration (planning)
    if iteration == 1:
        # But check if it's a simple query
        simple_keywords = ["list", "get", "show", "what are", "how many", "find"]
        complex_keywords = ["create", "build", "design", "plan", "why", "how do", "explain", "analyze", "multiple", "all"]
        
        is_simple = any(kw in message_lower for kw in simple_keywords)
        is_complex = any(kw in message_lower for kw in complex_keywords)
        
        if is_simple and not is_complex:
            print(f"🤖 Using HAIKU (simple query)")
            return CLAUDE_MODEL_HAIKU
        else:
            print(f"🤖 Using SONNET (complex/planning)")
            return CLAUDE_MODEL_SONNET
    
    # For iterations 2+, use Haiku (just executing the plan)
    print(f"🤖 Using HAIKU (iteration {iteration}, executing plan)")
    return CLAUDE_MODEL_HAIKU


# Initialize the global CLAUDE_TOOLS list
CLAUDE_TOOLS = convert_to_anthropic_tools(registry.tools_list)


# --- TOOL FILTERING (Reduces token usage) ---
def filter_tools_for_request(user_message: str, all_tools: list, history: list = None) -> list:
    """Return only tools relevant to the user's request."""
    
    print(f"🔍 Filtering tools for: {user_message[:50]}...")
    
    message_lower = user_message.lower()
    
    # COMPLEX REQUEST DETECTION: Check both current message AND recent history
    complex_indicators = [
        "phase", "workflow", "sequential", "steps", "then", "after that",
        "bim coordinator", "model, detail", "7-phase", "multi-step",
        "do not skip", "execute this", "stress test"
    ]
    
    
    # Build full context from history + current message
    full_context = user_message.lower()
    if history:
        for msg in history[-4:]:  # Check last 4 messages in history
            content = msg.get("content", "")
            if isinstance(content, str):
                full_context += " " + content.lower()
            elif isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        full_context += " " + block.get("text", "").lower()
    
    is_complex_workflow = (
        len(full_context) > 500 or  # Long context is usually complex
        any(indicator in full_context for indicator in complex_indicators)
    )
    
    # Also detect "yes" / "continue" / "do it" type follow-ups after complex requests
    continuation_phrases = ["yes", "yest", "do it", "go ahead", "continue", "proceed", "all of it", "execute", "run it"]
    is_continuation = any(phrase in message_lower for phrase in continuation_phrases)
    
    if is_complex_workflow:
        print(f"🔧 COMPLEX WORKFLOW DETECTED - using ALL {len(all_tools)} tools")
        return all_tools
    
    if is_continuation and history and len(history) > 0:
        # Check if recent history had a complex request
        print(f"🔧 CONTINUATION DETECTED - using ALL {len(all_tools)} tools")
        return all_tools
    
    # Define tool categories with keywords that trigger them
    tool_categories = {
        # Geometry keywords
        "room": ["room", "space", "area", "separation", "lobby", "hall"],
        "wall": ["wall", "partition", "shell", "rectangular"],
        "door": ["door", "entrance", "opening", "entry"],
        "window": ["window", "glazing"],
        "floor": ["floor", "slab", "boundary"],
        "ceiling": ["ceiling"],
        "roof": ["roof", "flat roof", "slope"],
        "stair": ["stair", "step"],
        "railing": ["railing", "handrail", "guard"],
        "column": ["column", "pillar"],
        "beam": ["beam", "framing"],
        
        # Model organization
        "level": ["level", "story", "storey", "floor plan", "datum", "parapet", "height"],
        "grid": ["grid", "axis"],
        "view": ["view", "section", "elevation", "plan", "3d", "viewport"],
        "sheet": ["sheet", "drawing", "print", "documentation", "a-300", "a-"],
        
        # Elements & selection
        "select": ["select", "pick", "chosen", "highlighted"],
        "element": ["element", "object", "component"],
        "delete": ["delete", "remove", "erase"],
        "move": ["move", "relocate", "shift"],
        "copy": ["copy", "duplicate"],
        "modify": ["modify", "change", "edit", "update"],
        
        # Families & types
        "family": ["family", "families", "furniture", "equipment", "fixture", "load", "component", "generic", "exterior"],
        "type": ["type", "style"],
        "parameter": ["parameter", "property", "attribute", "comments", "enrichment", "mark"],
        
        # Documentation & annotation
        "tag": ["tag", "label", "annotation", "auto_tag"],
        "dimension": ["dimension", "measure", "distance", "chain"],
        "text": ["text", "note", "notes"],
        "schedule": ["schedule", "fields"],
        
        # Info & queries
        "info": ["info", "information", "what", "list", "get", "show", "tell", "find", "search"],
    }
    
    # Map categories to tool name patterns - include BOTH getters and creators
    category_tool_patterns = {
        "room": ["room", "separation"],
        "wall": ["wall"],
        "door": ["door"],
        "window": ["window"],
        "floor": ["floor"],
        "ceiling": ["ceiling"],
        "roof": ["roof"],
        "stair": ["stair"],
        "railing": ["railing"],
        "column": ["column"],
        "beam": ["beam"],
        "level": ["level"],
        "grid": ["grid"],
        "view": ["view", "viewport"],
        "sheet": ["sheet", "viewport"],
        "select": ["select", "element"],
        "element": ["element"],
        "delete": ["delete"],
        "move": ["move"],
        "copy": ["copy"],
        "modify": ["modify", "update", "set"],
        "family": ["family", "place", "load"],
        "type": ["type"],
        "parameter": ["parameter"],
        "tag": ["tag", "family", "load"],
        "dimension": ["dimension"],
        "text": ["text"],
        "schedule": ["schedule", "field"],
        "info": ["get", "list", "info"],
    }
    
    # When these categories are matched, also include these related categories
    related_categories = {
        "tag": ["family"],
        "window": ["family", "wall"],
        "door": ["family", "wall"],
        "room": ["level", "wall"],
        "wall": ["level", "family"],
        "floor": ["level"],
        "roof": ["level"],
        "sheet": ["view"],
        "dimension": ["grid"],
        "schedule": ["parameter"],
    }
    
    # Always include these essential tools
    always_include = {
        "get_revit_model_info",
        "get_selected_elements",
        "get_levels",
        "get_element_parameters",
        "load_family",           # Often needed
        "list_loaded_families",  # Useful for finding what's available
    }
    
    # Find which categories match the request
    matched_categories = set()
    for category, keywords in tool_categories.items():
        if any(keyword in message_lower for keyword in keywords):
            matched_categories.add(category)
    
    # Add related categories
    for category in list(matched_categories):
        if category in related_categories:
            matched_categories.update(related_categories[category])
    
    # Get tool patterns for matched categories
    relevant_patterns = set()
    for category in matched_categories:
        if category in category_tool_patterns:
            relevant_patterns.update(category_tool_patterns[category])
    
    # Filter tools by matching patterns in tool names
    relevant_tools = set(always_include)
    for tool in all_tools:
        tool_name_lower = tool["name"].lower()
        # Check if any pattern matches the tool name
        if any(pattern in tool_name_lower for pattern in relevant_patterns):
            relevant_tools.add(tool["name"])
    
    # If very few tools matched, add some general-purpose ones
    if len(relevant_tools) <= len(always_include) + 2:
        general_tools = [
            "get_walls", "get_rooms", "get_doors", "get_windows",
            "create_wall", "place_door", "place_window"
        ]
        for t in general_tools:
            relevant_tools.add(t)
    
    # Filter the actual tool definitions
    filtered = [t for t in all_tools if t["name"] in relevant_tools]
    
    print(f"🔧 Filtered tools: {len(filtered)} of {len(all_tools)} (matched categories: {matched_categories})")
    print(f"🔧 Selected tools: {[t['name'] for t in filtered]}")
    
    return filtered

# --- API CLIENT & SERVER ---
client = Anthropic(api_key=ANTHROPIC_API_KEY)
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
    return {"status": "ok"}


# --- LOG STREAM ENDPOINT (for frontend console) ---
from asyncio import Queue
import asyncio

# Global log queue for streaming logs to frontend
log_queue: Queue = None
log_subscribers = []

def broadcast_log(message: str):
    """Send log message to all subscribers"""
    for queue in log_subscribers:
        try:
            queue.put_nowait({"message": message})
        except:
            pass

@app.get("/log-stream")
async def log_stream():
    """SSE endpoint for streaming server logs to frontend"""
    async def event_generator():
        queue = Queue()
        log_subscribers.append(queue)
        try:
            while True:
                try:
                    # Wait for log message with timeout
                    data = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield {
                        "event": "log",
                        "data": json.dumps(data)
                    }
                except asyncio.TimeoutError:
                    # Send keepalive
                    yield {"event": "keepalive", "data": ""}
        finally:
            log_subscribers.remove(queue)
    
    return EventSourceResponse(event_generator())


@app.post("/internal-log")
async def internal_log(data: dict = None):
    """Endpoint for internal logging from frontend"""
    if data:
        message = data.get("message", str(data))
        print(f"📝 Frontend: {message}")
        broadcast_log(message)
    return {"status": "ok"}


# --- SSE IMPORTS ---
from sse_starlette.sse import EventSourceResponse
import asyncio
import json

# Global queue for progress updates (per request)
progress_queues = {}


# --- API REQUEST MODEL (must be defined before SSE functions) ---
class ChatRequest(BaseModel):
    message: str
    history: List[Dict[str, Any]] = []


# --- SSE STREAMING FUNCTIONS ---
async def stream_chat_progress(req: ChatRequest, request_id: str):
    """Generator that yields SSE events as the chat processes"""
    queue = asyncio.Queue()
    progress_queues[request_id] = queue
    
    try:
        # Start the actual processing in background
        task = asyncio.create_task(_chat_endpoint_logic_streaming(req, request_id))
        
        # Yield progress events as they come
        while True:
            try:
                # Wait for next progress update (with timeout)
                event = await asyncio.wait_for(queue.get(), timeout=1.0)
                
                if event.get("type") == "done":
                    # Final response
                    yield {
                        "event": "done",
                        "data": json.dumps(event.get("data", {}))
                    }
                    break
                elif event.get("type") == "error":
                    yield {
                        "event": "error",
                        "data": json.dumps(event.get("data", {}))
                    }
                    break
                else:
                    # Progress update
                    yield {
                        "event": "progress",
                        "data": json.dumps(event)
                    }
            except asyncio.TimeoutError:
                # Send keepalive
                yield {"event": "keepalive", "data": ""}
                
                # Check if task is done
                if task.done():
                    try:
                        result = task.result()
                        yield {
                            "event": "done",
                            "data": json.dumps(result)
                        }
                    except Exception as e:
                        yield {
                            "event": "error",
                            "data": json.dumps({"error": str(e)})
                        }
                    break
    finally:
        # Cleanup
        if request_id in progress_queues:
            del progress_queues[request_id]


@app.post("/chat/stream")
async def chat_stream_endpoint(req: ChatRequest):
    """SSE streaming endpoint for real-time progress updates"""
    import uuid
    request_id = str(uuid.uuid4())
    
    return EventSourceResponse(
        stream_chat_progress(req, request_id),
        media_type="text/event-stream"
    )


async def _chat_endpoint_logic_streaming(req: ChatRequest, request_id: str):
    """Chat logic with streaming progress updates via SSE"""
    
    queue = progress_queues.get(request_id)
    
    async def send_progress(message: str, data: dict = None):
        """Send progress update to SSE stream"""
        if queue:
            event = {"message": message}
            if data:
                event.update(data)
            await queue.put(event)
        print(f"📢 {message}")
    
    print(">>> _chat_endpoint_logic_streaming started")
    
    # Token tracking
    total_input_tokens = 0
    total_output_tokens = 0
    total_tool_calls = 0
    progress_updates = []
    
    def add_progress(message: str):
        progress_updates.append(message)
    
    try:
        await send_progress("🚀 Starting workflow...")
        
        system_prompt = """You are an expert Revit Automation Assistant. 
        You have access to tools to modify the model directly.
        Your priority is to complete the user's request using the available tools.
        You MUST execute tool calls one after the other until the request is complete.
        ALWAYS 'List then Act'. Do not guess IDs or names.
        If you need help with geometry rules, check documentation tools."""

        await send_progress("📋 Preparing request...")
        
        # Sanitize history
        llm_messages = sanitize_history(req.history)
        
        # Check complexity
        full_context = req.message.lower()
        for msg in req.history[-4:]:
            content = msg.get("content", "")
            if isinstance(content, str):
                full_context += " " + content.lower()
        
        complex_indicators = ["phase", "workflow", "sequential", "7-phase", "bim coordinator"]
        is_complex = any(ind in full_context for ind in complex_indicators)
        
        MAX_HISTORY = 10 if is_complex else 6
        if len(llm_messages) > MAX_HISTORY:
            llm_messages = llm_messages[-MAX_HISTORY:]
        
        llm_messages.append({
            "role": "user", 
            "content": [{"type": "text", "text": req.message}]
        })

        # Filter tools
        await send_progress("🔧 Loading tools...")
        filtered_tools = filter_tools_for_request(req.message, CLAUDE_TOOLS, req.history)
        
        if len(filtered_tools) < 5:
            filtered_tools = CLAUDE_TOOLS
        
        await send_progress(f"🔧 {len(filtered_tools)} tools ready")

        # Build base options
        base_options = {
            "max_tokens": 4096,
            "system": system_prompt
        }
        if filtered_tools:
            base_options["tools"] = filtered_tools

        # Agentic loop
        max_iterations = 40 if is_complex else 10  # More iterations for complex workflows
        iteration = 0
        last_tool_count = 0
        
        def estimate_tokens(messages):
            total_chars = len(json.dumps(messages))
            return total_chars // 4
        
        while iteration < max_iterations:
            iteration += 1
            
            await send_progress(f"🔄 Step {iteration}: Thinking...", {"iteration": iteration})
            
            # Select model
            selected_model = select_model_for_task(req.message, iteration, last_tool_count)
            base_options["model"] = selected_model
            
            # Check tokens
            estimated_tokens = estimate_tokens(llm_messages)
            tool_tokens = estimate_tokens(filtered_tools) if filtered_tools else 0
            total_estimated = estimated_tokens + tool_tokens
            
            MAX_SAFE_TOKENS = 150000
            if total_estimated > MAX_SAFE_TOKENS:
                llm_messages = [llm_messages[0]] + llm_messages[-4:]
                await send_progress("🗜️ Compressing context...")
            elif iteration > 6 and len(llm_messages) > 14:
                llm_messages = [llm_messages[0]] + llm_messages[-8:]
            
            # API call
            api_options = {**base_options, "messages": llm_messages}
            
            try:
                loop = asyncio.get_event_loop()
                response = await asyncio.wait_for(
                    loop.run_in_executor(None, lambda: client.messages.create(**api_options)),
                    timeout=120.0
                )
                
                total_input_tokens += response.usage.input_tokens
                total_output_tokens += response.usage.output_tokens
                
            except asyncio.TimeoutError:
                await send_progress(f"⏰ Timeout on step {iteration}")
                result = {
                    "reply": f"API call timed out on iteration {iteration}.",
                    "usage": {"input_tokens": total_input_tokens, "output_tokens": total_output_tokens, "total_tokens": total_input_tokens + total_output_tokens, "tool_calls": total_tool_calls},
                    "progress": progress_updates
                }
                if queue:
                    await queue.put({"type": "done", "data": result})
                return result
            except Exception as e:
                await send_progress(f"❌ Error: {str(e)[:50]}")
                result = {
                    "reply": f"API Error: {str(e)}",
                    "usage": {"input_tokens": total_input_tokens, "output_tokens": total_output_tokens, "total_tokens": total_input_tokens + total_output_tokens, "tool_calls": total_tool_calls},
                    "progress": progress_updates
                }
                if queue:
                    await queue.put({"type": "done", "data": result})
                return result
            
            # Get tool use blocks
            tool_use_blocks = [block for block in response.content if block.type == "tool_use"]
            
            # No tools = done
            if not tool_use_blocks:
                final_text = next((block.text for block in response.content if block.type == "text"), None)
                await send_progress(f"✅ Complete! ({total_tool_calls} tool calls)")
                add_progress(f"✅ Complete! ({total_tool_calls} tool calls)")
                
                result = {
                    "reply": final_text or "Task completed.",
                    "usage": {"input_tokens": total_input_tokens, "output_tokens": total_output_tokens, "total_tokens": total_input_tokens + total_output_tokens, "tool_calls": total_tool_calls},
                    "progress": progress_updates
                }
                if queue:
                    await queue.put({"type": "done", "data": result})
                return result
            
            # Serialize assistant response
            assistant_content = []
            for block in response.content:
                if block.type == "text":
                    assistant_content.append({"type": "text", "text": block.text})
                elif block.type == "tool_use":
                    assistant_content.append({"type": "tool_use", "id": block.id, "name": block.name, "input": dict(block.input)})
            
            llm_messages.append({"role": "assistant", "content": assistant_content})
            
            # Execute tools
            tool_results = []
            for tool_use_block in tool_use_blocks:
                tool_name = tool_use_block.name
                tool_input = dict(tool_use_block.input)
                tool_id = tool_use_block.id
                
                await send_progress(f"🛠️ {tool_name}", {"tool": tool_name})
                add_progress(f"Executing: {tool_name}")
                
                result = await execute_tool_call(tool_name, tool_input)
                
                total_tool_calls += 1
                summarized_result = summarize_tool_result(str(result))
                
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_id,
                    "content": summarized_result
                })
            
            llm_messages.append({"role": "user", "content": tool_results})
            last_tool_count = len(tool_use_blocks)
            
            if response.stop_reason == "end_turn":
                final_text = next((block.text for block in response.content if block.type == "text"), None)
                if final_text:
                    await send_progress(f"✅ Complete! ({total_tool_calls} tool calls)")
                    result = {
                        "reply": final_text,
                        "usage": {"input_tokens": total_input_tokens, "output_tokens": total_output_tokens, "total_tokens": total_input_tokens + total_output_tokens, "tool_calls": total_tool_calls},
                        "progress": progress_updates
                    }
                    if queue:
                        await queue.put({"type": "done", "data": result})
                    return result
        
        # Max iterations
        await send_progress(f"⚠️ Max iterations ({max_iterations}) reached")
        result = {
            "reply": "Maximum tool iterations reached.",
            "usage": {"input_tokens": total_input_tokens, "output_tokens": total_output_tokens, "total_tokens": total_input_tokens + total_output_tokens, "tool_calls": total_tool_calls},
            "progress": progress_updates
        }
        if queue:
            await queue.put({"type": "done", "data": result})
        return result
        
    except Exception as e:
        error_result = {"reply": f"Error: {str(e)}", "progress": progress_updates}
        if queue:
            await queue.put({"type": "error", "data": error_result})
        return error_result

# --- HELPER: SUMMARIZE TOOL RESULT ---
def summarize_tool_result(result: str, max_length: int = 300) -> str:
    """
    Summarize verbose tool results to reduce token usage.
    Aggressive summarization to keep context small.
    """
    if len(result) <= max_length:
        return result
    
    # Try to parse as JSON and extract key info
    try:
        import json
        data = json.loads(result)
        
        # If it's a list, just return count and 2 samples
        if isinstance(data, list):
            count = len(data)
            if count > 2:
                return json.dumps({"count": count, "sample": data[:2]})
            return json.dumps(data)
        
        # If it's a dict, keep minimal info
        if isinstance(data, dict):
            if "error" in data:
                return result[:max_length]
            if "status" in data:
                return json.dumps({"status": data.get("status"), "success": True})
            # Just confirm success
            return json.dumps({"success": True, "fields": len(data)})
    except:
        pass
    
    # Fallback: simple truncation
    return result[:max_length] + "...[truncated]"


# --- HELPER: EXECUTE TOOL (Calls Revit Server) ---
async def execute_tool_call(tool_name, tool_input):
    """Executes the Python function with a timeout."""
    import asyncio
    
    tool_name = TOOL_ALIASES.get(tool_name, tool_name)
    
    if tool_name not in registry.tools_map:
        return f"Error: Tool {tool_name} not found in registry."

    try:
        func = registry.tools_map[tool_name]
        print(f"🛠️ Executing {tool_name} with args: {tool_input}")
        
        # Add a 30-second timeout to prevent hanging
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
    """
    Convert history to text-only format to avoid broken tool_use/tool_result pairs.
    This is the safest approach - tool interactions are handled fresh each request.
    """
    sanitized = []
    
    for msg in history:
        content = msg.get("content", "")
        role = msg.get("role", "user")
        
        # Extract just text, ignore tool_use/tool_result blocks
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
        
        # Only add non-empty text messages
        if text.strip():
            sanitized.append({
                "role": role, 
                "content": [{"type": "text", "text": text}]
            })
    
    return sanitized


# --- API ENDPOINT ---
@app.post("/chat")
async def chat_endpoint(req: ChatRequest):
    import asyncio
    
    #Auto-detect if we should use planner-executor mode
    complex_indicators = ["phase", "workflow", "7-phase", "bim coordinator", "stress test"]
    use_planner = any(ind in req.message.lower() for ind in complex_indicators) or len(req.message) > 300

    if use_planner:
        print("🎯 Complex workflow detected - using Planner-Executor mode")
        from planner_executor import plan_and_execute
        result = await plan_and_execute(
            client=client,
            user_request=req.message,
            execute_tool_func=execute_tool_call,
            available_tools=CLAUDE_TOOLS
        )
        return {
            "reply": result.get("reply", "Execution complete"),
            "success": result.get("success", False),
            "usage": {"mode": "planner-executor"}
        }
    # Detect complex workflows for longer timeout
    # Check both current message AND history
    complex_indicators = ["phase", "workflow", "sequential", "7-phase", "bim coordinator", "stress test", "do not skip"]
    
    # Build full context
    full_context = req.message.lower()
    for msg in req.history[-4:]:
        content = msg.get("content", "")
        if isinstance(content, str):
            full_context += " " + content.lower()
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    full_context += " " + block.get("text", "").lower()
    
    is_complex = any(ind in full_context for ind in complex_indicators) or len(full_context) > 500
    
    # Also detect continuation of complex workflows
    continuation_phrases = ["yes", "continue", "proceed", "go ahead", "do it", "run it"]
    is_continuation = any(phrase in req.message.lower() for phrase in continuation_phrases)
    
    # Use longer timeout for complex multi-phase workflows or continuations with history
    if is_complex or (is_continuation and len(req.history) > 2):
        timeout_seconds = 600.0  # 10 minutes for complex workflows
        print(f"⏱️ Complex workflow detected - using {timeout_seconds}s timeout")
    else:
        timeout_seconds = 120 # 90 seconds for normal requests
    
    # Wrap the entire logic in a timeout
    try:
        return await asyncio.wait_for(
            _chat_endpoint_logic(req),
            timeout=timeout_seconds
        )
    except asyncio.TimeoutError:
        print(f"⏰ Request timed out after {timeout_seconds} seconds")
        return {"reply": f"Request timed out after {timeout_seconds} seconds. The workflow may be too complex. Try breaking it into smaller steps."}


async def _chat_endpoint_logic(req: ChatRequest):
    """Inner logic for chat endpoint, wrapped with timeout."""
    
    print(">>> _chat_endpoint_logic started")
    
    # Token tracking
    total_input_tokens = 0
    total_output_tokens = 0
    total_tool_calls = 0
    
    # Progress tracking for user feedback
    progress_updates = []
    
    def add_progress(message: str):
        """Add a progress update and print to console"""
        print(f"📢 {message}")
        progress_updates.append(message)
    
    system_prompt = """You are an expert Revit Automation Assistant. 
    You have access to tools to modify the model directly.
    Your priority is to complete the user's request using the available tools.
    You MUST execute tool calls one after the other until the request is complete.
    ALWAYS 'List then Act'. Do not guess IDs or names.
    If you need help with geometry rules, check documentation tools."""

    print(">>> Sanitizing history...")
    
    # 1. SANITIZE the incoming history (removes broken tool_use/tool_result pairs)
    llm_messages = sanitize_history(req.history)
    
    # Check if this is a complex workflow before trimming
    full_context = req.message.lower()
    for msg in req.history[-4:]:
        content = msg.get("content", "")
        if isinstance(content, str):
            full_context += " " + content.lower()
    
    complex_indicators = ["phase", "workflow", "sequential", "7-phase", "bim coordinator"]
    is_complex = any(ind in full_context for ind in complex_indicators)
    
    # LIMIT HISTORY: But keep more for complex workflows
    MAX_HISTORY = 10 if is_complex else 6
    if len(llm_messages) > MAX_HISTORY:
        print(f"⚠️ Trimming history from {len(llm_messages)} to {MAX_HISTORY} messages")
        llm_messages = llm_messages[-MAX_HISTORY:]
    
    print(f"📜 Sanitized history: {len(llm_messages)} messages")
    
    # 2. Add the new user message
    llm_messages.append({
        "role": "user", 
        "content": [{"type": "text", "text": req.message}]
    })

    print(">>> Building API options...")
    
    # 3. Build base API options (model will be selected per-iteration)
    base_options = {
        "max_tokens": 4096,
        "system": system_prompt
    }
    
    print(">>> Filtering tools...")
    
    # Filter tools based on user's request to reduce token usage
    # Pass history so we can detect continuations of complex workflows
    filtered_tools = filter_tools_for_request(req.message, CLAUDE_TOOLS, req.history)
    
    # FALLBACK: If filtering returns very few tools, use ALL tools
    # This prevents the model from getting stuck without needed tools
    if len(filtered_tools) < 5:
        print(f"⚠️ Filter returned only {len(filtered_tools)} tools - using ALL {len(CLAUDE_TOOLS)} tools instead")
        filtered_tools = CLAUDE_TOOLS
    
    if filtered_tools:
        base_options["tools"] = filtered_tools
    
    print(f">>> Starting agentic loop with {len(filtered_tools)} tools")

    # 4. AGENTIC LOOP - keeps running until Claude returns text (no more tools)
    # Check if complex workflow for more iterations
    complex_check = req.message.lower()
    is_complex_task = any(ind in complex_check for ind in ["phase", "workflow", "sequential", "7-phase", "bim"]) or len(req.message) > 500
    max_iterations = 40 if is_complex_task else 10
    iteration = 0
    
    # Track tool execution summary for compression
    tool_execution_summary = []
    last_tool_count = 0
    
    # Estimate tokens to prevent context overflow
    def estimate_tokens(messages):
        """Rough token estimate: ~4 chars per token"""
        import json
        total_chars = len(json.dumps(messages))
        return total_chars // 4
    
    while iteration < max_iterations:
        iteration += 1
    
        # SAFETY CHECK: Warn at iteration 8
        if iteration == 8:
            LogStreamer.log(f"⚠️ High iteration count ({iteration}), attempting to conclude", "warning")
            system_prompt += "\n\nIMPORTANT: You have made many tool calls. Please provide your final answer NOW based on the information you have gathered."
    
        # SAFETY CHECK: Force stop at iteration 12
        if iteration >= 12:
            LogStreamer.log(f"❌ Maximum iterations reached ({iteration}), forcing stop", "error")
            add_progress(f"⚠️ Too many iterations - task too complex")
            return {
                "reply": "This task required too many steps and was automatically stopped. Please:\n\n1. Break your request into smaller, specific tasks\n2. Be more specific about what you want\n3. Try one action at a time\n\nFor example, instead of 'design a complete building', try 'create 4 walls forming a 20x20 room'.",
                "usage": {
                    "input_tokens": total_input_tokens,
                    "output_tokens": total_output_tokens,
                    "total_tokens": total_input_tokens + total_output_tokens,
                    "tool_calls": total_tool_calls
                },
                "progress": progress_updates
            }
        
        # SELECT MODEL based on task complexity
        selected_model = select_model_for_task(req.message, iteration, last_tool_count)
        base_options["model"] = selected_model
        
        # ESTIMATE TOKENS and warn/compress if too high
        estimated_tokens = estimate_tokens(llm_messages)
        tool_tokens = estimate_tokens(filtered_tools) if filtered_tools else 0
        total_estimated = estimated_tokens + tool_tokens
        
        print(f"📏 Estimated tokens: {total_estimated} (messages: {estimated_tokens}, tools: {tool_tokens})")
        
        # If approaching context limit, force compression
        MAX_SAFE_TOKENS = 150000  # Leave headroom below 200K limit
        if total_estimated > MAX_SAFE_TOKENS:
            print(f"⚠️ TOKEN LIMIT WARNING: {total_estimated} > {MAX_SAFE_TOKENS}")
            # Aggressive compression - keep only first message and last 4
            llm_messages = [llm_messages[0]] + llm_messages[-4:]
            print(f"🗜️ Emergency compression to {len(llm_messages)} messages")
        
        # COMPRESS HISTORY: Start earlier for complex workflows
        # Check message count and compress if getting too large
        if len(llm_messages) > 12:
            print(f"🗜️ Compressing history (was {len(llm_messages)} messages)")
            # Keep first user message (original request) + last 8 messages
            llm_messages = [llm_messages[0]] + llm_messages[-8:]
            print(f"🗜️ Compressed to {len(llm_messages)} messages")
        
        # EMERGENCY: If estimated tokens too high, aggressive compress
        estimated = estimate_tokens(llm_messages) + estimate_tokens(filtered_tools)
        if estimated > 50000:
            print(f"⚠️ HIGH TOKEN COUNT: {estimated} - aggressive compression")
            llm_messages = [llm_messages[0]] + llm_messages[-6:]
            print(f"🗜️ Emergency compressed to {len(llm_messages)} messages")
        
        # Make API call with timeout
        api_options = {**base_options, "messages": llm_messages}
        
        # Log what we're sending
        msg_tokens = estimate_tokens(llm_messages)
        tool_tokens = estimate_tokens(filtered_tools) if filtered_tools else 0
        print(f"📏 Estimated tokens: {msg_tokens + tool_tokens} (messages: {msg_tokens}, tools: {tool_tokens})")
        add_progress(f"Step {iteration}: Calling Claude ({msg_tokens + tool_tokens} tokens)...")
        
        try:
            import asyncio
            # Wrap the sync API call to add timeout protection
            loop = asyncio.get_event_loop()
            response = await asyncio.wait_for(
                loop.run_in_executor(None, lambda: client.messages.create(**api_options)),
                timeout=180.0  # 120 second timeout per API call
            )
            
            # Track token usage
            total_input_tokens += response.usage.input_tokens
            total_output_tokens += response.usage.output_tokens
            
            print(f"📡 API response received. Stop reason: {response.stop_reason}")
            print(f"📊 Tokens this call - Input: {response.usage.input_tokens}, Output: {response.usage.output_tokens}")
        except asyncio.TimeoutError:
            print(f"⏰ API call timed out after 180 seconds on iteration {iteration}")
            add_progress(f"⏰ API call timed out on step {iteration}")
            return {
                "reply": f"API call timed out on iteration {iteration}. The request may be too complex. Try breaking it into smaller steps.",
                "usage": {
                    "input_tokens": total_input_tokens,
                    "output_tokens": total_output_tokens,
                    "total_tokens": total_input_tokens + total_output_tokens,
                    "tool_calls": total_tool_calls
                },
                "progress": progress_updates
            }
        except Exception as e:
            print(f"❌ API Error: {e}")
            add_progress(f"❌ Error: {str(e)[:50]}")
            # Return error to frontend instead of crashing
            return {
                "reply": f"API Error: {str(e)}",
                "usage": {
                    "input_tokens": total_input_tokens,
                    "output_tokens": total_output_tokens,
                    "total_tokens": total_input_tokens + total_output_tokens,
                    "tool_calls": total_tool_calls
                },
                "progress": progress_updates
            }
        
        # Get ALL tool_use blocks from the response
        tool_use_blocks = [block for block in response.content if block.type == "tool_use"]
        
        print(f"🔧 Found {len(tool_use_blocks)} tool_use block(s)")
        
        # If no tool use, we're done - return the text response
        if not tool_use_blocks:
            final_text = next(
                (block.text for block in response.content if block.type == "text"), 
                None
            )
            print(f"✅ Final response (no tools): {final_text[:100] if final_text else 'None'}...")
            print(f"📊 TOTAL - Input: {total_input_tokens}, Output: {total_output_tokens}, Total: {total_input_tokens + total_output_tokens}, Tool Calls: {total_tool_calls}")
            add_progress(f"✅ Complete! ({total_tool_calls} tool calls)")
            return {
                "reply": final_text or "Task completed.",
                "usage": {
                    "input_tokens": total_input_tokens,
                    "output_tokens": total_output_tokens,
                    "total_tokens": total_input_tokens + total_output_tokens,
                    "tool_calls": total_tool_calls
                },
                "progress": progress_updates
            }
        
        # CRITICAL: Serialize the ENTIRE assistant response first
        # This includes both text AND all tool_use blocks
        assistant_content = []
        for block in response.content:
            if block.type == "text":
                assistant_content.append({"type": "text", "text": block.text})
            elif block.type == "tool_use":
                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": dict(block.input)
                })
        
        # Add the assistant's response to messages
        llm_messages.append({"role": "assistant", "content": assistant_content})
        
        # CRITICAL: Execute ALL tools and create ALL tool_results in ONE user message
        tool_results = []
        for tool_use_block in tool_use_blocks:
            tool_name = tool_use_block.name
            tool_input = dict(tool_use_block.input)
            tool_id = tool_use_block.id
            
            # Progress update for user
            add_progress(f"Executing: {tool_name}")
            
            # Execute the tool
            result = await execute_tool_call(tool_name, tool_input)
            
            # Summarize large results to reduce token usage
            summarized_result = summarize_tool_result(str(result))
            
            # Track tool calls
            total_tool_calls += 1
            
            # Add to results list
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_id,
                "content": summarized_result
            })
        
        # Add ALL tool results in a SINGLE user message
        llm_messages.append({
            "role": "user",
            "content": tool_results
        })
        
        # Track for model selection
        last_tool_count = len(tool_use_blocks)
        
        print(f"✅ Added {len(tool_use_blocks)} tool_use(s) and {len(tool_results)} tool_result(s) to messages")
        
        # If stop_reason is "end_turn", Claude might have text to return
        if response.stop_reason == "end_turn":
            final_text = next(
                (block.text for block in response.content if block.type == "text"), 
                None
            )
            if final_text:
                print(f"📊 TOTAL - Input: {total_input_tokens}, Output: {total_output_tokens}, Total: {total_input_tokens + total_output_tokens}, Tool Calls: {total_tool_calls}")
                add_progress(f"✅ Complete! ({total_tool_calls} tool calls)")
                return {
                    "reply": final_text,
                    "usage": {
                        "input_tokens": total_input_tokens,
                        "output_tokens": total_output_tokens,
                        "total_tokens": total_input_tokens + total_output_tokens,
                        "tool_calls": total_tool_calls
                    },
                    "progress": progress_updates
                }
    
    # Safety: max iterations reached
    print(f"📊 TOTAL - Input: {total_input_tokens}, Output: {total_output_tokens}, Total: {total_input_tokens + total_output_tokens}, Tool Calls: {total_tool_calls}")
    add_progress(f"⚠️ Reached maximum iterations ({max_iterations})")
    return {
        "reply": "Maximum tool iterations (10) reached. Please try a simpler request.",
        "usage": {
            "input_tokens": total_input_tokens,
            "output_tokens": total_output_tokens,
            "total_tokens": total_input_tokens + total_output_tokens,
            "tool_calls": total_tool_calls
        },
        "progress": progress_updates
    }


if __name__ == "__main__":
    import uvicorn
    print("🚀 Revit Agent Server Running on Port 8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)