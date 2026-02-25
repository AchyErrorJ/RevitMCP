"""
Quick test script for Hugging Face integration
Run this to verify your setup is working
"""

import asyncio
import os
import sys

def check_dependencies():
    """Check if required packages are installed"""
    print("Checking dependencies...")
    
    deps = {
        "huggingface_hub": False,
        "anthropic": False,
        "google.generativeai": False,
        "mcp": False,
    }
    
    for package in deps:
        try:
            __import__(package)
            deps[package] = True
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} (optional)")
    
    return deps


def check_config():
    """Check configuration"""
    print("\nChecking configuration...")
    
    from config import load_config, DEFAULT_CONFIG_PATH
    
    config = load_config()
    provider = config.get('llm_provider', 'not set')
    print(f"  Provider: {provider}")
    
    # Check environment variables
    env_vars = ['HF_TOKEN', 'ANTHROPIC_API_KEY', 'GOOGLE_API_KEY']
    for var in env_vars:
        value = os.environ.get(var)
        if value:
            print(f"  ✓ {var} is set")
        else:
            print(f"  ✗ {var} not set")
    
    # Check HF config
    if 'huggingface' in config:
        hf = config['huggingface']
        print(f"  HF Model: {hf.get('model', 'not set')}")
        print(f"  HF Provider: {hf.get('provider', 'not set')}")
    
    return config


async def test_orchestrator():
    """Test the orchestrator"""
    print("\nTesting orchestrator...")
    
    try:
        from adaptive_orchestrator import get_adaptive_orchestrator
        
        orch = get_adaptive_orchestrator()
        print("  ✓ Orchestrator initialized")
        
        # Health check
        status = await orch.health_check()
        print(f"  HF Available: {status.get('hf_orchestrator_available', False)}")
        print(f"  Legacy Available: {status.get('legacy_available', False)}")
        
        # Test a simple query
        print("\n  Testing simple query...")
        result = await orch.execute_with_tools(
            user_query="Hello, can you help me with Revit?",
            system_prompt="You are RevitMCP, an AI assistant for Revit.",
            available_tools=None
        )
        
        print(f"  Success: {result.get('success')}")
        print(f"  Provider used: {result.get('provider', 'none')}")
        
        if result.get('content'):
            preview = result['content'][:100] + "..." if len(result['content']) > 100 else result['content']
            print(f"  Response preview: {preview}")
        
        return True
        
    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests"""
    print("=" * 60)
    print("RevitMCP Hugging Face Integration Test")
    print("=" * 60)
    
    # Check dependencies
    deps = check_dependencies()
    
    # Check config
    config = check_config()
    
    # Test orchestrator
    success = asyncio.run(test_orchestrator())
    
    print("\n" + "=" * 60)
    if success:
        print("✓ All tests passed!")
    else:
        print("✗ Some tests failed. Check the errors above.")
    print("=" * 60)
    
    # Tips
    print("\nTips:")
    if not os.environ.get('HF_TOKEN'):
        print("  - Set HF_TOKEN environment variable to use Hugging Face")
    if not deps['huggingface_hub']:
        print("  - Install huggingface_hub: pip install huggingface-hub")
    print("  - Run example: python examples/hf_example.py")
    print("  - See HF_SETUP.md for detailed configuration")


if __name__ == "__main__":
    main()
