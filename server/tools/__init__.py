# tools/__init__.py

# 1. Expose the master registry dictionary
from tools.registry import TOOL_FUNCTIONS

# 2. EXPLICITLY Import modules.
#    This forces the files to run and register their tools.
#    Do NOT use a "for loop" or "importlib" here.

from tools import geometry_tools
from tools import annotation_tools
from tools import data_tools
from tools import agent_tools
from tools import documentation_tools

# 3. Import Family Editor tools
from tools import family_editor_tools

# 4. Import Physics Analysis tools
from tools import physics_tools

# 5. Import Camera and Channel Extractor tools
try:
    from tools import camera_tools
    print(f"  - camera_tools loaded: 1 tool")
except Exception as e:
    print(f"  - camera_tools FAILED: {e}")

try:
    from tools import channel_extractor_tools
    print(f"  - channel_extractor_tools loaded: 4 tools")
except Exception as e:
    print(f"  - channel_extractor_tools FAILED: {e}")

# 6. Import Auto-Dimension tools
try:
    from tools import auto_dimensions
    print(f"  - auto_dimensions loaded: 4 tools")
except Exception as e:
    print(f"  - auto_dimensions FAILED: {e}")

# 6b. Import Multi-Pass Auto-Dimension tools (reference planes)
try:
    from tools import auto_dimensions_refplane
    print(f"  - auto_dimensions_refplane loaded: 4 tools (multi-pass)")
except Exception as e:
    print(f"  - auto_dimensions_refplane FAILED: {e}")

# 6c. Import QBD Layout Maker (replaces old interior layout tools)
try:
    from tools import qbd_layout_maker
    print(f"  - qbd_layout_maker loaded: 3 tools (QBD-based)")
except Exception as e:
    print(f"  - qbd_layout_maker FAILED: {e}")

# 7. Import Demo Workflow tools
try:
    from tools import demo_workflows
    print(f"  - demo_workflows loaded: 3 tools")
except Exception as e:
    print(f"  - demo_workflows FAILED: {e}")

# 8. Import Export tools (DWG, PDF, IFC, images)
try:
    from tools import export_tools
    print(f"  - export_tools loaded: 14 tools")
except Exception as e:
    print(f"  - export_tools FAILED: {e}")

# 9. Import Stair and Railing tools
try:
    from tools import stair_tools
    print(f"  - stair_tools loaded: 18 tools")
except Exception as e:
    print(f"  - stair_tools FAILED: {e}")

# 10. Import Curtain Wall tools
try:
    from tools import curtain_wall_tools
    print(f"  - curtain_wall_tools loaded: 24 tools")
except Exception as e:
    print(f"  - curtain_wall_tools FAILED: {e}")

# 11. Import Structural Framing tools (beams, columns, braces)
try:
    from tools import structural_tools
    print(f"  - structural_tools loaded: 22 tools")
except Exception as e:
    print(f"  - structural_tools FAILED: {e}")

# 12. Import CAD/Image/Point Cloud import tools
try:
    from tools import import_tools
    print(f"  - import_tools loaded: 24 tools")
except Exception as e:
    print(f"  - import_tools FAILED: {e}")

# 13. Import View Filter and VG Override tools
try:
    from tools import view_filter_tools
    print(f"  - view_filter_tools loaded: 26 tools")
except Exception as e:
    print(f"  - view_filter_tools FAILED: {e}")

# 14. Import Detail Line and Drafting tools
try:
    from tools import detail_tools
    print(f"  - detail_tools loaded: 26 tools")
except Exception as e:
    print(f"  - detail_tools FAILED: {e}")

# 15. Import Smart Tool Selector (for local LLM mode)
try:
    from tools import tool_selector
    print(f"  - tool_selector loaded: 3 tools")
except Exception as e:
    print(f"  - tool_selector FAILED: {e}")

# 16. Import Memory Tools (for LLM context management)
try:
    from . import memory_tools
except Exception as e:
    print(f"  - memory_tools FAILED: {e}")

# 17. Import Generative Massing tools
try:
    from . import massing_tools
    print(f"  - massing_tools loaded: 15 tools")
except Exception as e:
    print(f"  - massing_tools FAILED: {e}")

# 18. Print confirmation
print(f"Tools Package Loaded. Actual Count: {len(TOOL_FUNCTIONS)}")
