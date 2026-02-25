"""
Adaptive Orchestrator for Revit MCP
Integrates Hugging Face, LM Studio, and Cloud providers with existing workflow

This module bridges the new unified orchestrator with the existing client_orchestrator.py
providing seamless multi-provider support.
"""

import json
import logging
import asyncio
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

# Import the new unified orchestrator
try:
    from hf_orchestrator import (
        UnifiedOrchestrator, 
        get_orchestrator,
        generate_revit_plan,
        ProviderType
    )
    HF_ORCHESTRATOR_AVAILABLE = True
except ImportError as e:
    HF_ORCHESTRATOR_AVAILABLE = False
    logging.warning(f"HF orchestrator not available: {e}")

# Import existing orchestrator for fallback
try:
    from client_orchestrator import (
        AdaptiveOrchestrator as LegacyOrchestrator,
        LMStudioClient,
        ExecutionState,
        StepResult
    )
    LEGACY_AVAILABLE = True
except ImportError as e:
    LEGACY_AVAILABLE = False
    logging.warning(f"Legacy orchestrator not available: {e}")

from config import load_config

logger = logging.getLogger("revitmcp.adaptive")


class AdaptiveOrchestratorV2:
    """
    Adaptive orchestrator that combines:
    - Hugging Face Inference API (primary)
    - LM Studio (local fallback)
    - Claude/Gemini (cloud fallback)
    - Legacy orchestrator (compatibility mode)
    """
    
    def __init__(self):
        self.config = load_config()
        self.use_hf_orchestrator = HF_ORCHESTRATOR_AVAILABLE
        self.legacy_orchestrator = None
        self.unified_orchestrator = None
        
        # Initialize
        self._init_orchestrators()
    
    def _init_orchestrators(self):
        """Initialize both orchestrator systems"""
        
        # Initialize new unified orchestrator
        if HF_ORCHESTRATOR_AVAILABLE:
            try:
                self.unified_orchestrator = get_orchestrator(self.config)
                logger.info("Unified orchestrator initialized")
            except Exception as e:
                logger.error(f"Failed to initialize unified orchestrator: {e}")
                self.use_hf_orchestrator = False
        
        # Initialize legacy orchestrator as fallback
        if LEGACY_AVAILABLE:
            try:
                self.legacy_orchestrator = LegacyOrchestrator()
                logger.info("Legacy orchestrator initialized as fallback")
            except Exception as e:
                logger.error(f"Failed to initialize legacy orchestrator: {e}")
    
    async def health_check(self) -> Dict[str, Any]:
        """Check health of all providers"""
        status = {
            "hf_orchestrator_available": HF_ORCHESTRATOR_AVAILABLE,
            "legacy_available": LEGACY_AVAILABLE,
            "providers": {}
        }
        
        if self.unified_orchestrator:
            status["providers"] = self.unified_orchestrator.get_status()
            
            # Check each provider
            for provider_type, provider in self.unified_orchestrator.providers.items():
                try:
                    is_healthy = await provider.health_check()
                    status["providers"][provider_type.value] = {
                        "healthy": is_healthy,
                        "model": provider.model if hasattr(provider, "model") else "unknown"
                    }
                except Exception as e:
                    status["providers"][provider_type.value] = {
                        "healthy": False,
                        "error": str(e)
                    }
        
        return status
    
    async def execute_with_tools(
        self,
        user_query: str,
        system_prompt: Optional[str] = None,
        available_tools: Optional[List[Dict]] = None,
        context: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Execute query with automatic provider selection and tool calling
        
        Args:
            user_query: Natural language query
            system_prompt: System instructions
            available_tools: MCP tools available
            context: Additional context
        
        Returns:
            Execution result
        """
        
        # Try unified orchestrator first (HF -> LM Studio -> Cloud)
        if self.use_hf_orchestrator and self.unified_orchestrator:
            try:
                logger.info("Using unified orchestrator (HF/LM Studio/Cloud)")
                
                # Register tools if provided
                if available_tools:
                    self.unified_orchestrator.register_tools(available_tools)
                
                # Build messages
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                
                # Add context if available
                if context:
                    ctx_msg = self._format_context(context)
                    if ctx_msg:
                        messages.append({"role": "system", "content": ctx_msg})
                
                messages.append({"role": "user", "content": user_query})
                
                # Execute with tools
                result = await self.unified_orchestrator.execute_with_tools(
                    messages=messages,
                    max_iterations=10
                )
                
                # Format response
                return {
                    "success": "error" not in result,
                    "content": result.get("content", ""),
                    "provider": result.get("provider", "unknown"),
                    "model": result.get("model", "unknown"),
                    "iterations": result.get("iterations", 0),
                    "tool_results": result.get("tool_results", []),
                    "error": result.get("error")
                }
                
            except Exception as e:
                logger.error(f"Unified orchestrator failed: {e}")
                # Fall through to legacy
        
        # Fallback to legacy orchestrator
        if self.legacy_orchestrator:
            logger.info("Falling back to legacy orchestrator")
            return await self._execute_legacy(
                user_query, system_prompt, available_tools, context
            )
        
        return {
            "success": False,
            "error": "No orchestrator available",
            "content": "Failed to process request - no LLM provider available"
        }
    
    async def _execute_legacy(
        self,
        user_query: str,
        system_prompt: Optional[str],
        available_tools: Optional[List[Dict]],
        context: Optional[Dict]
    ) -> Dict[str, Any]:
        """Execute using legacy orchestrator"""
        
        try:
            # Use legacy execute method
            result = await self.legacy_orchestrator.execute(user_query)
            
            return {
                "success": True,
                "content": str(result),
                "provider": "legacy",
                "legacy_result": result
            }
        except Exception as e:
            logger.error(f"Legacy orchestrator failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "content": f"Execution failed: {e}"
            }
    
    def _format_context(self, context: Dict) -> str:
        """Format context dictionary for system prompt"""
        parts = []
        
        if "project_info" in context:
            parts.append(f"Project: {context['project_info']}")
        
        if "active_elements" in context:
            parts.append(f"Active elements: {json.dumps(context['active_elements'])}")
        
        if "conversation_history" in context:
            parts.append(f"Previous context: {context['conversation_history']}")
        
        return "\n".join(parts) if parts else ""
    
    async def generate_plan(
        self,
        template_name: str,
        variables: Dict[str, Any],
        user_query: str
    ) -> List[Dict]:
        """
        Generate an execution plan for a template
        
        Uses the best available provider to generate a structured plan
        """
        
        # Build plan generation prompt
        system_prompt = f"""You are a Revit API expert. Generate a detailed execution plan for the template: {template_name}.

Available variables: {json.dumps(variables, indent=2)}

Generate a JSON array of steps, where each step has:
- "tool": The tool name to call
- "parameters": Tool parameters (can use variable substitution with {{variable_name}})
- "description": Human-readable description of the step
- "validate": Optional validation criteria

Respond with ONLY the JSON array, no markdown formatting."""

        result = await self.execute_with_tools(
            user_query=user_query,
            system_prompt=system_prompt,
            available_tools=None  # Plan generation doesn't need tools
        )
        
        if result.get("success"):
            try:
                # Extract JSON from response
                content = result.get("content", "")
                # Strip markdown if present
                if "```" in content:
                    content = content.split("```")[1]
                    if content.startswith("json"):
                        content = content[4:]
                
                plan = json.loads(content.strip())
                return plan if isinstance(plan, list) else []
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse plan JSON: {e}")
                return []
        
        return []
    
    def get_provider_info(self) -> Dict[str, Any]:
        """Get information about current provider"""
        
        info = {
            "active_provider": None,
            "hf_available": HF_ORCHESTRATOR_AVAILABLE,
            "legacy_available": LEGACY_AVAILABLE
        }
        
        if self.unified_orchestrator:
            info.update(self.unified_orchestrator.get_status())
        
        return info


# Template for Revit tool definitions (MCP format)
REVIT_TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "create_wall",
            "description": "Create a wall in Revit with specified parameters",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_x": {"type": "number", "description": "Start X coordinate"},
                    "start_y": {"type": "number", "description": "Start Y coordinate"},
                    "end_x": {"type": "number", "description": "End X coordinate"},
                    "end_y": {"type": "number", "description": "End Y coordinate"},
                    "wall_type": {"type": "string", "description": "Wall type name"},
                    "height": {"type": "number", "description": "Wall height in feet"},
                    "level": {"type": "string", "description": "Level name"}
                },
                "required": ["start_x", "start_y", "end_x", "end_y"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_room",
            "description": "Create a room with specified boundaries",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Room name"},
                    "x": {"type": "number", "description": "Center X coordinate"},
                    "y": {"type": "number", "description": "Center Y coordinate"},
                    "width": {"type": "number", "description": "Room width"},
                    "depth": {"type": "number", "description": "Room depth"}
                },
                "required": ["name", "x", "y", "width", "depth"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "add_dimensions",
            "description": "Add dimensions to elements in the model",
            "parameters": {
                "type": "object",
                "properties": {
                    "element_ids": {"type": "array", "items": {"type": "string"}, "description": "Element IDs to dimension"},
                    "dimension_type": {"type": "string", "enum": ["aligned", "linear", "radial"], "description": "Dimension type"}
                },
                "required": ["element_ids"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_model_info",
            "description": "Get information about the current Revit model",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_floor_plan",
            "description": "Generate a floor plan layout",
            "parameters": {
                "type": "object",
                "properties": {
                    "width": {"type": "number", "description": "Building width in feet"},
                    "depth": {"type": "number", "description": "Building depth in feet"},
                    "rooms": {"type": "array", "items": {"type": "object"}, "description": "Room configurations"}
                },
                "required": ["width", "depth"]
            }
        }
    }
]


# Global instance
_adaptive_orchestrator: Optional[AdaptiveOrchestratorV2] = None


def get_adaptive_orchestrator() -> AdaptiveOrchestratorV2:
    """Get the global adaptive orchestrator instance"""
    global _adaptive_orchestrator
    if _adaptive_orchestrator is None:
        _adaptive_orchestrator = AdaptiveOrchestratorV2()
    return _adaptive_orchestrator


async def process_natural_language(
    query: str,
    context: Optional[Dict] = None,
    use_tools: bool = True
) -> Dict[str, Any]:
    """
    Process a natural language query with automatic provider selection
    
    Args:
        query: Natural language query
        context: Optional context (project info, history, etc.)
        use_tools: Whether to enable tool calling
    
    Returns:
        Response with execution results
    """
    orchestrator = get_adaptive_orchestrator()
    
    tools = REVIT_TOOL_DEFINITIONS if use_tools else None
    
    system_prompt = """You are RevitMCP, an AI assistant for Autodesk Revit.
You help users create and modify building models using natural language.

When the user asks to create or modify elements, use the available tools.
Always confirm actions before making significant changes.
Provide helpful feedback about what was created or modified."""

    return await orchestrator.execute_with_tools(
        user_query=query,
        system_prompt=system_prompt,
        available_tools=tools,
        context=context
    )


# Backwards compatibility aliases
class AdaptiveOrchestrator(AdaptiveOrchestratorV2):
    """Alias for backwards compatibility"""
    pass


# Export for use in client_orchestrator.py
__all__ = [
    'AdaptiveOrchestratorV2',
    'AdaptiveOrchestrator',
    'get_adaptive_orchestrator',
    'process_natural_language',
    'REVIT_TOOL_DEFINITIONS',
    'HF_ORCHESTRATOR_AVAILABLE',
    'LEGACY_AVAILABLE'
]
