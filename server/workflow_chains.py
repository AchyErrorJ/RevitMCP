"""
Workflow Chaining System for Revit MCP
=======================================
Detects compound intents from natural language and chains existing templates
together into multi-phase execution with variable persistence.

Insert order in orchestrator pipeline:
  QBD -> Direct Command -> Discovery -> WORKFLOW CHAIN -> Single Template -> LLM -> Fallback
"""

import re
from typing import Dict, List, Any, Optional
import templates


# =============================================================================
# CHAIN DEFINITIONS
# =============================================================================

WORKFLOW_CHAINS = [
    {
        "name": "Build & Document House",
        "description": "Create house structure, then dimension, tag, and annotate",
        "phases": [
            {"key": "house",     "synthetic_query": None,                    "required": True,  "label": "Creating structure"},
            {"key": "dimension", "synthetic_query": "dimension all walls",   "required": True,  "label": "Adding dimensions"},
            {"key": "tagging",   "synthetic_query": "tag everything",        "required": True,  "label": "Tagging elements"},
            {"key": "annotation","synthetic_query": "annotate floor plan",   "required": False, "label": "Creating annotations"},
        ],
        "triggers": [
            r"(?:create|build|make)\s+(?:a\s+)?(?:house|building|structure)\s+(?:and|then|&)\s+(?:document|annotate|dimension|tag)",
            r"(?:house|building)\s+with\s+(?:full\s+)?documentation",
        ],
        "keyword_groups": [
            ["house", "building", "structure"],
            ["document", "dimension", "tag", "annotate"],
        ],
    },
    {
        "name": "Document Floor",
        "description": "Dimension, tag, and create schedule for existing floor",
        "phases": [
            {"key": "dimension", "synthetic_query": "dimension all walls",        "required": True,  "label": "Adding dimensions"},
            {"key": "tagging",   "synthetic_query": "tag everything",             "required": True,  "label": "Tagging elements"},
            {"key": "material_schedule", "synthetic_query": "create material schedule", "required": False, "label": "Creating schedule"},
        ],
        "triggers": [
            r"document\s+(?:the\s+)?(?:entire\s+)?(?:floor|level|plan)",
            r"(?:full|complete)\s+(?:floor|level)\s+documentation",
            r"(?:dimension|annotate)\s+(?:and|&)\s+(?:tag|label)\s+(?:the\s+)?(?:floor|level|everything)",
        ],
        "keyword_groups": [
            ["document", "dimension", "annotate"],
            ["floor", "level", "plan"],
        ],
    },
    {
        "name": "Create & Setup Rooms",
        "description": "Create rooms, add dimensions, tags, and room schedule",
        "phases": [
            {"key": "room_creation", "synthetic_query": "create rooms auto detect", "required": True,  "label": "Creating rooms"},
            {"key": "dimension",     "synthetic_query": "dimension all rooms",      "required": True,  "label": "Dimensioning rooms"},
            {"key": "tagging",       "synthetic_query": "tag all rooms",            "required": True,  "label": "Tagging rooms"},
            {"key": "room_finish_schedule", "synthetic_query": "create room finish schedule", "required": False, "label": "Creating room schedule"},
        ],
        "triggers": [
            r"(?:create|add|place)\s+rooms?\s+(?:and|then|&)\s+(?:document|dimension|tag|set\s*up)",
            r"(?:setup|set\s+up)\s+(?:all\s+)?rooms",
        ],
        "keyword_groups": [
            ["room", "rooms"],
            ["document", "dimension", "tag", "setup", "set up", "schedule"],
        ],
    },
    {
        "name": "Build House & CD Set",
        "description": "Create house structure then generate full construction document set",
        "phases": [
            {"key": "house",  "synthetic_query": None,                          "required": True,  "label": "Creating structure"},
            {"key": "cd_set", "synthetic_query": "create construction document set", "required": True,  "label": "Generating CD set"},
        ],
        "triggers": [
            r"(?:create|build|make)\s+(?:a\s+)?(?:house|building)\s+(?:and|then|with|&)\s+(?:cd|construction\s+doc|drawing\s+set)",
            r"(?:house|building)\s+(?:with|and)\s+(?:full\s+)?(?:cd\s+set|construction\s+documents|drawings)",
        ],
        "keyword_groups": [
            ["house", "building", "structure"],
            ["cd set", "construction document", "drawing set", "documentation package"],
        ],
    },
    {
        "name": "Interior Fitout & Documentation",
        "description": "Create interior layout then dimension and tag",
        "phases": [
            {"key": "interior_fitout", "synthetic_query": None,                    "required": True,  "label": "Creating interior layout"},
            {"key": "dimension",       "synthetic_query": "dimension all walls",   "required": True,  "label": "Adding dimensions"},
            {"key": "tagging",         "synthetic_query": "tag everything",        "required": True,  "label": "Tagging elements"},
        ],
        "triggers": [
            r"(?:fit\s*out|fitout|interior\s+layout)\s+(?:and|then|&)\s+(?:document|dimension|tag|annotate)",
            r"(?:interior|partition)\s+(?:with|and)\s+(?:full\s+)?documentation",
        ],
        "keyword_groups": [
            ["fit out", "fit-out", "fitout", "interior layout", "partition"],
            ["document", "dimension", "tag", "annotate"],
        ],
    },
]


# =============================================================================
# DETECTION
# =============================================================================

def detect_workflow_chain(user_query: str) -> Optional[Dict]:
    """
    Detect if a user query matches a workflow chain.
    Uses dual strategy: regex triggers first, then keyword group matching.
    Returns the chain definition dict or None.
    """
    query_lower = user_query.lower().strip()

    # Strategy 1: Regex triggers (high confidence)
    for chain in WORKFLOW_CHAINS:
        for pattern in chain["triggers"]:
            if re.search(pattern, query_lower):
                print(f"   🔗 Workflow chain detected (regex): {chain['name']}")
                return chain

    # Strategy 2: Keyword groups (must match ALL groups)
    for chain in WORKFLOW_CHAINS:
        groups = chain["keyword_groups"]
        all_groups_matched = True
        for group in groups:
            if not any(kw in query_lower for kw in group):
                all_groups_matched = False
                break
        if all_groups_matched:
            print(f"   🔗 Workflow chain detected (keywords): {chain['name']}")
            return chain

    return None


# =============================================================================
# COMPILATION
# =============================================================================

def compile_chain_plan(chain: Dict, user_query: str, discovery_data: Dict, executor) -> Optional[List[Dict]]:
    """
    Compile a chain into a list of phase dicts, each containing the template plan.
    Calls existing detect_X_template() functions from templates.py.

    Returns list of phase dicts:
      [{"key": ..., "label": ..., "required": ..., "plan": [steps...]}, ...]
    or None if no required phase could be compiled.
    """
    compiled_phases = []
    query_lower = user_query.lower()
    variables = executor.variables if executor else {}

    for phase in chain["phases"]:
        key = phase["key"]
        synthetic = phase["synthetic_query"]

        # Use original query for first phase (preserves user dimensions/options),
        # synthetic query for subsequent phases
        phase_query = query_lower if synthetic is None else synthetic

        # Call the existing detect_X_template function
        detect_func = getattr(templates, f"detect_{key}_template", None)
        if detect_func is None:
            print(f"   ⚠️ No detect function for template '{key}'")
            if phase["required"]:
                return None
            continue

        try:
            template_result = detect_func(phase_query, variables)
        except TypeError:
            # Some detect functions don't accept variables param
            try:
                template_result = detect_func(phase_query)
            except Exception as e:
                print(f"   ⚠️ Template detection error for '{key}': {e}")
                template_result = None

        if template_result is None:
            print(f"   ⚠️ Phase '{key}' template returned None (query: '{phase_query[:40]}')")
            if phase["required"]:
                print(f"   ❌ Required phase '{key}' failed to compile - aborting chain")
                return None
            continue

        plan_steps = template_result.get("plan", [])
        if not plan_steps:
            print(f"   ⚠️ Phase '{key}' has empty plan")
            if phase["required"]:
                return None
            continue

        compiled_phases.append({
            "key": key,
            "label": phase["label"],
            "required": phase["required"],
            "plan": plan_steps,
            "template_name": template_result.get("name", key),
        })
        print(f"   ✅ Phase '{key}' compiled: {len(plan_steps)} steps")

    if not compiled_phases:
        return None

    return compiled_phases


# =============================================================================
# EXECUTION
# =============================================================================

def execute_chain(compiled_phases: List[Dict], executor, discovery_data: Dict) -> Dict:
    """
    Execute compiled chain phases sequentially using the same PlanExecutor instance.
    Variables persist across phases (key design point).

    Returns dict with:
      - chain_name: str
      - phases: list of phase results
      - total_phases / completed / skipped / failed counts
      - results: combined step results for format_results_for_chat compatibility
      - variables: final variable state
    """
    if discovery_data:
        executor._populate_variables_from_discovery(discovery_data)

    phase_results = []
    all_step_results = []
    completed = 0
    skipped = 0
    failed = 0

    for i, phase in enumerate(compiled_phases):
        phase_num = i + 1
        total = len(compiled_phases)
        print(f"\n{'='*60}")
        print(f"🔗 Phase {phase_num}/{total}: {phase['label']}")
        print(f"   Template: {phase['template_name']} ({len(phase['plan'])} steps)")
        print(f"{'='*60}")

        try:
            # Execute phase plan using the SAME executor (variables persist)
            result = executor.execute_plan(phase["plan"])

            step_results = result.get("results", [])
            phase_success = result.get("success", False)

            # Check if any step actually failed
            if not phase_success and phase["required"]:
                print(f"   ❌ Required phase '{phase['key']}' failed")
                phase_results.append({
                    "key": phase["key"],
                    "label": phase["label"],
                    "status": "failed",
                    "results": step_results,
                })
                all_step_results.extend(step_results)
                failed += 1
                # Halt on required phase failure
                for remaining in compiled_phases[i+1:]:
                    phase_results.append({
                        "key": remaining["key"],
                        "label": remaining["label"],
                        "status": "skipped",
                        "results": [],
                    })
                    skipped += 1
                break
            elif not phase_success:
                print(f"   ⚠️ Optional phase '{phase['key']}' failed, continuing")
                phase_results.append({
                    "key": phase["key"],
                    "label": phase["label"],
                    "status": "failed",
                    "results": step_results,
                })
                all_step_results.extend(step_results)
                failed += 1
                continue

            # Success
            print(f"   ✅ Phase '{phase['key']}' completed ({len(step_results)} steps)")
            phase_results.append({
                "key": phase["key"],
                "label": phase["label"],
                "status": "done",
                "results": step_results,
            })
            all_step_results.extend(step_results)
            completed += 1

        except Exception as e:
            print(f"   ❌ Phase '{phase['key']}' exception: {e}")
            phase_results.append({
                "key": phase["key"],
                "label": phase["label"],
                "status": "failed",
                "error": str(e),
                "results": [],
            })
            failed += 1
            if phase["required"]:
                for remaining in compiled_phases[i+1:]:
                    phase_results.append({
                        "key": remaining["key"],
                        "label": remaining["label"],
                        "status": "skipped",
                        "results": [],
                    })
                    skipped += 1
                break

    print(f"\n🔗 Chain complete: {completed} done, {failed} failed, {skipped} skipped")

    return {
        "phases": phase_results,
        "total_phases": len(compiled_phases),
        "completed": completed,
        "skipped": skipped,
        "failed": failed,
        "results": all_step_results,
        "variables": dict(executor.variables),
    }
