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
from . import camera_tools
from . import channel_extractor_tools

# 5. Print confirmation
print(f"Tools Package Loaded. Actual Count: {len(TOOL_FUNCTIONS)}")
