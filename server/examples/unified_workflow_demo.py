"""
Unified Workflow Demo
=====================
Demonstrates the complete RevitMCP workflow integration.

This shows how all components work together:
1. Hugging Face LLM (or fallback)
2. Hybrid template matching (semantic + keyword)
3. Transparent orchestration (reasoning + tool generation)
4. MCP tool execution
"""

import asyncio
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def demo_workflow_modes():
    """Demo different workflow modes."""
    print("=" * 70)
    print("UNIFIED WORKFLOW MODES DEMO")
    print("=" * 70)
    
    from unified_workflow import get_workflow, WorkflowMode
    
    workflow = await get_workflow()
    
    query = "Create a 40x30 house with 3 bedrooms and 2 bathrooms"
    
    modes = [
        (WorkflowMode.FAST, "Fast"),
        (WorkflowMode.STANDARD, "Standard"),
        (WorkflowMode.FULL, "Full")
    ]
    
    for mode, name in modes:
        print(f"\n{'─' * 70}")
        print(f"Mode: {name}")
        print('─' * 70)
        
        try:
            result = await workflow.process_query(
                query=query,
                mode=mode
            )
            
            print(f"Success: {result.success}")
            print(f"Response: {result.response[:100]}...")
            print(f"Time: {result.execution_time_ms}ms")
            print(f"API Calls: {result.api_calls}")
            print(f"Template Confidence: {result.template_confidence:.3f}")
            
            if result.thought_process:
                print(f"Thought Steps: {len(result.thought_process)}")
            
            if result.generated_tools:
                print(f"Generated Tools: {len(result.generated_tools)}")
                
        except Exception as e:
            print(f"Error: {e}")


async def demo_transparency_levels():
    """Demo transparency features."""
    print("\n\n" + "=" * 70)
    print("TRANSPARENCY LEVELS DEMO")
    print("=" * 70)
    
    from unified_workflow import get_workflow, WorkflowMode
    
    workflow = await get_workflow()
    
    query = "Calculate concrete needed for a 40x30 foundation that's 2 feet thick"
    
    print(f"\nQuery: {query}")
    print("\nThis query might require tool generation...")
    
    result = await workflow.process_query(
        query=query,
        mode=WorkflowMode.FULL  # Full transparency
    )
    
    print(f"\nResult:")
    print(f"  Success: {result.success}")
    print(f"  Provider: {result.provider}")
    print(f"  Model: {result.model}")
    
    # Show thought process
    if result.thought_process:
        print(f"\nThought Process ({len(result.thought_process)} steps):")
        for i, thought in enumerate(result.thought_process, 1):
            step_type = thought.get("step_type", "unknown")
            content = thought.get("thought", "")[:80]
            confidence = thought.get("confidence", 0)
            print(f"  {i}. [{step_type}] {content}... (conf: {confidence:.2f})")
    
    # Show generated tools
    if result.generated_tools:
        print(f"\nGenerated Tools ({len(result.generated_tools)}):")
        for tool in result.generated_tools:
            print(f"  • {tool.get('name')}")
            print(f"    Validated: {tool.get('validated')}")
            print(f"    Description: {tool.get('description', '')[:60]}...")
    
    # Show self-reflection
    if result.self_reflection:
        print(f"\nModel Self-Reflection:")
        print(f"  {result.self_reflection[:200]}...")


async def demo_hybrid_matching():
    """Demo hybrid template matching."""
    print("\n\n" + "=" * 70)
    print("HYBRID TEMPLATE MATCHING DEMO")
    print("=" * 70)
    
    from unified_workflow import get_workflow, WorkflowMode
    
    workflow = await get_workflow()
    
    # These should all match to house/office templates
    test_queries = [
        ("build a 40x30 house", "Direct keywords"),
        ("create a residential building", "Semantic similarity"),
        ("design a workspace", "Synonym matching"),
        ("make a 50 by 40 home", "Varied wording"),
        ("add measurements to everything", "Different phrasing"),
    ]
    
    for query, description in test_queries:
        print(f"\nQuery: \"{query}\"")
        print(f"Type: {description}")
        
        result = await workflow.process_query(
            query=query,
            mode=WorkflowMode.STANDARD
        )
        
        if result.matched_template:
            print(f"  ✓ Matched: {result.matched_template['id']}")
            print(f"    Confidence: {result.matched_template['confidence']}")
            print(f"    Score: {result.matched_template['score']:.3f}")
            print(f"    Params: {result.matched_template['params']}")
        else:
            print(f"  ✗ No template match")


async def demo_api_simulation():
    """Simulate API calls to the workflow endpoints."""
    print("\n\n" + "=" * 70)
    print("API SIMULATION DEMO")
    print("=" * 70)
    
    # Simulate /workflow/process
    print("\n1. POST /workflow/process")
    print("-" * 70)
    
    request = {
        "query": "Create a 40x30 house",
        "mode": "standard",
        "context": {"project_type": "residential"},
        "revit_state": {"current_level": "Level 1"}
    }
    
    print(f"Request: {json.dumps(request, indent=2)}")
    
    # This would be the actual response from the server
    print("\nResponse (simulated):")
    response = {
        "success": True,
        "message": "I'll create a 40x30 house for you.",
        "matched_template": {
            "id": "house_shell",
            "confidence": "high",
            "score": 0.92
        },
        "details": {
            "thoughts": 4,
            "tools_generated": 0,
            "provider": "huggingface"
        }
    }
    print(json.dumps(response, indent=2))
    
    # Simulate /workflow/transparent
    print("\n2. POST /workflow/transparent")
    print("-" * 70)
    
    request = {
        "query": "Calculate foundation concrete",
        "generate_tools": True,
        "enable_reflection": True
    }
    
    print(f"Request: {json.dumps(request, indent=2)}")
    
    print("\nResponse (simulated):")
    response = {
        "success": True,
        "response": "I'll calculate the concrete needed...",
        "generated_tools": [
            {
                "id": "calc_123",
                "name": "calculate_concrete_volume",
                "validated": True
            }
        ],
        "thought_process": [
            {"step_type": "understanding", "thought": "User needs concrete calculation"},
            {"step_type": "planning", "thought": "Calculate volume from dimensions"},
            {"step_type": "tool_generation", "thought": "Created volume calculator"}
        ]
    }
    print(json.dumps(response, indent=2))


async def demo_streaming():
    """Demo streaming workflow execution."""
    print("\n\n" + "=" * 70)
    print("STREAMING EXECUTION DEMO")
    print("=" * 70)
    
    from unified_workflow import get_workflow, WorkflowMode
    
    workflow = await get_workflow()
    
    query = "Design a commercial office building"
    
    print(f"Query: {query}")
    print("\nStreaming updates:")
    print("-" * 70)
    
    update_count = 0
    async for update in workflow.stream_process(query, WorkflowMode.STANDARD):
        data = json.loads(update)
        update_type = data.get("type", "unknown")
        
        if update_type == "status":
            print(f"  ⏳ {data.get('message')}")
        elif update_type == "template_matched":
            print(f"  ✓ Template matched: {data.get('template')}")
        elif update_type == "thought":
            print(f"  💭 {data.get('step')}: {data.get('content', '')[:50]}...")
        elif update_type == "tool_generated":
            print(f"  🔧 Tool generated: {data.get('tool_name')}")
        elif update_type == "complete":
            print(f"  ✅ Complete!")
        
        update_count += 1
        if update_count > 10:  # Limit for demo
            print("  ... (truncated)")
            break


async def demo_workflow_status():
    """Demo workflow status endpoint."""
    print("\n\n" + "=" * 70)
    print("WORKFLOW STATUS DEMO")
    print("=" * 70)
    
    from unified_workflow import get_workflow
    
    workflow = await get_workflow()
    status = workflow.get_status()
    
    print(f"\nWorkflow Status:")
    print(f"  Initialized: {status['initialized']}")
    print(f"  Templates: {status['templates']}")
    print(f"  Available Modes: {', '.join(status['modes'])}")
    
    print(f"\nComponents:")
    for component, available in status['components'].items():
        icon = "✓" if available else "✗"
        print(f"  {icon} {component}")


async def main():
    """Run all demos."""
    try:
        await demo_workflow_modes()
        await demo_transparency_levels()
        await demo_hybrid_matching()
        await demo_api_simulation()
        await demo_streaming()
        await demo_workflow_status()
        
        print("\n\n" + "=" * 70)
        print("ALL DEMOS COMPLETE")
        print("=" * 70)
        
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # Check if unified_workflow is available
    try:
        from unified_workflow import get_workflow
        print("✓ Unified workflow available\n")
    except ImportError as e:
        print(f"✗ Unified workflow not available: {e}")
        print("Make sure all dependencies are installed.\n")
        sys.exit(1)
    
    asyncio.run(main())
