# test_tools_audit.py
# Systematic audit of all RevitMCP brain server tools

import asyncio
import json
from pathlib import Path
import sys

# Add server to path
sys.path.insert(0, str(Path(__file__).parent))

from tools import TOOL_FUNCTIONS

# Tool categories based on __init__.py
CATEGORIES = {
    "geometry_tools": "Core geometry creation and manipulation",
    "annotation_tools": "Annotation creation and editing",
    "data_tools": "Data extraction and queries",
    "documentation_tools": "Documentation automation (KEY)",
    "export_tools": "Export to DWG, PDF, IFC (14 tools)",
    "auto_dimensions": "Auto-dimension drawings (4 tools)",
    "detail_tools": "Detail lines and drafting (26 tools)",
    "stair_tools": "Stair and railing tools (18 tools)",
    "curtain_wall_tools": "Curtain wall tools (24 tools)",
    "structural_tools": "Structural framing tools (22 tools)",
    "import_tools": "CAD/Image/Point Cloud import (24 tools)",
    "view_filter_tools": "View filter tools (26 tools)",
    "channel_extractor_tools": "Channel extraction for rendering (4 tools)",
    "camera_tools": "Camera tools",
    "family_editor_tools": "Family editor tools"
}

class ToolAuditor:
    """Audit tool for testing all brain server endpoints."""

    def __init__(self):
        self.results = {
            "total_tools": len(TOOL_FUNCTIONS),
            "tested": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": []
        }
        self.tool_list = list(TOOL_FUNCTIONS.keys())

    async def test_tool(self, tool_name: str):
        """Test a single tool (without Revit connection)."""
        try:
            tool_func = TOOL_FUNCTIONS[tool_name]
            tool_def = tool_func.get("tool", tool_name)

            # Check if tool has required parameters
            schema = tool_func.get("inputSchema", {})
            required = schema.get("required", [])

            if required:
                # Tools requiring Revit elements can't be tested offline
                return {
                    "tool": tool_name,
                    "status": "skipped",
                    "reason": "Requires Revit connection"
                }

            # Test basic metadata
            if not tool_func.get("description"):
                return {
                    "tool": tool_name,
                    "status": "warning",
                    "issue": "Missing description"
                }

            return {
                "tool": tool_name,
                "status": "passed",
                "description": tool_func.get("description", ""),
                "category": self._categorize_tool(tool_name)
            }

        except Exception as e:
            return {
                "tool": tool_name,
                "status": "failed",
                "error": str(e)
            }

    def _categorize_tool(self, tool_name: str) -> str:
        """Guess which category a tool belongs to."""
        name_lower = tool_name.lower()

        for category, keywords in {
            "geometry_tools": ["create", "wall", "floor", "roof", "extrusion"],
            "annotation_tools": ["dimension", "tag", "annotation", "text"],
            "auto_dimensions": ["auto_dimension", "auto_dim"],
            "export_tools": ["export", "dwg", "pdf", "ifc", "image"],
            "detail_tools": ["detail", "drafting", "line"],
            "documentation_tools": ["sheet", "schedule", "document", "report"],
            "stair_tools": ["stair", "railing"],
            "curtain_wall_tools": ["curtain_wall", "panel"],
            "structural_tools": ["beam", "column", "brace", "framing"],
            "import_tools": ["import", "cad", "point_cloud", "image"],
            "view_filter_tools": ["view", "filter", "vg"],
            "channel_extractor_tools": ["channel", "depth", "normal", "edge"],
            "camera_tools": ["camera", "view", "orientation"]
        }.items():
            if any(kw in name_lower for kw in keywords):
                return category

        return "uncategorized"

    async def audit_all(self):
        """Run systematic audit of all tools."""
        print("=" * 60)
        print("REVIT MCP TOOL AUDIT")
        print("=" * 60)
        print(f"Total tools to audit: {self.results['total_tools']}")
        print()

        # Group tools by category
        by_category = {}
        for tool_name in self.tool_list:
            category = self._categorize_tool(tool_name)
            if category not in by_category:
                by_category[category] = []
            by_category[category].append(tool_name)

        # Audit by category
        category_results = {}
        for category, tools in sorted(by_category.items()):
            print(f"\n{category}: {len(tools)} tools")
            print("-" * 40)

            for tool_name in tools:
                result = await self.test_tool(tool_name)
                category_results[tool_name] = result

                status = result["status"]
                self.results["tested"] += 1

                if status == "passed":
                    self.results["passed"] += 1
                    print(f"  ✓ {tool_name}")
                elif status == "failed":
                    self.results["failed"] += 1
                    self.results["errors"].append(result)
                    print(f"  ✗ {tool_name}: {result.get('error', 'Unknown error')}")
                elif status == "warning":
                    self.results["passed"] += 1
                    print(f"  ⚠ {tool_name}: {result.get('issue', 'Warning')}")
                else:  # skipped
                    self.results["skipped"] += 1
                    print(f"  ⊘ {tool_name}: {result.get('reason', 'Skipped')}")

        # Print summary
        print("\n" + "=" * 60)
        print("AUDIT SUMMARY")
        print("=" * 60)
        print(f"Total Tools:    {self.results['total_tools']}")
        print(f"Tested:        {self.results['tested']}")
        print(f"Passed:        {self.results['passed']}")
        print(f"Failed:        {self.results['failed']}")
        print(f"Skipped:       {self.results['skipped']}")

        # Save detailed results
        output_file = Path("tool_audit_results.json")
        with open(output_file, "w") as f:
            json.dump({
                "summary": self.results,
                "categories": category_results,
                "errors": self.results["errors"]
            }, f, indent=2)

        print(f"\nDetailed results saved to: {output_file}")

        # Return summary
        return self.results


async def main():
    auditor = ToolAuditor()
    results = await auditor.audit_all()

    # Ask what to do next
    print("\n" + "=" * 60)
    print("NEXT STEPS")
    print("=" * 60)
    print("""
Available actions:
  1. Fix failed tools - Priority: Documentation automation
  2. Add missing descriptions
  3. Test with live Revit connection
  4. Create test suite for regression testing
    """)


if __name__ == "__main__":
    asyncio.run(main())
