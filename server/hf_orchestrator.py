"""
Hugging Face Orchestrator for Revit MCP
Provides native MCP tool calling with Hugging Face models via Inference API
With automatic fallback to LM Studio and cloud providers

Supported models:
- Qwen3-30B-A3B (recommended for tool calling)
- Qwen2.5-72B-Instruct
- Mistral-Small-3.1-24B-Instruct
- Llama-4-Scout/Maverick
"""

import os
import json
import logging
import asyncio
import requests
from typing import List, Dict, Any, Optional, AsyncGenerator
from dataclasses import dataclass
from enum import Enum
from abc import ABC, abstractmethod

try:
    from huggingface_hub import InferenceClient, AsyncInferenceClient
    from huggingface_hub.errors import InferenceError
    HF_AVAILABLE = True
except ImportError:
    HF_AVAILABLE = False
    logging.warning("huggingface_hub not installed. HF orchestrator unavailable.")

from config import LM_STUDIO_URL, SERVER_URL, REVIT_DIRECT_URL

logger = logging.getLogger("revitmcp.hf_orchestrator")


class ProviderType(Enum):
    """Available LLM providers"""
    HUGGINGFACE = "huggingface"
    LM_STUDIO = "lmstudio"
    CLAUDE = "claude"
    GEMINI = "gemini"
    OPENAI = "openai"


@dataclass
class ToolCall:
    """Represents a tool call from the model"""
    id: str
    name: str
    arguments: Dict[str, Any]


@dataclass
class ModelResponse:
    """Unified response from any provider"""
    content: Optional[str]
    tool_calls: List[ToolCall]
    provider: ProviderType
    model: str
    usage: Optional[Dict] = None


class BaseLLMProvider(ABC):
    """Abstract base for LLM providers"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.name = "base"
    
    @abstractmethod
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.4,
        max_tokens: int = 4096
    ) -> ModelResponse:
        """Generate completion with optional tool calling"""
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """Check if provider is available"""
        pass


class HuggingFaceProvider(BaseLLMProvider):
    """Hugging Face Inference API provider with native tool calling"""
    
    # Recommended models for tool calling
    RECOMMENDED_MODELS = {
        "qwen3-30b-a3b": "Qwen/Qwen3-30B-A3B",
        "qwen2.5-72b": "Qwen/Qwen2.5-72B-Instruct",
        "qwen2.5-32b": "Qwen/Qwen2.5-32B-Instruct",
        "qwen2.5-14b": "Qwen/Qwen2.5-14B-Instruct",
        "qwen2.5-7b": "Qwen/Qwen2.5-7B-Instruct",
        "mistral-small-3.1": "mistralai/Mistral-Small-3.1-24B-Instruct-2503",
        "mistral-7b": "mistralai/Mistral-7B-Instruct-v0.3",
        "llama-4-scout": "meta-llama/Llama-4-Scout-17B-16E-Instruct",
        "llama-4-maverick": "meta-llama/Llama-4-Maverick-17B-128E-Instruct",
    }
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.name = "huggingface"
        self.api_key = os.environ.get("HF_TOKEN") or config.get("api_key")
        self.provider = config.get("provider", "nebius")  # nebius, fireworks, together, etc.
        self.model = config.get("model", "Qwen/Qwen2.5-72B-Instruct")
        
        if HF_AVAILABLE and self.api_key:
            self.client = InferenceClient(
                provider=self.provider,
                model=self.model,
                token=self.api_key
            )
            self.async_client = AsyncInferenceClient(
                provider=self.provider,
                model=self.model,
                token=self.api_key
            )
        else:
            self.client = None
            self.async_client = None
    
    async def health_check(self) -> bool:
        """Check HF API availability"""
        if not HF_AVAILABLE or not self.client:
            return False
        try:
            # Try a simple completion
            response = self.client.chat_completion(
                messages=[{"role": "user", "content": "Hi"}],
                max_tokens=5
            )
            return True
        except Exception as e:
            logger.warning(f"HF health check failed: {e}")
            return False
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.4,
        max_tokens: int = 4096
    ) -> ModelResponse:
        """Generate completion with native tool calling"""
        
        if not HF_AVAILABLE or not self.async_client:
            raise RuntimeError("Hugging Face client not available")
        
        try:
            response = await self.async_client.chat_completion(
                messages=messages,
                tools=tools,
                tool_choice="auto" if tools else None,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            message = response.choices[0].message
            
            # Extract tool calls
            tool_calls = []
            if hasattr(message, 'tool_calls') and message.tool_calls:
                for tc in message.tool_calls:
                    tool_calls.append(ToolCall(
                        id=tc.id,
                        name=tc.function.name,
                        arguments=json.loads(tc.function.arguments)
                    ))
            
            return ModelResponse(
                content=message.content,
                tool_calls=tool_calls,
                provider=ProviderType.HUGGINGFACE,
                model=self.model,
                usage=response.usage if hasattr(response, 'usage') else None
            )
            
        except InferenceError as e:
            logger.error(f"HF Inference error: {e}")
            raise
        except Exception as e:
            logger.error(f"HF API error: {e}")
            raise
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get info about the current model"""
        return {
            "provider": self.name,
            "model": self.model,
            "hf_provider": self.provider,
            "recommended": self.model in self.RECOMMENDED_MODELS.values()
        }


class LMStudioProvider(BaseLLMProvider):
    """Local LM Studio provider"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.name = "lmstudio"
        self.base_url = config.get("base_url", LM_STUDIO_URL)
        self.model = config.get("model", "local-model")
    
    async def health_check(self) -> bool:
        """Check if LM Studio is running"""
        try:
            response = requests.get(
                f"{self.base_url}/models",
                timeout=5
            )
            return response.status_code == 200
        except Exception as e:
            logger.warning(f"LM Studio health check failed: {e}")
            return False
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.4,
        max_tokens: int = 4096
    ) -> ModelResponse:
        """Generate completion via LM Studio"""
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }
        
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        
        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                timeout=300
            )
            response.raise_for_status()
            data = response.json()
            
            message = data['choices'][0]['message']
            
            # Extract tool calls
            tool_calls = []
            if 'tool_calls' in message and message['tool_calls']:
                for tc in message['tool_calls']:
                    tool_calls.append(ToolCall(
                        id=tc['id'],
                        name=tc['function']['name'],
                        arguments=json.loads(tc['function']['arguments'])
                    ))
            
            # Strip think tags if present
            content = message.get('content', '')
            if content:
                import re
                content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()
            
            return ModelResponse(
                content=content,
                tool_calls=tool_calls,
                provider=ProviderType.LM_STUDIO,
                model=self.model
            )
            
        except Exception as e:
            logger.error(f"LM Studio API error: {e}")
            raise


class ClaudeProvider(BaseLLMProvider):
    """Anthropic Claude provider"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.name = "claude"
        self.api_key = os.environ.get(config.get("api_key_env", "ANTHROPIC_API_KEY"))
        self.model = config.get("model", "claude-3-5-sonnet-20241022")
    
    async def health_check(self) -> bool:
        return bool(self.api_key)
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.4,
        max_tokens: int = 4096
    ) -> ModelResponse:
        """Generate completion via Claude API"""
        
        if not self.api_key:
            raise RuntimeError("Claude API key not configured")
        
        try:
            import anthropic
            client = anthropic.AsyncAnthropic(api_key=self.api_key)
            
            # Convert messages to Claude format
            claude_messages = []
            for m in messages:
                if m["role"] == "system":
                    continue  # System is separate param
                claude_messages.append({
                    "role": m["role"],
                    "content": m["content"]
                })
            
            system_msg = next((m["content"] for m in messages if m["role"] == "system"), None)
            
            # Convert tools to Claude format
            claude_tools = None
            if tools:
                claude_tools = []
                for t in tools:
                    claude_tools.append({
                        "name": t["function"]["name"],
                        "description": t["function"]["description"],
                        "input_schema": t["function"]["parameters"]
                    })
            
            kwargs = {
                "model": self.model,
                "messages": claude_messages,
                "max_tokens": max_tokens,
                "temperature": temperature
            }
            if system_msg:
                kwargs["system"] = system_msg
            if claude_tools:
                kwargs["tools"] = claude_tools
            
            response = await client.messages.create(**kwargs)
            
            # Extract content and tool calls
            content = None
            tool_calls = []
            
            for block in response.content:
                if block.type == "text":
                    content = block.text
                elif block.type == "tool_use":
                    tool_calls.append(ToolCall(
                        id=block.id,
                        name=block.name,
                        arguments=block.input
                    ))
            
            return ModelResponse(
                content=content,
                tool_calls=tool_calls,
                provider=ProviderType.CLAUDE,
                model=self.model,
                usage={
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens
                }
            )
            
        except Exception as e:
            logger.error(f"Claude API error: {e}")
            raise


class GeminiProvider(BaseLLMProvider):
    """Google Gemini provider"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.name = "gemini"
        self.api_key = os.environ.get(config.get("api_key_env", "GOOGLE_API_KEY"))
        self.model = config.get("model", "gemini-2.0-flash-exp")
    
    async def health_check(self) -> bool:
        return bool(self.api_key)
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.4,
        max_tokens: int = 4096
    ) -> ModelResponse:
        """Generate completion via Gemini API"""
        
        if not self.api_key:
            raise RuntimeError("Gemini API key not configured")
        
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            
            model = genai.GenerativeModel(self.model)
            
            # Convert messages to Gemini format
            # Gemini uses a different format - last message is the prompt
            last_message = messages[-1]["content"] if messages else ""
            
            # Convert tools to Gemini format
            if tools:
                gemini_tools = []
                for t in tools:
                    gemini_tools.append({
                        "function_declarations": [{
                            "name": t["function"]["name"],
                            "description": t["function"]["description"],
                            "parameters": t["function"]["parameters"]
                        }]
                    })
                model = genai.GenerativeModel(
                    self.model,
                    tools=gemini_tools
                )
            
            response = model.generate_content(
                last_message,
                generation_config={
                    "temperature": temperature,
                    "max_output_tokens": max_tokens
                }
            )
            
            # Extract tool calls if present
            tool_calls = []
            content = None
            
            if hasattr(response, 'candidates') and response.candidates:
                candidate = response.candidates[0]
                if hasattr(candidate, 'content'):
                    for part in candidate.content.parts:
                        if hasattr(part, 'text'):
                            content = part.text
                        elif hasattr(part, 'function_call'):
                            fc = part.function_call
                            tool_calls.append(ToolCall(
                                id=fc.name,
                                name=fc.name,
                                arguments=dict(fc.args)
                            ))
            
            if not content and hasattr(response, 'text'):
                content = response.text
            
            return ModelResponse(
                content=content,
                tool_calls=tool_calls,
                provider=ProviderType.GEMINI,
                model=self.model
            )
            
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise


class UnifiedOrchestrator:
    """
    Unified orchestrator that manages multiple LLM providers
    Priority: HuggingFace -> LM Studio -> Cloud Providers
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.providers: Dict[ProviderType, BaseLLMProvider] = {}
        self.active_provider: Optional[ProviderType] = None
        self.tool_registry: List[Dict] = []
        
        # Initialize providers
        self._init_providers()
        
        # Discover available provider
        self._discover_provider()
    
    def _init_providers(self):
        """Initialize all configured providers"""
        
        # HuggingFace
        if "huggingface" in self.config:
            self.providers[ProviderType.HUGGINGFACE] = HuggingFaceProvider(
                self.config["huggingface"]
            )
        
        # LM Studio
        if "lmstudio" in self.config:
            self.providers[ProviderType.LM_STUDIO] = LMStudioProvider(
                self.config["lmstudio"]
            )
        
        # Claude
        if "claude" in self.config:
            self.providers[ProviderType.CLAUDE] = ClaudeProvider(
                self.config["claude"]
            )
        
        # Gemini
        if "gemini" in self.config:
            self.providers[ProviderType.GEMINI] = GeminiProvider(
                self.config["gemini"]
            )
    
    async def _discover_provider(self):
        """Discover and set the best available provider"""
        
        # Priority order
        priority = [
            ProviderType.HUGGINGFACE,
            ProviderType.LM_STUDIO,
            ProviderType.CLAUDE,
            ProviderType.GEMINI
        ]
        
        # Check user preference
        preferred = self.config.get("llm_provider", "huggingface")
        provider_map = {
            "huggingface": ProviderType.HUGGINGFACE,
            "lmstudio": ProviderType.LM_STUDIO,
            "claude": ProviderType.CLAUDE,
            "gemini": ProviderType.GEMINI
        }
        
        if preferred in provider_map:
            # Move preferred to front
            pref_type = provider_map[preferred]
            if pref_type in priority:
                priority.remove(pref_type)
            priority.insert(0, pref_type)
        
        # Check availability
        for provider_type in priority:
            if provider_type in self.providers:
                provider = self.providers[provider_type]
                try:
                    if await provider.health_check():
                        self.active_provider = provider_type
                        logger.info(f"Active provider: {provider.name}")
                        return
                except Exception as e:
                    logger.warning(f"Provider {provider.name} health check failed: {e}")
        
        logger.error("No LLM provider available!")
    
    def register_tools(self, tools: List[Dict]):
        """Register MCP tools for function calling"""
        self.tool_registry = tools
        logger.info(f"Registered {len(tools)} tools")
    
    async def execute_with_tools(
        self,
        messages: List[Dict[str, str]],
        max_iterations: int = 10,
        temperature: float = 0.4
    ) -> Dict[str, Any]:
        """
        Execute conversation with tool calling loop
        
        Args:
            messages: Conversation history
            max_iterations: Maximum tool call iterations
            temperature: Sampling temperature
        
        Returns:
            Final response with execution results
        """
        
        if not self.active_provider:
            await self._discover_provider()
        
        if not self.active_provider:
            return {
                "error": "No LLM provider available",
                "content": "Please configure an LLM provider (HF_TOKEN, LM Studio, or cloud API keys)"
            }
        
        provider = self.providers[self.active_provider]
        iteration = 0
        tool_results = []
        
        while iteration < max_iterations:
            iteration += 1
            
            try:
                # Get completion from provider
                response = await provider.chat_completion(
                    messages=messages,
                    tools=self.tool_registry if self.tool_registry else None,
                    temperature=temperature
                )
                
                # If no tool calls, we're done
                if not response.tool_calls:
                    return {
                        "content": response.content,
                        "provider": response.provider.value,
                        "model": response.model,
                        "iterations": iteration,
                        "tool_results": tool_results
                    }
                
                # Execute tool calls
                for tool_call in response.tool_calls:
                    result = await self._execute_tool(tool_call)
                    tool_results.append({
                        "tool": tool_call.name,
                        "arguments": tool_call.arguments,
                        "result": result
                    })
                    
                    # Add tool result to messages
                    messages.append({
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": tool_call.id,
                            "type": "function",
                            "function": {
                                "name": tool_call.name,
                                "arguments": json.dumps(tool_call.arguments)
                            }
                        }]
                    })
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result)
                    })
                
            except Exception as e:
                logger.error(f"Execution error: {e}")
                
                # Try fallback provider
                if await self._try_fallback():
                    continue
                
                return {
                    "error": str(e),
                    "content": f"Error during execution: {e}",
                    "provider": self.active_provider.value if self.active_provider else None
                }
        
        return {
            "content": "Maximum iterations reached",
            "provider": self.active_provider.value,
            "iterations": iteration,
            "tool_results": tool_results
        }
    
    async def _execute_tool(self, tool_call: ToolCall) -> Any:
        """Execute a tool call against the Revit MCP server"""
        
        try:
            # Call the Revit MCP server
            response = requests.post(
                f"{REVIT_DIRECT_URL}/tools/{tool_call.name}",
                json=tool_call.arguments,
                timeout=60
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Tool execution error: {e}")
            return {"error": str(e)}
    
    async def _try_fallback(self) -> bool:
        """Try to switch to fallback provider"""
        
        # Get current provider index
        priority = [
            ProviderType.HUGGINGFACE,
            ProviderType.LM_STUDIO,
            ProviderType.CLAUDE,
            ProviderType.GEMINI
        ]
        
        if self.active_provider not in priority:
            return False
        
        current_idx = priority.index(self.active_provider)
        
        # Try next providers
        for provider_type in priority[current_idx + 1:]:
            if provider_type in self.providers:
                provider = self.providers[provider_type]
                try:
                    if await provider.health_check():
                        logger.warning(f"Falling back to {provider.name}")
                        self.active_provider = provider_type
                        return True
                except:
                    pass
        
        return False
    
    def get_status(self) -> Dict[str, Any]:
        """Get orchestrator status"""
        return {
            "active_provider": self.active_provider.value if self.active_provider else None,
            "available_providers": [p.value for p in self.providers.keys()],
            "registered_tools": len(self.tool_registry),
            "hf_available": HF_AVAILABLE
        }


# Global orchestrator instance
_orchestrator: Optional[UnifiedOrchestrator] = None


def get_orchestrator(config: Optional[Dict] = None) -> UnifiedOrchestrator:
    """Get or create the global orchestrator instance"""
    global _orchestrator
    if _orchestrator is None:
        if config is None:
            from config import load_config
            config = load_config()
        _orchestrator = UnifiedOrchestrator(config)
    return _orchestrator


async def generate_revit_plan(
    user_query: str,
    system_prompt: Optional[str] = None,
    available_tools: Optional[List[Dict]] = None
) -> Dict[str, Any]:
    """
    Generate a Revit execution plan using the best available provider
    
    Args:
        user_query: Natural language query
        system_prompt: Optional system prompt
        available_tools: List of available Revit tools
    
    Returns:
        Execution plan and results
    """
    orchestrator = get_orchestrator()
    
    if available_tools:
        orchestrator.register_tools(available_tools)
    
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_query})
    
    return await orchestrator.execute_with_tools(messages)


# Backwards compatibility
async def generate_plan_with_fallback(
    user_query: str,
    system_prompt: str,
    available_tools: Optional[List[Dict]] = None
) -> str:
    """Legacy compatibility function"""
    result = await generate_revit_plan(user_query, system_prompt, available_tools)
    
    if "content" in result:
        return result["content"]
    elif "error" in result:
        return f"Error: {result['error']}"
    else:
        return json.dumps(result, indent=2)
