# Unified Workflow Guide

This guide explains how all RevitMCP components integrate into the unified workflow.

## Architecture Overview

```
User Query → RevitMCP Workflow → Response
                 ↓
    ┌────────────┼────────────┐
    ↓            ↓            ↓
Template    Transparent    Multi-Provider
Matching    Orchestration  LLM
(Hybrid)    (Reasoning)    (HF→LM→Cloud)
    ↓            ↓            ↓
    └────────────┴────────────┘
                 ↓
         MCP Tool Execution
                 ↓
            Revit API
```

## Components Integration

### 1. Hybrid Template Matching

**What it does:** Combines semantic similarity (60%) + keyword matching (25%) + parameter extraction (15%)

**Integration:** Templates are automatically synced to the hybrid matcher on startup

```python
# User: "design a workspace"
# Matches to "office_create" template via:
# - Semantic: "workspace" ≈ "office" (0.78 similarity)
# - Keyword: "design" matches trigger
# - Combined score: 0.87 (high confidence)
```

### 2. Transparent Orchestration

**What it does:** Model explains reasoning at each step, can generate tools

**Integration:** Wraps the base orchestrator to add transparency

```python
# Step 1: Understanding
#   "User wants to create a building workspace"
#
# Step 2: Planning
#   "Need to: 1) Create walls 2) Add rooms 3) Place furniture"
#
# Step 3: Tool Generation (if needed)
#   "No volume calculator exists, creating one..."
#
# Step 4: Execution
#   "Using create_wall because..."
#
# Step 5: Reflection
#   "This approach worked well. Alternative: use template directly"
```

### 3. Multi-Provider LLM

**What it does:** HF (primary) → LM Studio (fallback) → Claude/Gemini (fallback)

**Integration:** Automatic failover with health checks

```python
# 1. Try Hugging Face Qwen2.5-72B
#    ↓ (if fails)
# 2. Try local LM Studio
#    ↓ (if fails)
# 3. Try Claude API
```

## Workflow Modes

### Fast Mode
```python
POST /workflow/process
{
    "query": "build a house",
    "mode": "fast"
}
```
- Keyword-only template matching
- Single LLM call
- No transparency
- **Best for:** Simple, well-understood queries

### Standard Mode (Recommended)
```python
POST /workflow/process
{
    "query": "build a house",
    "mode": "standard"
}
```
- Hybrid template matching
- Model reasoning
- Self-reflection
- **Best for:** Most queries

### Full Mode
```python
POST /workflow/process
{
    "query": "build a house",
    "mode": "full"
}
```
- Everything in standard
- Dynamic tool generation
- Complete reasoning chain
- **Best for:** Complex novel queries, debugging

### Debug Mode
```python
POST /workflow/process
{
    "query": "build a house",
    "mode": "debug"
}
```
- Everything in full
- Maximum logging
- Alternative approaches shown
- **Best for:** Development, troubleshooting

## API Endpoints

### Main Processing
```python
POST /workflow/process
{
    "query": "Create a 40x30 house",
    "mode": "standard",
    "context": {"project_type": "residential"},
    "revit_state": {"current_level": "Level 1"}
}

Response:
{
    "success": true,
    "message": "I'll create a 40x30 house...",
    "matched_template": {
        "id": "house_shell",
        "confidence": "high",
        "score": 0.92
    },
    "details": {
        "thoughts": 4,
        "provider": "huggingface"
    }
}
```

### Full Transparency
```python
POST /workflow/transparent
{
    "query": "Calculate foundation concrete",
    "generate_tools": true,
    "enable_reflection": true
}

Response:
{
    "success": true,
    "response": "I'll calculate the concrete...",
    "thought_process": [...],
    "generated_tools": [...],
    "self_reflection": "..."
}
```

### Streaming (for UI)
```python
GET /workflow/stream?query=create%20house&mode=standard

# Returns SSE stream:
data: {"type": "status", "message": "Initializing..."}
data: {"type": "template_matched", "template": "house_shell"}
data: {"type": "thought", "step": "understanding", "content": "..."}
data: {"type": "complete", "result": {...}}
```

## Usage Examples

### From Revit C# Add-in
```csharp
public async Task<string> SendQuery(string query)
{
    var request = new
    {
        query = query,
        mode = "standard",
        revit_state = new
        {
            current_level = GetCurrentLevel(),
            selected_elements = GetSelectedElements()
        }
    };
    
    var response = await httpClient.PostAsJsonAsync(
        "http://localhost:8001/workflow/process", 
        request
    );
    
    var result = await response.Content.ReadFromJsonAsync<WorkflowResponse>();
    return result.message;
}
```

### From Python Client
```python
import requests

response = requests.post("http://localhost:8001/workflow/process", json={
    "query": "Create a 40x30 house",
    "mode": "full"
})

result = response.json()
print(result["message"])

# Show reasoning
if result.get("transparency"):
    for thought in result["transparency"]["thought_process"]:
        print(f"[{thought['step_type']}] {thought['thought']}")
```

### Direct Python Usage
```python
from unified_workflow import get_workflow, WorkflowMode

workflow = await get_workflow()

result = await workflow.process_query(
    query="Create a house",
    mode=WorkflowMode.FULL,
    revit_state={"current_level": "Level 1"}
)

print(result.response)
print(f"Provider: {result.provider}")
print(f"Thoughts: {len(result.thought_process)}")
```

## Component Status

Check which components are available:
```python
GET /workflow/status

Response:
{
    "available": true,
    "initialized": true,
    "components": {
        "orchestrator": true,
        "transparent": true,
        "hybrid_matcher": true,
        "tool_generator": true
    },
    "templates": 47,
    "modes": ["fast", "standard", "full", "debug"]
}
```

## Error Handling

The workflow handles failures gracefully:

```python
# If HF fails, falls back to LM Studio
# If template matching fails, uses LLM directly
# If tool generation fails, returns error with reasoning

Response on failure:
{
    "success": false,
    "error": "Tool generation failed",
    "fallback_response": "I can help with basic house creation...",
    "provider": "lmstudio"  # Fallback provider used
}
```

## Performance Metrics

| Mode | API Calls | Avg Time | Use Case |
|------|-----------|----------|----------|
| Fast | 1 | 500ms | Simple queries |
| Standard | 4 | 2s | Most queries |
| Full | 8+ | 5s | Complex queries |

## Configuration

### Environment Variables
```bash
# LLM Providers
HF_TOKEN=your_huggingface_token
ANTHROPIC_API_KEY=your_claude_key
GOOGLE_API_KEY=your_gemini_key

# Workflow
REVITMCP_WORKFLOW_MODE=standard  # default mode
REVITMCP_ENABLE_TRANSPARENCY=true
```

### Config File
```json
{
    "llm_provider": "huggingface",
    "huggingface": {
        "model": "Qwen/Qwen2.5-72B-Instruct"
    },
    "workflow": {
        "default_mode": "standard",
        "enable_tool_generation": true,
        "max_generated_tools": 5
    }
}
```

## Debugging

### Enable Debug Logging
```python
import logging
logging.getLogger("revitmcp.unified").setLevel(logging.DEBUG)
```

### View Thought Process
```python
result = await workflow.process_query(query, mode=WorkflowMode.DEBUG)

for thought in result.thought_process:
    print(f"[{thought.step_type}] Confidence: {thought.confidence}")
    print(f"  Thought: {thought.thought}")
    print(f"  Evidence: {thought.evidence}")
```

### Check Tool Generation
```python
for tool in result.generated_tools:
    print(f"Tool: {tool.name}")
    print(f"Validated: {tool.validated}")
    print(f"Code:\n{tool.code}")
    print(f"Usage: {tool.usage_count}, Success: {tool.success_rate}")
```

## Migration from Legacy

Old code:
```python
from client_orchestrator import AdaptiveOrchestrator
orch = AdaptiveOrchestrator()
result = await orch.execute("create house")
```

New code:
```python
from unified_workflow import get_workflow
workflow = await get_workflow()
result = await workflow.process_query("create house")
```

Or use the API:
```python
# Old
POST /chat
{"message": "create house"}

# New
POST /workflow/process
{"query": "create house", "mode": "standard"}
```

Both work - the old endpoint is maintained for backwards compatibility.
