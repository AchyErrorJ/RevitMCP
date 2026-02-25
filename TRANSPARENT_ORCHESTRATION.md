# Transparent Orchestration Guide

This guide explains how to use the transparent orchestrator with model reasoning and dynamic tool generation.

## Features

### 1. Model Reasoning Transparency
At each step, the model explains its thinking:
- **Understanding**: What the user is asking for
- **Planning**: Steps needed to accomplish the task
- **Tool Selection**: Why specific tools were chosen
- **Reflection**: Self-evaluation of the execution

### 2. Dynamic Tool Generation
The model can create new tools on-the-fly:
- Generates Python code based on requirements
- Validates code for safety
- Saves tools for future use
- Tracks usage and success rates

### 3. Execution Transparency
Complete visibility into:
- Every thought the model has
- Every tool execution with reasoning
- Alternative approaches considered
- Performance metrics

## Quick Start

```python
from adaptive_orchestrator import get_adaptive_orchestrator
from transparent_orchestrator import create_transparent_orchestrator

# Get base orchestrator
base = get_adaptive_orchestrator()

# Wrap with transparency
transparent = create_transparent_orchestrator(base)

# Execute with full transparency
result = await transparent.execute_with_transparency(
    user_query="Create a 40x30 house",
    generate_tools=True,    # Allow tool generation
    enable_reflection=True   # Enable self-reflection
)

# Access reasoning
for thought in result.thought_process:
    print(f"[{thought.step_type}] {thought.thought}")

# Access generated tools
for tool in result.generated_tools:
    print(f"Generated: {tool.name} (validated: {tool.validated})")

# Get summary
print(result.get_summary())
```

## Configuration

### Transparency Levels

```python
# Minimal - fastest, least API calls
result = await transparent.execute_with_transparency(
    user_query="...",
    generate_tools=False,
    enable_reflection=False
)

# Standard - balanced
result = await transparent.execute_with_transparency(
    user_query="...",
    generate_tools=False,
    enable_reflection=True
)

# Full - maximum insight
result = await transparent.execute_with_transparency(
    user_query="...",
    generate_tools=True,
    enable_reflection=True
)
```

### Tool Generation Safety

Generated tools are validated for:
- No dangerous imports (os, sys, subprocess, socket)
- No eval/exec calls
- No file I/O operations
- Valid Python syntax

```python
from transparent_orchestrator import ToolGenerator

generator = ToolGenerator(tools_dir="custom/path")

# Generate a tool
tool = generator.generate_tool(
    name="calculate_area",
    description="Calculate floor area",
    parameters={
        "length": {"type": "number"},
        "width": {"type": "number"}
    },
    reasoning="Need for material estimation",
    llm_client=orchestrator
)

# Check validation
if tool.validated:
    result = generator.execute_tool(tool.tool_id, {"length": 40, "width": 30})
```

## Understanding the Output

### ThoughtProcess Structure

```python
{
    "step_type": "understanding|planning|tool_selection|reflection",
    "timestamp": "2025-01-15T10:30:00",
    "thought": "The user wants to create a residential building...",
    "confidence": 0.92,
    "evidence": {"key_terms": ["house", "create", "40x30"]}
}
```

### ToolExecution Structure

```python
{
    "tool_name": "create_wall",
    "arguments": {"width": 40, "height": 10},
    "reasoning": "Creating exterior wall based on house dimensions",
    "expected_outcome": "Wall created at specified dimensions",
    "actual_result": {"element_id": 12345},
    "success": True,
    "execution_time_ms": 150,
    "thoughts_before": ["Need to create building shell"],
    "thoughts_after": ["Wall created successfully"]
}
```

### GeneratedTool Structure

```python
{
    "tool_id": "abc123",
    "name": "calculate_materials",
    "description": "Calculate building materials needed",
    "parameters": {"area": "number", "material_type": "string"},
    "code": "def calculate_materials(area, material_type): ...",
    "reasoning": "Standard formula for material estimation",
    "validated": True,
    "usage_count": 5,
    "success_rate": 1.0
}
```

## Example: Complex Workflow

```python
# Complex query requiring tool generation
result = await transparent.execute_with_transparency(
    user_query="Calculate how much concrete I need for a 40x30 foundation that's 2 feet thick",
    generate_tools=True,
    enable_reflection=True
)

# Model will:
# 1. Understand: Calculate concrete volume for foundation
# 2. Plan: Calculate volume, convert to cubic yards
# 3. Check tools: No volume calculator exists
# 4. Generate tool: Create calculate_concrete_volume function
# 5. Execute: Use the new tool
# 6. Reflect: Verify calculation makes sense

print(f"Generated {len(result.generated_tools)} new tools")
print(f"Reflection: {result.self_reflection}")
```

## Streaming for Real-time Feedback

```python
async for update in transparent.stream_execution("Create a house"):
    data = json.loads(update)
    
    if data["type"] == "thought":
        print(f"💭 {data['step']}: {data['content']}")
    elif data["type"] == "tool_gen":
        print(f"🔧 Generated tool: {data['tool_name']}")
    elif data["type"] == "complete":
        print(f"✓ Complete: {data['result']['final_response']}")
```

## Performance Considerations

| Level | API Calls | Time | Use Case |
|-------|-----------|------|----------|
| Minimal | 1 | Fast | Simple queries |
| Standard | 4 | Medium | Most queries |
| Full | 8+ | Slower | Complex queries, debugging |

## Debugging with Transparency

```python
# When something goes wrong
result = await transparent.execute_with_transparency("...")

# Check reasoning chain
for thought in result.thought_process:
    print(f"[{thought.step_type}] {thought.thought}")
    print(f"  Confidence: {thought.confidence}")

# Check what went wrong in tool execution
for te in result.tool_executions:
    if not te.success:
        print(f"Tool {te.tool_name} failed:")
        print(f"  Reasoning: {te.reasoning}")
        print(f"  Expected: {te.expected_outcome}")
        print(f"  Got: {te.actual_result}")

# Check alternatives the model considered
print("Alternative approaches:")
for alt in result.alternative_approaches:
    print(f"  • {alt}")
```

## Best Practices

1. **Start with Standard**: Use `enable_reflection=True` but `generate_tools=False` initially
2. **Enable Tool Gen for Novel Tasks**: When facing new problem types
3. **Review Generated Tools**: Check validation and code before using in production
4. **Monitor Success Rates**: Track which generated tools work well
5. **Use Reflection for Improvement**: Learn from the model's self-evaluation

## Integration with Existing Code

```python
# Wrap existing orchestrator
from client_orchestrator import AdaptiveOrchestrator
from transparent_orchestrator import TransparentOrchestrator

base = AdaptiveOrchestrator()
transparent = TransparentOrchestrator(base)

# Use in your existing code
async def handle_query(query: str):
    result = await transparent.execute_with_transparency(query)
    
    # Log reasoning for debugging
    logger.debug(f"Thought process: {len(result.thought_process)} steps")
    
    # Save generated tools
    for tool in result.generated_tools:
        if tool.validated and tool.success_rate > 0.8:
            save_to_tool_library(tool)
    
    return result.final_response
```

## API Reference

### TransparentOrchestrator

```python
class TransparentOrchestrator:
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
```

### ToolGenerator

```python
class ToolGenerator:
    def generate_tool(
        self,
        name: str,
        description: str,
        parameters: Dict,
        reasoning: str,
        llm_client: Any
    ) -> Optional[GeneratedTool]:
        """Generate a new tool."""
    
    def execute_tool(self, tool_id: str, arguments: Dict) -> Dict:
        """Execute a generated tool."""
    
    def validate_code(self, code: str) -> Tuple[bool, List[str]]:
        """Validate generated code for safety."""
```

## Examples

See `server/examples/transparent_demo.py` for:
- Basic transparent execution
- Tool generation demo
- Different transparency levels
- Streaming execution
