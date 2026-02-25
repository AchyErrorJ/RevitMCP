"""
Example: Using Hugging Face Models with RevitMCP

This example demonstrates:
1. Testing provider health
2. Generating execution plans with HF models
3. Automatic fallback to LM Studio
4. Tool calling with MCP
"""

import asyncio
import json
import sys
import os

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adaptive_orchestrator import (
    get_adaptive_orchestrator,
    process_natural_language,
    REVIT_TOOL_DEFINITIONS
)


async def test_health_check():
    """Test provider health"""
    print("=" * 60)
    print("Testing Provider Health")
    print("=" * 60)
    
    orchestrator = get_adaptive_orchestrator()
    status = await orchestrator.health_check()
    
    print(f"\nHF Orchestrator Available: {status['hf_orchestrator_available']}")
    print(f"Legacy Available: {status['legacy_available']}")
    
    if 'providers' in status:
        print("\nProvider Status:")
        for provider, info in status.get('providers', {}).items():
            if isinstance(info, dict):
                healthy = info.get('healthy', 'unknown')
                model = info.get('model', 'unknown')
                print(f"  {provider}: {healthy} (model: {model})")
            else:
                print(f"  {provider}: {info}")
    
    return status


async def test_simple_query():
    """Test simple query processing"""
    print("\n" + "=" * 60)
    print("Testing Simple Query")
    print("=" * 60)
    
    query = "Create a 40x30 rectangular building with 4 rooms"
    print(f"\nQuery: {query}")
    
    result = await process_natural_language(
        query=query,
        context={"project_info": "Residential house project"},
        use_tools=True
    )
    
    print(f"\nSuccess: {result.get('success')}")
    print(f"Provider: {result.get('provider')}")
    print(f"Model: {result.get('model')}")
    print(f"Iterations: {result.get('iterations')}")
    
    if result.get('content'):
        print(f"\nResponse:\n{result['content']}")
    
    if result.get('tool_results'):
        print(f"\nTool Calls Executed: {len(result['tool_results'])}")
        for tr in result['tool_results']:
            print(f"  - {tr['tool']}: {tr['arguments']}")
    
    if result.get('error'):
        print(f"\nError: {result['error']}")
    
    return result


async def test_plan_generation():
    """Test plan generation for a template"""
    print("\n" + "=" * 60)
    print("Testing Plan Generation")
    print("=" * 60)
    
    orchestrator = get_adaptive_orchestrator()
    
    template_name = "house_shell"
    variables = {
        "width": 40,
        "depth": 30,
        "wall_type": "Generic - 8\"",
        "height": 10
    }
    
    print(f"\nTemplate: {template_name}")
    print(f"Variables: {json.dumps(variables, indent=2)}")
    
    plan = await orchestrator.generate_plan(
        template_name=template_name,
        variables=variables,
        user_query="Create a house shell with these dimensions"
    )
    
    print(f"\nGenerated Plan ({len(plan)} steps):")
    for i, step in enumerate(plan, 1):
        print(f"  {i}. {step.get('tool')} - {step.get('description', 'No description')}")
        if step.get('parameters'):
            print(f"     Params: {json.dumps(step['parameters'])}")
    
    return plan


async def test_with_tools():
    """Test direct tool calling"""
    print("\n" + "=" * 60)
    print("Testing Direct Tool Calling")
    print("=" * 60)
    
    orchestrator = get_adaptive_orchestrator()
    
    # Register tools
    orchestrator.unified_orchestrator.register_tools(REVIT_TOOL_DEFINITIONS)
    
    system_prompt = """You are RevitMCP, an AI assistant for Autodesk Revit.
Use the available tools to help users create building models.
Always confirm the parameters before creating elements."""
    
    queries = [
        "Create a wall from (0,0) to (20,0) with height 10 feet",
        "What tools are available?",
        "Create a room called 'Living Room' at position (10, 10) with size 15x12"
    ]
    
    for query in queries:
        print(f"\n{'-' * 60}")
        print(f"Query: {query}")
        print('-' * 60)
        
        result = await orchestrator.execute_with_tools(
            user_query=query,
            system_prompt=system_prompt,
            available_tools=REVIT_TOOL_DEFINITIONS
        )
        
        print(f"Provider: {result.get('provider')}")
        print(f"Success: {result.get('success')}")
        
        if result.get('content'):
            print(f"\nResponse:\n{result['content']}")
        
        if result.get('tool_results'):
            print(f"\nTools Called: {len(result['tool_results'])}")
            for tr in result['tool_results']:
                print(f"  - {tr['tool']}: {tr['arguments']}")


async def test_fallback():
    """Test fallback behavior"""
    print("\n" + "=" * 60)
    print("Testing Fallback Behavior")
    print("=" * 60)
    
    orchestrator = get_adaptive_orchestrator()
    
    # Get current status
    status = await orchestrator.health_check()
    print(f"\nInitial Status:")
    print(f"  Active Provider: {orchestrator.unified_orchestrator.active_provider}")
    
    # This will use whatever provider is available
    result = await process_natural_language(
        "What can you help me with in Revit?",
        use_tools=False
    )
    
    print(f"\nUsed Provider: {result.get('provider')}")
    print(f"Response: {result.get('content', 'No response')[:200]}...")


def print_available_tools():
    """Print available tools"""
    print("=" * 60)
    print("Available Revit MCP Tools")
    print("=" * 60)
    
    for tool in REVIT_TOOL_DEFINITIONS:
        func = tool['function']
        print(f"\n{func['name']}")
        print(f"  Description: {func['description']}")
        print(f"  Parameters: {list(func['parameters']['properties'].keys())}")


async def main():
    """Run all examples"""
    print("\n")
    print("=" * 60)
    print("RevitMCP Hugging Face Integration Examples")
    print("=" * 60)
    
    # Show available tools
    print_available_tools()
    
    try:
        # Test health
        await test_health_check()
        
        # Test simple query
        await test_simple_query()
        
        # Test plan generation
        await test_plan_generation()
        
        # Test with tools
        await test_with_tools()
        
        # Test fallback
        await test_fallback()
        
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("Examples Complete")
    print("=" * 60)


if __name__ == "__main__":
    # Check for HF_TOKEN
    if not os.environ.get("HF_TOKEN"):
        print("Warning: HF_TOKEN not set. Hugging Face provider will be unavailable.")
        print("Set it with: $env:HF_TOKEN='your_token'")
    
    asyncio.run(main())
