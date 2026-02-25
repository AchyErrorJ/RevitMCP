"""
Transparent Orchestrator with Model Reasoning and Tool Generation
==================================================================
Features:
1. Model explains its reasoning at each step
2. Self-reflection and evaluation
3. Dynamic tool generation - model can write its own tools
4. Detailed progress tracking with explanations
"""

import os
import re
import json
import logging
import asyncio
import textwrap
from typing import List, Dict, Any, Optional, AsyncGenerator, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import ast
import hashlib

logger = logging.getLogger("revitmcp.transparent")


class ReasoningStep(Enum):
    UNDERSTANDING = "understanding"
    PLANNING = "planning"
    TOOL_SELECTION = "tool_selection"
    EXECUTION = "execution"
    REFLECTION = "reflection"
    TOOL_GENERATION = "tool_generation"


@dataclass
class ThoughtProcess:
    step_type: ReasoningStep
    timestamp: str
    thought: str
    confidence: float
    evidence: Dict[str, Any]
    
    def to_dict(self):
        return {
            "step_type": self.step_type.value,
            "timestamp": self.timestamp,
            "thought": self.thought,
            "confidence": self.confidence,
            "evidence": self.evidence
        }


@dataclass
class ToolExecution:
    tool_name: str
    arguments: Dict[str, Any]
    reasoning: str
    expected_outcome: str
    actual_result: Any
    success: bool
    execution_time_ms: int
    thoughts_before: List[str]
    thoughts_after: List[str]


@dataclass
class GeneratedTool:
    tool_id: str
    name: str
    description: str
    parameters_schema: Dict
    code: str
    reasoning: str
    generated_at: str
    validated: bool
    validation_errors: List[str]
    usage_count: int = 0
    success_rate: float = 0.0


@dataclass
class TransparentExecutionResult:
    success: bool
    final_response: str
    thought_process: List[ThoughtProcess]
    tool_executions: List[ToolExecution]
    generated_tools: List[GeneratedTool]
    self_reflection: str
    alternative_approaches: List[str]
    total_time_ms: int
    tokens_used: int
    api_calls: int
    provider: str
    model: str
    
    def to_dict(self):
        return {
            "success": self.success,
            "final_response": self.final_response,
            "thought_process": [t.to_dict() for t in self.thought_process],
            "tool_executions": [
                {
                    "tool_name": te.tool_name,
                    "arguments": te.arguments,
                    "reasoning": te.reasoning,
                    "expected_outcome": te.expected_outcome,
                    "success": te.success
                }
                for te in self.tool_executions
            ],
            "generated_tools": [
                {
                    "tool_id": gt.tool_id,
                    "name": gt.name,
                    "validated": gt.validated
                }
                for gt in self.generated_tools
            ],
            "self_reflection": self.self_reflection,
            "alternative_approaches": self.alternative_approaches,
            "metrics": {
                "total_time_ms": self.total_time_ms,
                "api_calls": self.api_calls
            },
            "provider": self.provider,
            "model": self.model
        }


class ToolGenerator:
    """System for generating and validating tools from model-generated code."""
    
    def __init__(self, tools_dir: str = None):
        self.tools_dir = tools_dir or os.path.join(
            os.path.dirname(__file__), "tools", "generated"
        )
        os.makedirs(self.tools_dir, exist_ok=True)
        self.generated_tools: Dict[str, GeneratedTool] = {}
        
    def generate_tool_id(self, name: str, code: str) -> str:
        content = f"{name}:{code}"
        return hashlib.md5(content.encode()).hexdigest()[:12]
    
    def validate_code(self, code: str) -> Tuple[bool, List[str]]:
        errors = []
        
        dangerous_patterns = [
            r'import\s+os\s*',
            r'import\s+sys\s*',
            r'import\s+subprocess',
            r'import\s+socket',
            r'__import__',
            r'eval\s*\(',
            r'exec\s*\(',
            r'open\s*\(',
        ]
        
        for pattern in dangerous_patterns:
            if re.search(pattern, code, re.IGNORECASE):
                errors.append(f"Unsafe pattern: {pattern}")
        
        try:
            ast.parse(code)
        except SyntaxError as e:
            errors.append(f"Syntax error: {e}")
        
        return len(errors) == 0, errors
    
    def generate_tool(
        self,
        name: str,
        description: str,
        parameters: Dict,
        reasoning: str,
        llm_client: Any
    ) -> Optional[GeneratedTool]:
        """Generate a new tool using the LLM."""
        
        prompt = f"""Generate a Python function for a Revit tool.

Tool Name: {name}
Description: {description}
Parameters: {json.dumps(parameters)}

Requirements:
1. Write a complete Python function named {name}
2. Include docstring with description and parameters
3. Return dict with "success" and "result" keys
4. No file I/O, no network calls, no system commands
5. Self-contained function

Format your response as:
```python
def {name}(...):
    \"\"\"Docstring\"\"\"
    # Implementation
    return {{"success": True, "result": ...}}
```
"""
        
        try:
            response = llm_client.chat_completion(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2
            )
            
            content = response.content if hasattr(response, 'content') else str(response)
            
            code_match = re.search(r'```python\n(.*?)\n```', content, re.DOTALL)
            if code_match:
                code = code_match.group(1)
            else:
                code = content
            
            is_valid, errors = self.validate_code(code)
            tool_id = self.generate_tool_id(name, code)
            
            tool = GeneratedTool(
                tool_id=tool_id,
                name=name,
                description=description,
                parameters_schema=parameters,
                code=code,
                reasoning=reasoning,
                generated_at=datetime.now().isoformat(),
                validated=is_valid,
                validation_errors=errors
            )
            
            if is_valid:
                self._save_tool(tool)
                self.generated_tools[tool_id] = tool
                logger.info(f"Generated valid tool: {name}")
            else:
                logger.warning(f"Invalid tool: {name}")
            
            return tool
            
        except Exception as e:
            logger.error(f"Tool generation failed: {e}")
            return None
    
    def _save_tool(self, tool: GeneratedTool):
        filepath = os.path.join(self.tools_dir, f"{tool.name}_{tool.tool_id}.py")
        content = f'''"""Auto-generated tool: {tool.name}"""
{tool.code}
TOOL_METADATA = {{
    "id": "{tool.tool_id}",
    "name": "{tool.name}",
    "validated": {tool.validated}
}}
'''
        with open(filepath, 'w') as f:
            f.write(content)
    
    def execute_tool(self, tool_id: str, arguments: Dict) -> Dict:
        if tool_id not in self.generated_tools:
            return {"success": False, "error": f"Tool {tool_id} not found"}
        
        tool = self.generated_tools[tool_id]
        if not tool.validated:
            return {"success": False, "error": "Tool not validated"}
        
        try:
            namespace = {}
            exec(tool.code, namespace)
            func = namespace.get(tool.name)
            if not func:
                return {"success": False, "error": f"Function {tool.name} not found"}
            
            result = func(**arguments)
            tool.usage_count += 1
            
            if result.get("success"):
                total = tool.usage_count
                successes = int(tool.success_rate * (total - 1)) + 1
                tool.success_rate = successes / total
            
            return result
            
        except Exception as e:
            return {"success": False, "error": str(e)}


class TransparentOrchestrator:
    """Orchestrator with full transparency and dynamic tool generation."""
    
    def __init__(self, base_orchestrator: Any, tool_generator: ToolGenerator = None):
        self.base_orchestrator = base_orchestrator
        self.tool_generator = tool_generator or ToolGenerator()
    
    async def execute_with_transparency(
        self,
        user_query: str,
        system_prompt: Optional[str] = None,
        available_tools: Optional[List[Dict]] = None,
        context: Optional[Dict] = None,
        generate_tools: bool = True,
        enable_reflection: bool = True
    ) -> TransparentExecutionResult:
        """Execute with full transparency."""
        
        start_time = datetime.now()
        thought_process: List[ThoughtProcess] = []
        tool_executions: List[ToolExecution] = []
        generated_tools: List[GeneratedTool] = []
        api_calls = 0
        
        # Step 1: Understanding
        understanding = await self._get_reasoning(
            ReasoningStep.UNDERSTANDING,
            f"User query: {user_query}\n\nWhat is the user asking for? Explain their intent.",
            context
        )
        thought_process.append(understanding)
        api_calls += 1
        
        # Step 2: Planning
        planning = await self._get_reasoning(
            ReasoningStep.PLANNING,
            f"Understanding: {understanding.thought}\n\nWhat steps are needed to accomplish this?",
            context
        )
        thought_process.append(planning)
        api_calls += 1
        
        # Step 3: Generate tools if needed
        if generate_tools:
            missing = await self._identify_missing_tools(
                understanding.thought,
                available_tools or []
            )
            for spec in missing:
                tool = self.tool_generator.generate_tool(
                    spec["name"], spec["description"],
                    spec["parameters"], spec["reasoning"],
                    self.base_orchestrator
                )
                if tool:
                    generated_tools.append(tool)
                    thought_process.append(ThoughtProcess(
                        step_type=ReasoningStep.TOOL_GENERATION,
                        timestamp=datetime.now().isoformat(),
                        thought=f"Generated tool '{tool.name}'",
                        confidence=0.8 if tool.validated else 0.4,
                        evidence={"tool_id": tool.tool_id}
                    ))
            api_calls += len(missing)
        
        # Step 4: Tool Selection
        selection = await self._get_reasoning(
            ReasoningStep.TOOL_SELECTION,
            f"Task: {understanding.thought}\n\nWhich tools should be used and why?",
            context
        )
        thought_process.append(selection)
        api_calls += 1
        
        # Step 5: Execute
        execution_start = datetime.now()
        try:
            enhanced_prompt = self._build_enhanced_prompt(system_prompt, thought_process)
            result = await self.base_orchestrator.execute_with_tools(
                user_query=user_query,
                system_prompt=enhanced_prompt,
                available_tools=available_tools,
                context=context
            )
            success = result.get("success", False)
            
            for tr in result.get("tool_results", []):
                te = ToolExecution(
                    tool_name=tr.get("tool", "unknown"),
                    arguments=tr.get("arguments", {}),
                    reasoning=selection.thought,
                    expected_outcome="Task completion",
                    actual_result=tr.get("result"),
                    success=tr.get("error") is None,
                    execution_time_ms=int((datetime.now() - execution_start).total_seconds() * 1000),
                    thoughts_before=[selection.thought],
                    thoughts_after=[]
                )
                tool_executions.append(te)
        except Exception as e:
            success = False
            result = {"success": False, "content": str(e)}
        
        # Step 6: Reflection
        reflection_text = ""
        alternatives = []
        if enable_reflection:
            ref = await self._get_reflection(thought_process, tool_executions, success)
            reflection_text = ref["reflection"]
            alternatives = ref["alternatives"]
            thought_process.append(ThoughtProcess(
                step_type=ReasoningStep.REFLECTION,
                timestamp=datetime.now().isoformat(),
                thought=reflection_text,
                confidence=0.7,
                evidence={}
            ))
            api_calls += 1
        
        total_time = int((datetime.now() - start_time).total_seconds() * 1000)
        
        return TransparentExecutionResult(
            success=success,
            final_response=result.get("content", ""),
            thought_process=thought_process,
            tool_executions=tool_executions,
            generated_tools=generated_tools,
            self_reflection=reflection_text,
            alternative_approaches=alternatives,
            total_time_ms=total_time,
            tokens_used=0,
            api_calls=api_calls,
            provider=result.get("provider", "unknown"),
            model=result.get("model", "unknown")
        )
    
    async def _get_reasoning(self, step_type: ReasoningStep, prompt: str, context: Optional[Dict]) -> ThoughtProcess:
        reasoning_prompt = f"""Think step by step.
{prompt}

Format:
THOUGHT: <your reasoning>
CONFIDENCE: <0.0-1.0>
"""
        try:
            response = await self.base_orchestrator.execute_with_tools(
                user_query=reasoning_prompt,
                available_tools=None,
                context=context
            )
            content = response.get("content", "")
            
            thought_match = re.search(r'THOUGHT:\s*(.+?)(?=CONFIDENCE:|$)', content, re.DOTALL)
            conf_match = re.search(r'CONFIDENCE:\s*(\d+\.?\d*)', content)
            
            thought = thought_match.group(1).strip() if thought_match else content
            conf = float(conf_match.group(1)) if conf_match else 0.5
            
            return ThoughtProcess(
                step_type=step_type,
                timestamp=datetime.now().isoformat(),
                thought=thought,
                confidence=min(max(conf, 0.0), 1.0),
                evidence={}
            )
        except Exception as e:
            return ThoughtProcess(
                step_type=step_type,
                timestamp=datetime.now().isoformat(),
                thought=f"Error: {e}",
                confidence=0.0,
                evidence={"error": str(e)}
            )
    
    async def _identify_missing_tools(self, understanding: str, tools: List[Dict]) -> List[Dict]:
        prompt = f"""Task: {understanding}
Available: {[t.get('function', {}).get('name') for t in tools]}
What tools are missing? Return JSON array.
"""
        try:
            response = await self.base_orchestrator.execute_with_tools(
                user_query=prompt,
                available_tools=None
            )
            content = response.get("content", "")
            json_match = re.search(r'\[.*?\]', content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(0))
            return []
        except:
            return []
    
    async def _get_reflection(self, thoughts: List[ThoughtProcess], executions: List[ToolExecution], success: bool) -> Dict:
        summary = "\n".join([f"[{t.step_type.value}] {t.thought[:100]}" for t in thoughts])
        prompt = f"""Reflect on execution:
{summary}
Success: {success}

Format:
REFLECTION: <what went well and what to improve>
ALTERNATIVES:
- <option 1>
- <option 2>
"""
        try:
            response = await self.base_orchestrator.execute_with_tools(
                user_query=prompt,
                available_tools=None
            )
            content = response.get("content", "")
            ref_match = re.search(r'REFLECTION:\s*(.+?)(?=ALTERNATIVES:|$)', content, re.DOTALL)
            reflection = ref_match.group(1).strip() if ref_match else content
            alternatives = re.findall(r'- (.+)', content)
            return {"reflection": reflection, "alternatives": alternatives}
        except Exception as e:
            return {"reflection": str(e), "alternatives": []}
    
    def _build_enhanced_prompt(self, base: Optional[str], thoughts: List[ThoughtProcess]) -> str:
        context = "\n\n".join([f"[{t.step_type.value}] {t.thought}" for t in thoughts])
        return f"{base or 'You are a helpful assistant.'}\n\nREASONING:\n{context}"


def create_transparent_orchestrator(base: Any) -> TransparentOrchestrator:
    return TransparentOrchestrator(base)
