# test_doc_workflow.py
# Test documentation automation workflow specifically

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

print("=" * 60)
print("DOCUMENTATION AUTOMATION WORKFLOW TEST")
print("=" * 60)

# Import tools
from tools import TOOL_FUNCTIONS

# Key documentation tools
doc_tools = {
    "auto_dimensions": [],
    "export_tools": [],
    "detail_tools": []
}

# Find relevant tools
for tool_name in TOOL_FUNCTIONS.keys():
    if "auto_dimension" in tool_name.lower():
        doc_tools["auto_dimensions"].append(tool_name)
    elif "export" in tool_name.lower() or "dwg" in tool_name.lower() or "pdf" in tool_name.lower():
        doc_tools["export_tools"].append(tool_name)
    elif "sheet" in tool_name.lower() or "detail" in tool_name.lower():
        doc_tools["detail_tools"].append(tool_name)

# Print findings
print("\nAuto-Dimension Tools (4 expected):")
for tool in sorted(doc_tools["auto_dimensions"]):
    tool_func = TOOL_FUNCTIONS[tool]
    # The tool is a function - need to inspect it differently
    print(f"  ✓ {tool}")

print(f"\nExport Tools (found: {len(doc_tools['export_tools'])}):")
for tool in sorted(doc_tools["export_tools"]):
    print(f"  • {tool}")

print(f"\nDetail/Sheet Tools (found: {len(doc_tools['detail_tools'])}):")
for tool in sorted(doc_tools["detail_tools"])[:20]:  # Limit output
    print(f"  • {tool}")

print("\n" + "=" * 60)
print("TESTING DOCUMENTATION WORKFLOW")
print("=" * 60)

# Test a typical workflow: create → dimension → export
print("\nWorkflow: Create walls → Auto-dimensions → Export to PDF")

workflow_tools = [
    "create_walls_batch",  # Create walls
    "auto_dim_floor_plan",  # Auto-dimension floor plan
    "export_pdf"  # Export to PDF
]

for tool_name in workflow_tools:
    if tool_name in TOOL_FUNCTIONS:
        print(f"\n✓ {tool_name} is available")
    else:
        print(f"\n✗ {tool_name} NOT FOUND - checking alternatives...")
        # Find similar tools
        for available in TOOL_FUNCTIONS.keys():
            if "wall" in available.lower() and "batch" in available.lower():
                print(f"  → Found alternative: {available}")
                break

print("\n" + "=" * 60)
print("STATUS CHECK")
print("=" * 60)
print("\nTo test with live Revit connection:")
print("1. Start the brain server: python server.py")
print("2. Test each tool with real Revit elements")
print("3. Verify outputs match expectations")
print("4. Check for error messages, crashes, or wrong results")

print("\nFix priorities:")
print("1. Auto-dimensions - critical for documentation")
print("2. Export tools - PDF/DWG output")
print("3. Sheet creation - organizing views")
print("4. Error handling - clear messages when things fail")
