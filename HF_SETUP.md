# Hugging Face Integration Setup for RevitMCP

This guide explains how to set up and use Hugging Face models with RevitMCP, alongside LM Studio and cloud providers.

## Overview

The new adaptive orchestrator provides:
- **Primary**: Hugging Face Inference API (fast, reliable, no local GPU needed)
- **Fallback 1**: LM Studio (local models, privacy)
- **Fallback 2**: Claude/Gemini (cloud providers)

## Quick Start

### 1. Get Hugging Face Token

1. Create an account at [huggingface.co](https://huggingface.co)
2. Go to Settings → Access Tokens
3. Create a new token with "Inference" permissions
4. Copy the token

### 2. Configure RevitMCP

Set environment variable:
```powershell
# Windows PowerShell
$env:HF_TOKEN = "hf_your_token_here"

# Or set permanently
[Environment]::SetEnvironmentVariable("HF_TOKEN", "hf_your_token_here", "User")
```

Or edit `%APPDATA%\RevitMCP\llm_config.json`:
```json
{
    "llm_provider": "huggingface",
    "huggingface": {
        "api_key_env": "HF_TOKEN",
        "model": "Qwen/Qwen2.5-72B-Instruct",
        "provider": "nebius",
        "fallback_models": [
            "Qwen/Qwen3-30B-A3B",
            "mistralai/Mistral-Small-3.1-24B-Instruct-2503"
        ]
    },
    "lmstudio": {
        "base_url": "http://localhost:1234/v1",
        "model": "qwen2.5-7b-instruct"
    },
    "claude": {
        "api_key_env": "ANTHROPIC_API_KEY"
    },
    "gemini": {
        "api_key_env": "GOOGLE_API_KEY"
    }
}
```

### 3. Install Dependencies

```powershell
cd server
pip install -r requirements.txt
```

### 4. Start Server

```powershell
python server.py
```

## Recommended Models

### Best for Tool Calling (MCP)

| Model | Provider | VRAM | Best For |
|-------|----------|------|----------|
| **Qwen3-30B-A3B** | nebius/together | N/A (API) | 🏆 Best tool calling, MoE efficiency |
| **Qwen2.5-72B-Instruct** | nebius | N/A (API) | High accuracy, complex workflows |
| **Mistral-Small-3.1-24B** | fireworks | N/A (API) | Optimized for function calling |
| **Llama-4-Scout** | together | N/A (API) | Long context (10M tokens) |

### Configuration Examples

**For Tool Calling Excellence:**
```json
{
    "model": "Qwen/Qwen3-30B-A3B",
    "provider": "nebius"
}
```

**For Long Context (Large Models):**
```json
{
    "model": "meta-llama/Llama-4-Scout-17B-16E-Instruct",
    "provider": "together"
}
```

**For Speed:**
```json
{
    "model": "Qwen/Qwen2.5-32B-Instruct",
    "provider": "nebius"
}
```

## Provider Options

### Nebius (Recommended)
- Fast inference
- Good pricing
- Supports most models

### Fireworks
- Optimized for Mistral
- Fast token generation

### Together
- Wide model selection
- Good for Llama models

### HF Inference API (Free Tier)
```json
{
    "model": "Qwen/Qwen2.5-72B-Instruct",
    "provider": null  # Uses HF's free inference API
}
```
Rate limited but good for testing.

## Fallback Behavior

The orchestrator automatically falls back if a provider fails:

1. **Primary**: Hugging Face Inference API
2. **Fallback 1**: LM Studio (if running locally)
3. **Fallback 2**: Claude (if ANTHROPIC_API_KEY set)
4. **Fallback 3**: Gemini (if GOOGLE_API_KEY set)

To disable fallback, set in config:
```json
{
    "disable_fallback": true
}
```

## Using with LM Studio

LM Studio is automatically used as fallback. To use it as primary:

```json
{
    "llm_provider": "lmstudio"
}
```

Start LM Studio with a model that supports tool calling:
- Qwen2.5 series
- Llama 3.1+ series
- Mistral 7B/8x7B

## Testing

Test the integration:
```powershell
cd server
python -c "
import asyncio
from adaptive_orchestrator import process_natural_language

async def test():
    result = await process_natural_language('create a 20x30 room')
    print(result)

asyncio.run(test())
"
```

## Troubleshooting

### "HF_TOKEN not set"
Set the environment variable or add to config:
```json
{
    "huggingface": {
        "api_key": "hf_your_token_here"
    }
}
```

### "Model not available"
Try a different model or provider:
```json
{
    "model": "Qwen/Qwen2.5-14B-Instruct",
    "provider": "fireworks"
}
```

### "No provider available"
Check health:
```powershell
python -c "
import asyncio
from adaptive_orchestrator import get_adaptive_orchestrator

async def check():
    orch = get_adaptive_orchestrator()
    status = await orch.health_check()
    print(json.dumps(status, indent=2))

asyncio.run(check())
"
```

### Tool calling not working
Ensure you're using a model that supports function calling:
- Qwen2.5/3 series ✓
- Mistral 3.1+ ✓
- Llama 3.1+ ✓
- Older models may not support tools

## Migration from Legacy Orchestrator

The new orchestrator is backwards compatible. Existing code works unchanged.

To use new features:
```python
# Old way (still works)
from client_orchestrator import AdaptiveOrchestrator
orch = AdaptiveOrchestrator()
result = await orch.execute("create a wall")

# New way (with tool calling)
from adaptive_orchestrator import process_natural_language
result = await process_natural_language(
    "create a 40x30 house",
    context={"project_info": "Residential"}
)
```

## Advanced: Custom Tool Registration

```python
from adaptive_orchestrator import get_adaptive_orchestrator

orch = get_adaptive_orchestrator()

# Register custom tools
my_tools = [
    {
        "type": "function",
        "function": {
            "name": "custom_tool",
            "description": "My custom tool",
            "parameters": {...}
        }
    }
]

orch.unified_orchestrator.register_tools(my_tools)
```

## Pricing

Hugging Face Inference API:
- Free tier: Limited requests
- Pro: $9/month, higher limits
- Enterprise: Custom

Serverless Inference (per token):
- Varies by model and provider
- Typically cheaper than OpenAI/Claude
- Pay-per-use, no idle costs

## Next Steps

- Try different models to find best fit
- Configure fallbacks for production
- Use local LM Studio for sensitive data
- Monitor usage in HF dashboard
