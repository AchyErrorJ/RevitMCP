# tools/__init__.py

# 1. Expose the master registry dictionary
from .registry import TOOL_FUNCTIONS

# 2. EXPLICITLY Import modules.
#    This forces the files to run and register their tools.
#    Do NOT use a "for loop" or "importlib" here.

from . import geometry_tools
from . import annotation_tools
from . import data_tools
from . import agent_tools
from . import documentation_tools

# 3. Import Family Editor tools
from . import family_editor_tools

# 4. Import Physics Analysis tools
from . import physics_tools

# 5. Import Camera and Channel Extractor tools
try:
    from . import camera_tools
    print(f"  - camera_tools loaded: 1 tool")
except Exception as e:
    print(f"  - camera_tools FAILED: {e}")

try:
    from . import channel_extractor_tools
    print(f"  - channel_extractor_tools loaded: 4 tools")
except Exception as e:
    print(f"  - channel_extractor_tools FAILED: {e}")

# 6. Import Auto-Dimension tools
try:
    from . import auto_dimensions
    print(f"  - auto_dimensions loaded: 4 tools")
except Exception as e:
    print(f"  - auto_dimensions FAILED: {e}")

# 7. Import Demo Workflow tools
try:
    from . import demo_workflows
    print(f"  - demo_workflows loaded: 3 tools")
except Exception as e:
    print(f"  - demo_workflows FAILED: {e}")

# 8. Print confirmation
print(f"Tools Package Loaded. Actual Count: {len(TOOL_FUNCTIONS)}")
