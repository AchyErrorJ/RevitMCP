"""
Unified RevitMCP Workflow
==========================
Integrates all components into a cohesive workflow:
- Hybrid Template Matching (semantic + keyword)
- Transparent Orchestration (reasoning + tool generation)
- Multi-Provider LLM (HF → LM Studio → Cloud)
- MCP Tool Calling
"""

import os
import json
import logging
import asyncio
from typing import Dict, Any, Optional, List, AsyncGenerator
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

# Import all our components
try:
    from adaptive_orchestrator import get_adaptive_orchestrator, AdaptiveOrchestratorV2
    from hf_orchestrator import UnifiedOrchestrator, ProviderType
    from transparent_orchestrator import (
        TransparentOrchestrator, 
        ToolGenerator,
        TransparentExecutionResult,
        ThoughtProcess,
        ReasoningStep
    )
    from hybrid_template_matcher import HybridTemplateMatcher, get_hybrid_matcher
    from templates import (
        match_all_templates, 
        get_best_match,
        TemplateMatch,
        TEMPLATE_REGISTRY
    )
    COMPONENTS_AVAILABLE = True
except ImportError as e:
    logging.warning(f"Some components not available: {e}")
    COMPONENTS_AVAILABLE = False

logger = logging.getLogger("revitmcp.unified")


class WorkflowMode(Enum):
    """Execution modes for the workflow."""
    FAST = "fast"                      # Keyword matching only, no transparency
    STANDARD = "standard"              # Hybrid matching, basic transparency
    FULL = "full"                      # Full transparency + tool generation
    DEBUG = "debug"                    # Everything + detailed logging


@dataclass
class WorkflowResult:
    """Unified result from RevitMCP workflow."""
    # Basic response
    success: bool
    response: str
    
    # Template matching
    matched_template: Optional[Dict]
    template_confidence: float
    
    # Tools info
    tools_available: int = 0
    tools_used: List[str] = field(default_factory=list)
    
    # Transparency (if enabled)
    thought_process: List[Dict] = field(default_factory=list)
    tool_executions: List[Dict] = field(default_factory=list)
    generated_tools: List[Dict] = field(default_factory=list)
    self_reflection: str = ""
    
    # Provider info
    provider: str = ""
    model: str = ""
    
    # Metrics
    execution_time_ms: int = 0
    api_calls: int = 0
    tokens_used: int = 0
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for API response."""
        return {
            "success": self.success,
            "response": self.response,
            "matched_template": self.matched_template,
            "template_confidence": self.template_confidence,
            "tools": {
                "available": self.tools_available,
                "used": self.tools_used
            },
            "transparency": {
                "thought_process": self.thought_process,
                "tool_executions": self.tool_executions,
                "generated_tools": self.generated_tools,
                "self_reflection": self.self_reflection
            },
            "provider": {
                "name": self.provider,
                "model": self.model
            },
            "metrics": {
                "execution_time_ms": self.execution_time_ms,
                "api_calls": self.api_calls,
                "tokens_used": self.tokens_used
            }
        }
    
    def to_revit_response(self) -> Dict:
        """Format for Revit chat panel."""
        return {
            "message": self.response,
            "success": self.success,
            "template": self.matched_template,
            "show_details": len(self.thought_process) > 0,
            "details": {
                "thoughts": len(self.thought_process),
                "tools_generated": len(self.generated_tools),
                "provider": self.provider
            } if self.thought_process else None
        }


class RevitMCPWorkflow:
    """
    Main workflow orchestrator for RevitMCP.
    Integrates all components into a cohesive user experience.
    """
    
    def __init__(self):
        self.orchestrator = None
        self.transparent_orchestrator = None
        self.hybrid_matcher = None
        self.tool_generator = None
        self._initialized = False
    
    async def initialize(self):
        """Initialize all components."""
        if self._initialized:
            return
        
        logger.info("Initializing RevitMCP Workflow...")
        
        # Initialize base orchestrator (HF → LM Studio → Cloud)
        if COMPONENTS_AVAILABLE:
            self.orchestrator = get_adaptive_orchestrator()
            
            # Wrap with transparency
            self.transparent_orchestrator = TransparentOrchestrator(
                self.orchestrator
            )
            
            # Initialize hybrid matcher
            self.hybrid_matcher = get_hybrid_matcher()
            
            # Sync existing templates to hybrid matcher
            self._sync_templates_to_hybrid()
            
            # Initialize tool generator
            self.tool_generator = ToolGenerator()
        
        self._initialized = True
        logger.info("RevitMCP Workflow initialized")
    
    def _sync_templates_to_hybrid(self):
        """Sync all templates from registry to hybrid matcher."""
        if not self.hybrid_matcher:
            return
        
        try:
            for template_id, template_def in TEMPLATE_REGISTRY.items():
                self.hybrid_matcher.register_template(
                    template_id=template_id,
                    name=template_def.name_pattern,
                    description=template_def.description,
                    category=template_def.category,
                    triggers=template_def.triggers,
                    anti_triggers=template_def.anti_triggers,
                    param_extractors=template_def.param_extractors,
                    priority=template_def.priority
                )
            logger.info(f"Synced {len(TEMPLATE_REGISTRY)} templates to hybrid matcher")
        except Exception as e:
            logger.warning(f"Failed to sync templates: {e}")
    
    async def process_query(
        self,
        query: str,
        mode: WorkflowMode = WorkflowMode.STANDARD,
        context: Optional[Dict] = None,
        revit_state: Optional[Dict] = None
    ) -> WorkflowResult:
        """
        Process a user query through the complete workflow.
        
        Args:
            query: User's natural language query
            mode: Execution mode (fast/standard/full/debug)
            context: Additional context
            revit_state: Current Revit model state
        
        Returns:
            WorkflowResult with response and transparency info
        """
        start_time = datetime.now()
        
        if not self._initialized:
            await self.initialize()
        
        logger.info(f"Processing query: {query[:50]}... (mode: {mode.value})")
        
        # Step 1: Template Matching (Hybrid)
        template_match = await self._match_template(query, mode)
        
        # Step 2: Execute based on mode
        if mode == WorkflowMode.FAST:
            result = await self._execute_fast(query, template_match, context)
        elif mode == WorkflowMode.STANDARD:
            result = await self._execute_standard(query, template_match, context)
        elif mode in (WorkflowMode.FULL, WorkflowMode.DEBUG):
            result = await self._execute_full(query, template_match, context, revit_state)
        else:
            result = await self._execute_standard(query, template_match, context)
        
        # Add template info to result
        if template_match:
            result.matched_template = {
                "id": template_match.template_id,
                "name": template_match.name,
                "confidence": template_match.confidence.value,
                "score": template_match.score,
                "params": template_match.inferred_params
            }
            result.template_confidence = template_match.score
        
        # Calculate execution time
        result.execution_time_ms = int(
            (datetime.now() - start_time).total_seconds() * 1000
        )
        
        return result
    
    async def _match_template(
        self, 
        query: str, 
        mode: WorkflowMode
    ) -> Optional[Any]:
        """Match query to template using appropriate method."""
        
        if mode == WorkflowMode.FAST:
            # Keyword-only matching (fastest)
            matches = match_all_templates(query, use_hybrid=False)
        else:
            # Hybrid matching (semantic + keyword)
            if self.hybrid_matcher:
                # Use hybrid matcher directly for more control
                hybrid_match = self.hybrid_matcher.match(query)
                if hybrid_match:
                    return hybrid_match
            
            # Fallback to templates module
            matches = match_all_templates(query, use_hybrid=True)
        
        return matches[0] if matches else None
    
    async def _execute_fast(
        self,
        query: str,
        template_match: Optional[Any],
        context: Optional[Dict]
    ) -> WorkflowResult:
        """Fast execution: minimal API calls, no transparency."""
        
        # Get tools count
        tools_count = self.get_tool_count()
        
        # Use base orchestrator directly
        result = await self.orchestrator.execute_with_tools(
            user_query=query,
            context=context
        )
        
        # Extract tools used from result
        tools_used = [tr.get("tool", "") for tr in result.get("tool_results", [])]
        
        return WorkflowResult(
            success=result.get("success", False),
            response=result.get("content", ""),
            matched_template=None,
            template_confidence=0.0,
            tools_available=tools_count,
            tools_used=tools_used,
            provider=result.get("provider", ""),
            model=result.get("model", ""),
            api_calls=1
        )
    
    async def _execute_standard(
        self,
        query: str,
        template_match: Optional[Any],
        context: Optional[Dict]
    ) -> WorkflowResult:
        """Standard execution: hybrid matching + basic reasoning."""
        
        # Get available tools based on template
        available_tools = self._get_tools_for_template(template_match)
        
        # Use transparent orchestrator with reflection but no tool generation
        transparent_result = await self.transparent_orchestrator.execute_with_transparency(
            user_query=query,
            system_prompt=self._build_system_prompt(template_match),
            available_tools=available_tools,
            context=context,
            generate_tools=False,  # No tool generation in standard mode
            enable_reflection=True
        )
        
        # Extract tools used
        tools_used = [te.tool_name for te in transparent_result.tool_executions]
        
        return WorkflowResult(
            success=transparent_result.success,
            response=transparent_result.final_response,
            matched_template=None,
            template_confidence=0.0,
            tools_available=len(available_tools),
            tools_used=tools_used,
            thought_process=[t.to_dict() for t in transparent_result.thought_process],
            tool_executions=[
                {
                    "tool": te.tool_name,
                    "reasoning": te.reasoning,
                    "success": te.success
                }
                for te in transparent_result.tool_executions
            ],
            self_reflection=transparent_result.self_reflection,
            provider=transparent_result.provider,
            model=transparent_result.model,
            api_calls=transparent_result.api_calls,
            tokens_used=transparent_result.tokens_used
        )
    
    async def _execute_full(
        self,
        query: str,
        template_match: Optional[Any],
        context: Optional[Dict],
        revit_state: Optional[Dict]
    ) -> WorkflowResult:
        """Full execution: everything enabled including tool generation."""
        
        # Get all available tools
        available_tools = self._get_all_tools()
        
        # Add context about current Revit state
        enhanced_context = self._enhance_context(context, revit_state)
        
        # Full transparent execution with tool generation
        transparent_result = await self.transparent_orchestrator.execute_with_transparency(
            user_query=query,
            system_prompt=self._build_system_prompt(template_match),
            available_tools=available_tools,
            context=enhanced_context,
            generate_tools=True,   # Enable tool generation
            enable_reflection=True
        )
        
        # Execute any generated tools that were created
        for tool in transparent_result.generated_tools:
            if tool.validated:
                logger.info(f"Executing generated tool: {tool.name}")
                # Tool execution happens within the orchestrator
        
        # Extract tools used
        tools_used = [te.tool_name for te in transparent_result.tool_executions]
        
        return WorkflowResult(
            success=transparent_result.success,
            response=transparent_result.final_response,
            matched_template=None,
            template_confidence=0.0,
            tools_available=len(available_tools),
            tools_used=tools_used,
            thought_process=[t.to_dict() for t in transparent_result.thought_process],
            tool_executions=[
                {
                    "tool": te.tool_name,
                    "reasoning": te.reasoning,
                    "success": te.success,
                    "expected": te.expected_outcome
                }
                for te in transparent_result.tool_executions
            ],
            generated_tools=[
                {
                    "id": gt.tool_id,
                    "name": gt.name,
                    "description": gt.description,
                    "validated": gt.validated,
                    "code": gt.code if len(gt.code) < 500 else gt.code[:500] + "..."
                }
                for gt in transparent_result.generated_tools
            ],
            self_reflection=transparent_result.self_reflection,
            alternative_approaches=transparent_result.alternative_approaches,
            provider=transparent_result.provider,
            model=transparent_result.model,
            api_calls=transparent_result.api_calls,
            tokens_used=transparent_result.tokens_used
        )
    
    def _get_tools_for_template(self, template_match: Optional[Any]) -> List[Dict]:
        """Get relevant tools based on matched template."""
        if template_match and hasattr(template_match, 'category'):
            # Use tool_selector to get tools for this category
            try:
                from tools.tool_selector import select_tools_for_query
                selected = select_tools_for_query(
                    f"{template_match.description} {template_match.template_id}",
                    max_tools=50  # Limit to most relevant
                )
                return selected
            except:
                pass
        
        # Fallback to all tools
        return self._get_all_tools()
    
    def _get_all_tools(self) -> List[Dict]:
        """Get all available MCP tools (280+)."""
        tools = []
        
        # Primary: Use TOOL_FUNCTIONS from tools.registry
        try:
            from tools import TOOL_FUNCTIONS
            
            for name, func in TOOL_FUNCTIONS.items():
                # Get function docstring for description
                description = func.__doc__ or f"Execute {name}"
                
                # Get parameters from function signature
                import inspect
                sig = inspect.signature(func)
                parameters = {"type": "object", "properties": {}, "required": []}
                
                for param_name, param in sig.parameters.items():
                    if param_name in ['mcp', 'request', 'self']:
                        continue
                    
                    param_type = "string"
                    if param.default is not inspect.Parameter.empty:
                        if isinstance(param.default, (int, float)):
                            param_type = "number"
                        elif isinstance(param.default, bool):
                            param_type = "boolean"
                        elif isinstance(param.default, dict):
                            param_type = "object"
                        elif isinstance(param.default, list):
                            param_type = "array"
                    
                    parameters["properties"][param_name] = {
                        "type": param_type,
                        "description": f"Parameter {param_name}"
                    }
                    
                    if param.default is inspect.Parameter.empty:
                        parameters["required"].append(param_name)
                
                tools.append({
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": description[:200],
                        "parameters": parameters
                    }
                })
            
            logger.info(f"Loaded {len(tools)} tools from TOOL_FUNCTIONS")
            
        except Exception as e:
            logger.warning(f"Failed to load from TOOL_FUNCTIONS: {e}")
        
        # Fallback: Use COMPLETE_ENDPOINT_MAP
        if not tools:
            try:
                from tool_modes import COMPLETE_ENDPOINT_MAP
                
                for name, endpoint in COMPLETE_ENDPOINT_MAP.items():
                    tools.append({
                        "type": "function",
                        "function": {
                            "name": name,
                            "description": endpoint.get("description", ""),
                            "parameters": endpoint.get("parameters", {})
                        }
                    })
                
                logger.info(f"Loaded {len(tools)} tools from COMPLETE_ENDPOINT_MAP")
                
            except Exception as e:
                logger.warning(f"Failed to load from COMPLETE_ENDPOINT_MAP: {e}")
        
        return tools
    
    def get_tool_count(self) -> int:
        """Get total number of available tools."""
        try:
            from tools import TOOL_FUNCTIONS
            return len(TOOL_FUNCTIONS)
        except:
            return 0
    
    def _build_system_prompt(self, template_match: Optional[Any]) -> str:
        """Build system prompt with template context."""
        base_prompt = """You are RevitMCP, an AI assistant for Autodesk Revit.
You help users create and modify building models through natural language.

Guidelines:
1. Always explain your reasoning when using tools
2. Confirm destructive operations before executing
3. Use specific dimensions and parameters when provided
4. Ask for clarification if the request is ambiguous
"""
        
        if template_match:
            base_prompt += f"""
Matched Template: {template_match.template_id}
Template Description: {template_match.description}
"""
        
        return base_prompt
    
    def _enhance_context(
        self, 
        context: Optional[Dict], 
        revit_state: Optional[Dict]
    ) -> Dict:
        """Enhance context with Revit state information."""
        enhanced = context or {}
        
        if revit_state:
            enhanced["revit_state"] = {
                "active_view": revit_state.get("active_view"),
                "selected_elements": revit_state.get("selected_elements", []),
                "current_level": revit_state.get("current_level"),
                "project_info": revit_state.get("project_info", {})
            }
        
        return enhanced
    
    async def stream_process(
        self,
        query: str,
        mode: WorkflowMode = WorkflowMode.STANDARD,
        context: Optional[Dict] = None
    ) -> AsyncGenerator[str, None]:
        """
        Stream workflow progress in real-time.
        
        Yields JSON updates for the UI.
        """
        yield json.dumps({"type": "status", "message": "Initializing..."})
        
        if not self._initialized:
            await self.initialize()
        
        yield json.dumps({"type": "status", "message": "Matching templates..."})
        
        # Template matching
        template_match = await self._match_template(query, mode)
        if template_match:
            yield json.dumps({
                "type": "template_matched",
                "template": template_match.template_id,
                "confidence": template_match.confidence.value
            })
        
        yield json.dumps({"type": "status", "message": "Processing with AI..."})
        
        # Main execution
        result = await self.process_query(query, mode, context)
        
        # Stream thoughts if available
        for thought in result.thought_process:
            yield json.dumps({
                "type": "thought",
                "step": thought.get("step_type"),
                "content": thought.get("thought", "")[:200]
            })
        
        # Stream generated tools
        for tool in result.generated_tools:
            yield json.dumps({
                "type": "tool_generated",
                "tool_name": tool.get("name"),
                "validated": tool.get("validated")
            })
        
        # Final result
        yield json.dumps({
            "type": "complete",
            "result": result.to_revit_response()
        })
    
    def get_status(self) -> Dict:
        """Get workflow status and component health."""
        # Get actual tool count
        tool_count = 0
        try:
            from tools import TOOL_FUNCTIONS
            tool_count = len(TOOL_FUNCTIONS)
        except:
            pass
        
        return {
            "initialized": self._initialized,
            "components": {
                "orchestrator": self.orchestrator is not None,
                "transparent": self.transparent_orchestrator is not None,
                "hybrid_matcher": self.hybrid_matcher is not None,
                "tool_generator": self.tool_generator is not None,
                "legacy_tools_available": tool_count > 0
            },
            "tools": {
                "total": tool_count,
                "via_workflow": True,
                "legacy_endpoint": "/mcp/call still works"
            },
            "templates": len(TEMPLATE_REGISTRY) if TEMPLATE_REGISTRY else 0,
            "modes": [m.value for m in WorkflowMode],
            "note": "All 280+ tools available via unified workflow"
        }


# Global instance
_workflow: Optional[RevitMCPWorkflow] = None


async def get_workflow() -> RevitMCPWorkflow:
    """Get or create the global workflow instance."""
    global _workflow
    if _workflow is None:
        _workflow = RevitMCPWorkflow()
        await _workflow.initialize()
    return _workflow


async def process_revit_query(
    query: str,
    mode: str = "standard",
    context: Optional[Dict] = None,
    revit_state: Optional[Dict] = None
) -> Dict:
    """
    Main entry point for Revit queries.
    
    Args:
        query: User's natural language query
        mode: "fast", "standard", "full", or "debug"
        context: Additional context
        revit_state: Current Revit model state
    
    Returns:
        Response dictionary for Revit
    """
    workflow = await get_workflow()
    
    workflow_mode = WorkflowMode(mode) if mode in [m.value for m in WorkflowMode] else WorkflowMode.STANDARD
    
    result = await workflow.process_query(
        query=query,
        mode=workflow_mode,
        context=context,
        revit_state=revit_state
    )
    
    return result.to_revit_response()


# Backwards compatibility aliases
async def execute_workflow(query: str, **kwargs) -> WorkflowResult:
    """Alias for process_query."""
    workflow = await get_workflow()
    return await workflow.process_query(query, **kwargs)
