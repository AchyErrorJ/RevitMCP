"""
Transparent Orchestrator Demo
==============================
Demonstrates model reasoning, tool generation, and execution transparency.
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from transparent_orchestrator import (
    TransparentOrchestrator,
    ToolGenerator,
    create_transparent_orchestrator
)


class MockOrchestrator:
    """Mock orchestrator for demo purposes."""
    
    async def execute_with_tools(self, user_query, **kwargs):
        # Simulate LLM response
        content = f"Mock response for: {user_query[:50]}..."
        return {
            "success": True,
            "content": content,
            "provider": "mock",
            "model": "mock-model",
            "tool_results": [
                {"tool": "create_wall", "arguments": {"width": 40}, "result": "Wall created"}
            ]
        }
    
    def chat_completion(self, messages, **kwargs):
        # Simulate tool generation response
        content = messages[0]["content"]
        
        if "generate" in content.lower() or "tool" in content.lower():
            return type('obj', (object,), {
                'content': '''```python
def calculate_area(length: float, width: float) -> dict:
    """Calculate area of a rectangle."""
    area = length * width
    return {"success": True, "result": {"area": area}}
```'''
            })()
        
        return type('obj', (object,), {
            'content': "THOUGHT: I understand the user wants to create something.\nCONFIDENCE: 0.9"
        })()


async def demo_transparent_execution():
    """Demo transparent execution with reasoning."""
    print("=" * 70)
    print("TRANSPARENT ORCHESTRATOR DEMO")
    print("=" * 70)
    
    # Create mock orchestrator
    base = MockOrchestrator()
    transparent = create_transparent_orchestrator(base)
    
    print("\n1. Executing with full transparency...")
    print("-" * 70)
    
    result = await transparent.execute_with_transparency(
        user_query="Create a 40x30 house with 3 bedrooms",
        system_prompt="You are a Revit expert assistant.",
        available_tools=[
            {
                "type": "function",
                "function": {
                    "name": "create_wall",
                    "description": "Create a wall"
                }
            }
        ],
        generate_tools=True,
        enable_reflection=True
    )
    
    print(f"\nSuccess: {result.success}")
    print(f"Provider: {result.provider}")
    print(f"API Calls: {result.api_calls}")
    print(f"Time: {result.total_time_ms}ms")
    
    # Show thought process
    print(f"\n2. Thought Process ({len(result.thought_process)} steps):")
    print("-" * 70)
    
    for i, thought in enumerate(result.thought_process, 1):
        print(f"\nStep {i}: [{thought.step_type.value.upper()}]")
        print(f"  Thought: {thought.thought[:150]}...")
        print(f"  Confidence: {thought.confidence:.2f}")
    
    # Show tool executions
    if result.tool_executions:
        print(f"\n3. Tool Executions ({len(result.tool_executions)}):")
        print("-" * 70)
        for te in result.tool_executions:
            print(f"\n  Tool: {te.tool_name}")
            print(f"  Reasoning: {te.reasoning[:100]}...")
            print(f"  Success: {te.success}")
    
    # Show generated tools
    if result.generated_tools:
        print(f"\n4. Generated Tools ({len(result.generated_tools)}):")
        print("-" * 70)
        for tool in result.generated_tools:
            print(f"\n  Tool: {tool.name}")
            print(f"  Validated: {tool.validated}")
            print(f"  Reasoning: {tool.reasoning}")
            if tool.validation_errors:
                print(f"  Errors: {tool.validation_errors}")
    
    # Show reflection
    if result.self_reflection:
        print(f"\n5. Self-Reflection:")
        print("-" * 70)
        print(result.self_reflection[:300] + "...")
    
    # Show alternatives
    if result.alternative_approaches:
        print(f"\n6. Alternative Approaches:")
        print("-" * 70)
        for alt in result.alternative_approaches[:3]:
            print(f"  • {alt}")
    
    print("\n" + "=" * 70)
    print("Demo complete!")
    print("=" * 70)


async def demo_tool_generation():
    """Demo dynamic tool generation."""
    print("\n\n" + "=" * 70)
    print("TOOL GENERATION DEMO")
    print("=" * 70)
    
    generator = ToolGenerator()
    
    # Mock LLM client
    class MockLLM:
        def chat_completion(self, messages, **kwargs):
            return type('obj', (object,), {
                'content': '''```python
def calculate_floor_area(length: float, width: float) -> dict:
    """
    Calculate floor area.
    
    Args:
        length: Length in feet
        width: Width in feet
    
    Returns:
        dict with area calculation
    """
    area = length * width
    return {
        "success": True,
        "result": {
            "area_sqft": area,
            "area_sqm": area * 0.092903
        }
    }
```'''
            })()
    
    mock_llm = MockLLM()
    
    print("\n1. Generating a new tool...")
    tool = generator.generate_tool(
        name="calculate_floor_area",
        description="Calculate the floor area of a room",
        parameters={
            "length": {"type": "number", "description": "Length in feet"},
            "width": {"type": "number", "description": "Width in feet"}
        },
        reasoning="Need to calculate areas for material estimation",
        llm_client=mock_llm
    )
    
    if tool:
        print(f"\n✓ Tool generated: {tool.name}")
        print(f"  ID: {tool.tool_id}")
        print(f"  Validated: {tool.validated}")
        print(f"\n2. Generated code:")
        print("-" * 70)
        print(tool.code)
        
        if tool.validated:
            print("\n3. Executing generated tool...")
            result = generator.execute_tool(tool.tool_id, {"length": 40, "width": 30})
            print(f"  Result: {result}")
    else:
        print("✗ Tool generation failed")


def demo_transparency_levels():
    """Show different levels of transparency."""
    print("\n\n" + "=" * 70)
    print("TRANSPARENCY LEVELS")
    print("=" * 70)
    
    levels = {
        "Basic": {
            "thoughts": False,
            "tool_gen": False,
            "reflection": False,
            "api_calls": 1
        },
        "Standard": {
            "thoughts": True,
            "tool_gen": False,
            "reflection": False,
            "api_calls": 4
        },
        "Full": {
            "thoughts": True,
            "tool_gen": True,
            "reflection": True,
            "api_calls": 8
        }
    }
    
    for level, config in levels.items():
        print(f"\n{level} Transparency:")
        print(f"  • Thought process: {config['thoughts']}")
        print(f"  • Tool generation: {config['tool_gen']}")
        print(f"  • Self-reflection: {config['reflection']}")
        print(f"  • Estimated API calls: {config['api_calls']}")


async def main():
    """Run all demos."""
    try:
        await demo_transparent_execution()
        await demo_tool_generation()
        demo_transparency_levels()
        
        print("\n\n" + "=" * 70)
        print("All demos complete!")
        print("=" * 70)
        
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
