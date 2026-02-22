"""
RevitMCP UX Coverage Test Suite

Tests the natural language processing, template matching, and tool selection
to identify gaps in user-facing functionality.

Run with: python tests/test_ux_coverage.py
"""

import os
import sys
import json
import re
import io
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
from datetime import datetime

# Fix encoding issues on Windows by redirecting stdout
# This allows the templates.py module to print emojis without crashing
if sys.platform == 'win32':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    except:
        pass  # If this fails, continue anyway

# Add server directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# Try to import the actual modules
try:
    from templates import (
        TEMPLATE_REGISTRY, match_all_templates, get_template,
        ConfidenceLevel, TemplateMatch
    )
    from tools.tool_selector import (
        TOOL_INDEX, select_tools_for_query, get_core_tools,
        TOOL_CATEGORIES
    )
    from slot_filler import (
        QuickCommandParser, SlotParser, TOOL_SLOTS,
        parse_llm_output
    )
    MODULES_LOADED = True
except ImportError as e:
    print(f"[!] Warning: Could not import modules: {e}")
    print("    Running in report-only mode with static analysis...")
    MODULES_LOADED = False
except UnicodeEncodeError as e:
    print(f"[!] Encoding error during import: {e}")
    print("    Running in report-only mode with static analysis...")
    MODULES_LOADED = False

# Try to import the vector matcher (optional)
try:
    from vector_template_matcher import VectorTemplateMatcher, create_matcher_with_defaults
    VECTOR_MATCHER_AVAILABLE = True
except ImportError as e:
    print(f"[!] Vector matcher not available: {e}")
    VECTOR_MATCHER_AVAILABLE = False


# =============================================================================
# TEST DATA - Realistic User Queries
# =============================================================================

TEST_QUERIES = {
    "clear_commands": [
        ("create a 40x30 house", "house_create"),
        ("create a 30x40 house with 3 bedrooms and 2 bathrooms", "house_create"),
        ("generate a 40x30 house", "house_create"),
        ("build a 30x40 building", "house_create"),
        ("make a 40x30 rectangle", "house_create"),
        ("generate floor plan with 3 bedrooms", "room_layout"),
        ("create a floor plan layout", "room_layout"),
        ("add a door to the wall", "door_placement"),
        ("place a door on the wall", "door_placement"),
        ("add door at 10,0", "door_placement"),
        ("place window on wall", "window_placement"),
        ("add a window", "window_placement"),
        ("create a wall from 0,0 to 20,0", "wall_create"),
        ("draw a wall", "wall_create"),
        ("make a wall", "wall_create"),
        ("list all walls", "list_walls"),
        ("show me all walls", "list_walls"),
        ("what walls exist", "list_walls"),
        ("list levels", "list_levels"),
        ("show levels", "list_levels"),
        ("export to pdf", "export_pdf"),
        ("export sheets to pdf", "export_pdf"),
        ("export dwg", "export_dwg"),
        ("create a section view", "create_section"),
        ("make an elevation", "create_elevation"),
        ("create a 3d view", "create_3d"),
        ("auto dimension everything", "auto_dimension"),
        ("dimension all walls", "auto_dimension"),
        ("create a beam between columns", "beam_create"),
        ("add a column", "column_create"),
        ("create structural framing", "beam_create"),
        ("make a floor", "floor_create"),
        ("add a roof", "roof_create"),
        ("create stairs", "stair_create"),
        ("add railing", "railing_create"),
        ("create curtain wall", "curtain_wall_create"),
        ("add mullions", "mullion_add"),
        ("create schedule", "schedule_create"),
        ("create sheet", "sheet_create"),
        ("place view on sheet", "place_view"),
        ("hide elements", "hide_elements"),
        ("isolate elements", "isolate_elements"),
    ],

    "ambiguous_commands": [
        ("create a room", "room_create"),
        ("make a room", "room_create"),
        ("add a room", "room_create"),
        ("build something", "unknown"),
        ("make something", "unknown"),
        ("create a thing", "unknown"),
        ("wall", "wall_create"),  # Too generic
        ("door", "door_placement"),  # Too generic
        ("beam", "beam_create"),  # Too generic
    ],

    "contextual_commands": [
        ("undo that", "undo"),
        ("undo", "undo"),
        ("redo", "redo"),
        ("undo last", "undo"),
        ("repeat that", "repeat"),
        ("do it again", "repeat"),
        ("same as before", "repeat"),
        ("make it bigger", "resize"),
        ("make it smaller", "resize"),
        ("duplicate that", "duplicate"),
        ("copy the wall", "duplicate"),
        ("move it", "move"),
        ("rotate it", "rotate"),
    ],

    "spatial_references": [
        ("put a door there", "door_placement"),
        ("add a window right there", "window_placement"),
        ("place a column here", "column_create"),
        ("put a beam between those", "beam_create"),
        ("move it to the left", "move"),
        ("rotate the wall", "rotate"),
    ],

    "conversational_variants": [
        ("I want a house", "house_create"),
        ("I need to create a house", "house_create"),
        ("can you make a house", "house_create"),
        ("please create a house", "house_create"),
        ("help me build a house", "house_create"),
        ("I'd like a 40x30 house please", "house_create"),
        ("generate me a house", "house_create"),
        ("build a house for me", "house_create"),
    ],

    "typos_and_variations": [
        ("cretae a house", "house_create"),  # typo
        ("mak a wall", "wall_create"),  # typo
        ("creet door", "door_placement"),  # typo
        (" genereate house", "house_create"),  # typo + space
        ("crate wall", "wall_create"),  # typo
    ],
}


# =============================================================================
# QUICK COMMAND TEST PATTERNS
# =============================================================================

QUICK_COMMAND_TESTS = [
    # (input, should_match, expected_output_keyword)
    ("wall 0,0 to 20,0", True, "WALL"),
    ("wall from 0,0 to 20,0", True, "WALL"),
    ("10ft wall", True, "WALL"),
    ("30x40 house", True, "HOUSE"),
    ("30x40 house 3bed 2bath", True, "HOUSE"),
    ("3bed 2bath house", True, "HOUSE"),
    ("door at 10,0", True, "DOOR"),
    ("window at 10,0", True, "WINDOW"),
    ("place a bed at 15,10", True, "FURNITURE"),
    ("list walls", True, "LIST"),
    ("show me all doors", True, "LIST"),
    ("add a door", False, None),  # NOT SUPPORTED - gap!
    ("make a wall", False, None),  # NOT SUPPORTED - gap!
    ("undo", False, None),  # NOT SUPPORTED - gap!
    ("duplicate that", False, None),  # NOT SUPPORTED - gap!
]


# =============================================================================
# TOOL KEYWORD COVERAGE TESTS
# =============================================================================

TOOL_KEYWORD_TESTS = [
    # (query, should_find_tools, expected_tool_names)
    ("create beam", True, ["create_beam"]),
    ("add column", True, ["create_column"]),
    ("export pdf", True, ["export_pdf", "export_sheets_to_pdf"]),
    ("make wall", True, ["create_wall"]),
    ("add door", True, ["place_door"]),
    ("structural analysis", True, ["analyze_beam", "analyze_column"]),
    ("massing study", True, ["create_parametric_model", "generate_massing_variations"]),
    ("curtain wall", True, ["create_curtain_wall"]),
    ("auto dimension", True, ["auto_dimension_all"]),
    ("hide elements", True, ["hide_elements_in_view"]),
    ("isolate walls", True, ["isolate_elements_in_view"]),
    ("create schedule", True, ["create_schedule"]),
    ("export dwg", True, ["export_dwg"]),
    ("section view", True, ["create_section"]),
    ("elevation view", True, ["create_elevation"]),
    ("3d view", True, ["create_3d_view"]),
    ("undo", True, ["undo_last"]),
    ("delete", True, ["delete_elements"]),
    ("move", True, ["move_element", "move_elements"]),
    ("copy", True, ["copy_element", "copy_elements"]),
    ("rotate", True, ["rotate_element"]),
    ("list tools", True, None),  # Should find system info
    ("status", True, None),
    ("help", True, None),
]


# =============================================================================
# HARDCODED PATH DETECTION
# =============================================================================

HARDCODED_PATH_PATTERNS = [
    r'X:\\',
    r'X:/',
    r'C:\\RevitMCP',
    r'@".*:\\',  # @"X:\ or @"C:\ patterns
    r'Path.*=.*".*[A-Z]:\\',  # Path = "X:\..."
]


# =============================================================================
# RESULT CLASSES
# =============================================================================

@dataclass
class TestResult:
    """Result of a single test case"""
    category: str
    input_query: str
    expected_intent: str
    actual_result: str = None
    matched: bool = False
    confidence: float = 0.0
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "category": self.category,
            "input": self.input_query,
            "expected": self.expected_intent,
            "actual": self.actual_result,
            "matched": self.matched,
            "confidence": self.confidence,
            "issues": self.issues
        }


@dataclass
class CoverageReport:
    """Overall coverage report"""
    timestamp: str = ""
    template_coverage: float = 0.0
    template_matched: int = 0
    template_total: int = 0
    quick_command_coverage: float = 0.0
    quick_matched: int = 0
    quick_total: int = 0
    tool_keyword_coverage: float = 0.0
    tool_matched: int = 0
    tool_total: int = 0
    vector_matching_coverage: float = 0.0
    vector_matched: int = 0
    vector_total: int = 0
    hardcoded_paths: List[Dict] = field(default_factory=list)
    test_results: List[TestResult] = field(default_factory=list)
    gaps: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "timestamp": self.timestamp,
            "template_coverage": {
                "percentage": round(self.template_coverage * 100, 1),
                "matched": self.template_matched,
                "total": self.template_total
            },
            "vector_matching_coverage": {
                "percentage": round(self.vector_matching_coverage * 100, 1),
                "matched": self.vector_matched,
                "total": self.vector_total,
                "available": VECTOR_MATCHER_AVAILABLE
            },
            "quick_command_coverage": {
                "percentage": round(self.quick_command_coverage * 100, 1),
                "matched": self.quick_matched,
                "total": self.quick_total,
                "patterns_count": len(QuickCommandParser.PATTERNS) if MODULES_LOADED else "N/A"
            },
            "tool_keyword_coverage": {
                "percentage": round(self.tool_keyword_coverage * 100, 1),
                "matched": self.tool_matched,
                "total": self.tool_total,
                "total_tools": len(TOOL_INDEX) if MODULES_LOADED else "N/A"
            },
            "hardcoded_paths": self.hardcoded_paths,
            "gaps": self.gaps,
            "recommendations": self.recommendations,
            "detailed_results": [r.to_dict() for r in self.test_results[:50]]  # Limit output
        }


# =============================================================================
# TEST FUNCTIONS
# =============================================================================

def test_template_matching() -> Tuple[List[TestResult], List[str]]:
    """Test template matching with various user queries"""
    results = []
    gaps = []

    if not MODULES_LOADED:
        # Return mock results for report generation
        for category, queries in TEST_QUERIES.items():
            for query, expected in queries:
                results.append(TestResult(
                    category=category,
                    input_query=query,
                    expected_intent=expected,
                    actual_result="N/A (modules not loaded)",
                    matched=False,
                    issues=["Modules not loaded - using static analysis"]
                ))
        return results, ["Cannot test template matching - modules not imported"]

    for category, queries in TEST_QUERIES.items():
        for query, expected_intent in queries:
            matches = match_all_templates(query)

            if matches:
                best_match = matches[0]
                matched = best_match.confidence != ConfidenceLevel.LOW
                confidence = best_match.score
                actual = best_match.template_id
            else:
                matched = False
                confidence = 0.0
                actual = None

            # Check if match is reasonable
            issues = []
            if not matched and expected_intent != "unknown":
                issues.append(f"No confident match found for '{query}'")
                gaps.append(f'"{query}" → Expected: {expected_intent}, Got: No match')

            if matched and confidence < 0.5 and expected_intent != "unknown":
                issues.append(f"Low confidence ({confidence:.2f}) for '{query}'")

            results.append(TestResult(
                category=category,
                input_query=query,
                expected_intent=expected_intent,
                actual_result=actual,
                matched=matched,
                confidence=confidence,
                issues=issues
            ))

    return results, gaps


def test_quick_commands() -> Tuple[List[TestResult], List[str]]:
    """Test quick command parser"""
    results = []
    gaps = []

    if not MODULES_LOADED:
        for query, should_match, expected in QUICK_COMMAND_TESTS:
            results.append(TestResult(
                category="quick_commands",
                input_query=query,
                expected_intent=f"Quick command: {expected}" if expected else "No match",
                actual_result="N/A (modules not loaded)",
                matched=False,
                issues=["Modules not loaded"]
            ))
        return results, ["Cannot test quick commands - modules not imported"]

    for query, should_match, expected_keyword in QUICK_COMMAND_TESTS:
        parsed = QuickCommandParser.try_parse(query)

        matched = (parsed is not None) == should_match

        issues = []
        if should_match and parsed is None:
            issues.append(f'Quick command pattern missing for: "{query}"')
            gaps.append(f'Quick command: "{query}" → Not supported (add to QuickCommandParser)')
        elif not should_match and parsed is not None:
            issues.append(f'Unexpected match for: "{query}"')

        # Check if expected keyword is in result
        actual = parsed if parsed else "No match"
        if parsed and expected_keyword and expected_keyword not in parsed.upper():
            issues.append(f'Expected "{expected_keyword}" in result, got: {parsed}')

        results.append(TestResult(
            category="quick_commands",
            input_query=query,
            expected_intent=f"Quick command: {expected_keyword}" if expected_keyword else "No match",
            actual_result=actual[:50] if actual else actual,
            matched=matched,
            confidence=1.0 if matched else 0.0,
            issues=issues
        ))

    return results, gaps


def test_vector_matching() -> Tuple[List[TestResult], List[str]]:
    """Test vector-based template matching using cosine similarity"""
    results = []
    gaps = []

    if not VECTOR_MATCHER_AVAILABLE:
        # Create placeholder results
        for query, expected_intent in TEST_QUERIES.get("clear_commands", [])[:10]:
            results.append(TestResult(
                category="vector_matching",
                input_query=query,
                expected_intent=expected_intent,
                actual_result="N/A (vector matcher not available)",
                matched=False,
                issues=["Vector matcher not installed"]
            ))
        return results, ["Vector matcher not available - install sentence-transformers"]

    print("  [*] Loading vector matcher (first time takes a moment)...")
    try:
        matcher = create_matcher_with_defaults()
        print(f"  [+] Loaded {len(matcher.templates)} vector templates")
    except Exception as e:
        print(f"  [!] Failed to load vector matcher: {e}")
        return results, [f"Vector matcher load failed: {e}"]

    # Map old template IDs to vector template IDs
    id_mapping = {
        "house_create": "house_create",
        "office_create": "office_create",
        "room_layout": "floor_plan_generate",
        "floor_plan": "floor_plan_generate",
        "export_pdf": "export_pdf",
        "export_dwg": "export_dwg",
        "export_ifc": "export_ifc",
        "auto_dimension": "dimension_all",
        "dimension_all": "dimension_all",
        "tag_all": "tag_all",
        "create_section": "create_views",
        "create_elevation": "create_views",
        "create_3d": "create_views",
        "schedule_create": "create_schedule",
        "sheet_create": "create_sheet",
        "list_walls": "status_info",
        "list_levels": "status_info",
        "status": "status_info",
        "foundation_create": "foundation_create",
        # New refinement templates map directly
        "door_place": "door_place",
        "window_placement": "window_place",
        "wall_create": "wall_create",
        "floor_create": "floor_create",
        "roof_create": "roof_create",
        "stair_create": "stair_create",
        "railing_add": "railing_add",
        "curtain_wall_create": "curtain_wall_create",
        "column_place": "column_place",
        "beam_create": "beam_create",
        "delete_elements": "delete_elements",
        "undo_action": "undo_action",
        "room_placement": "room_create",
    }

    # Test with key queries - including new refinement templates
    test_cases = [
        # === GENERATIVE ===
        ("design me a office", "office_create"),
        ("create a house", "house_create"),
        ("make a 40x30 office", "office_create"),
        ("generate a floor plan", "floor_plan_generate"),
        ("create a floor plan layout", "floor_plan_generate"),
        ("build a foundation", "foundation_create"),

        # === EXPORT ===
        ("export to pdf", "export_pdf"),
        ("export sheets to pdf", "export_pdf"),
        ("export dwg", "export_dwg"),

        # === ANNOTATION ===
        ("auto dimension everything", "dimension_all"),
        ("add dimensions", "dimension_all"),
        ("tag all elements", "tag_all"),

        # === REFINEMENT (new templates) ===
        ("add a door", "door_place"),
        ("place a door", "door_place"),
        ("add a window", "window_place"),
        ("place window", "window_place"),
        ("create a wall", "wall_create"),
        ("draw a wall", "wall_create"),
        ("make a floor", "floor_create"),
        ("add stairs", "stair_create"),
        ("create stairs", "stair_create"),
        ("add railing", "railing_add"),
        ("curtain wall", "curtain_wall_create"),
        ("create curtain wall", "curtain_wall_create"),
        ("add a column", "column_place"),
        ("create a beam", "beam_create"),
        ("undo", "undo_action"),
        ("delete elements", "delete_elements"),

        # === VIEWS ===
        ("create a section view", "create_views"),
        ("make an elevation", "create_views"),
        ("create a 3d view", "create_views"),

        # === DOCUMENTATION ===
        ("create schedule", "create_schedule"),
        ("create a door schedule", "create_schedule"),

        # === DISCOVERY ===
        ("what's in the model", "status_info"),
        ("list all walls", "status_info"),
    ]

    for query, expected_template_id in test_cases:
        match = matcher.match(query, threshold=0.4)

        issues = []
        matched = False
        confidence = 0.0
        actual = None

        if match:
            actual = match["template_id"]
            confidence = match["score"]

            # Check if match is correct (allow for ID mapping)
            expected = id_mapping.get(expected_template_id, expected_template_id)
            if actual == expected:
                matched = True
            else:
                issues.append(f"Expected {expected}, got {actual}")
                # Check if expected exists in templates
                if expected not in matcher.templates:
                    gaps.append(f"Vector template: '{expected}' not defined (query: '{query}')")
        else:
            issues.append("No match found (score below threshold)")
            gaps.append(f"Vector matching failed for: '{query}' (threshold too low or template missing)")

        results.append(TestResult(
            category="vector_matching",
            input_query=query,
            expected_intent=expected_template_id,
            actual_result=actual if actual else "No match",
            matched=matched,
            confidence=confidence,
            issues=issues
        ))

    return results, gaps


def test_hybrid_matching() -> Tuple[List[TestResult], List[str]]:
    """Test hybrid template matching (vectors + keyword fallback) from templates.py"""
    results = []
    gaps = []

    if not MODULES_LOADED:
        return results, ["Cannot test hybrid matching - templates module not loaded"]

    print("  [*] Testing hybrid matching (templates.py with vectors)...")

    # Map test expectations to actual template IDs
    id_mapping = {
        "house_create": "house_create",
        "office_create": "office_create",
        "room_layout": "floor_plan_generate",
        "floor_plan": "floor_plan_generate",
        "export_pdf": "export_pdf",
        "export_dwg": "export_dwg",
        "export_ifc": "export_ifc",
        "auto_dimension": "dimension_all",
        "dimension_all": "dimension_all",
        "tag_all": "tag_all",
        "create_section": "create_views",
        "create_elevation": "create_views",
        "create_3d": "create_views",
        "schedule_create": "create_schedule",
        "sheet_create": "create_sheet",
        "list_walls": "status_info",
        "list_levels": "status_info",
        "status": "status_info",
        "foundation_create": "foundation_create",
        # New refinement templates map directly
        "door_place": "door_place",
        "window_placement": "window_place",
        "wall_create": "wall_create",
        "floor_create": "floor_create",
        "roof_create": "roof_create",
        "stair_create": "stair_create",
        "railing_add": "railing_add",
        "curtain_wall_create": "curtain_wall_create",
        "column_place": "column_place",
        "beam_create": "beam_create",
        "delete_elements": "delete_elements",
        "undo_action": "undo_action",
        "room_placement": "room_create",
    }

    test_cases = [
        # === GENERATIVE ===
        ("design me a office", "office_create"),
        ("create a house", "house_create"),
        ("make a 40x30 office", "office_create"),
        ("generate a floor plan", "floor_plan_generate"),
        ("create a floor plan layout", "floor_plan_generate"),
        ("build a foundation", "foundation_create"),

        # === EXPORT ===
        ("export to pdf", "export_pdf"),
        ("export sheets to pdf", "export_pdf"),
        ("export dwg", "export_dwg"),

        # === ANNOTATION ===
        ("auto dimension everything", "dimension_all"),
        ("add dimensions", "dimension_all"),
        ("tag all elements", "tag_all"),

        # === REFINEMENT (new templates) ===
        ("add a door", "door_place"),
        ("place a door", "door_place"),
        ("add a window", "window_place"),
        ("place window", "window_place"),
        ("create a wall", "wall_create"),
        ("draw a wall", "wall_create"),
        ("make a floor", "floor_create"),
        ("add stairs", "stair_create"),
        ("create stairs", "stair_create"),
        ("add railing", "railing_add"),
        ("curtain wall", "curtain_wall_create"),
        ("create curtain wall", "curtain_wall_create"),
        ("add a column", "column_place"),
        ("create a beam", "beam_create"),
        ("undo", "undo_action"),
        ("delete elements", "delete_elements"),

        # === VIEWS ===
        ("create a section view", "create_views"),
        ("make an elevation", "create_views"),
        ("create a 3d view", "create_views"),

        # === DOCUMENTATION ===
        ("create schedule", "create_schedule"),
        ("create a door schedule", "create_schedule"),

        # === DISCOVERY ===
        ("what's in the model", "status_info"),
        ("list all walls", "status_info"),
    ]

    for query, expected_template_id in test_cases:
        try:
            # Import the hybrid matcher
            from templates import match_with_vectors

            matches = match_with_vectors(query)

            issues = []
            matched = False
            confidence = 0.0
            actual = None

            if matches:
                match = matches[0]
                actual = match.template_id
                confidence = match.score

                expected = id_mapping.get(expected_template_id, expected_template_id)
                if actual == expected:
                    matched = True
                else:
                    issues.append(f"Expected {expected}, got {actual}")
            else:
                issues.append("No match found")

            results.append(TestResult(
                category="hybrid_matching",
                input_query=query,
                expected_intent=expected_template_id,
                actual_result=actual if actual else "No match",
                matched=matched,
                confidence=confidence,
                issues=issues
            ))

        except Exception as e:
            results.append(TestResult(
                category="hybrid_matching",
                input_query=query,
                expected_intent=expected_template_id,
                actual_result="Error",
                matched=False,
                issues=[str(e)]
            ))

    return results, gaps


def test_tool_keywords() -> Tuple[List[TestResult], List[str]]:
    """Test tool selector keyword matching"""
    results = []
    gaps = []

    if not MODULES_LOADED:
        for query, should_find, expected_tools in TOOL_KEYWORD_TESTS:
            results.append(TestResult(
                category="tool_keywords",
                input_query=query,
                expected_intent=str(expected_tools),
                actual_result="N/A (modules not loaded)",
                matched=False,
                issues=["Modules not loaded"]
            ))
        return results, ["Cannot test tool keywords - modules not imported"]

    for query, should_find, expected_tools in TOOL_KEYWORD_TESTS:
        tools = select_tools_for_query(query)

        matched = len(tools) > 0

        issues = []
        if should_find and not matched:
            issues.append(f'No tools found for: "{query}"')
            gaps.append(f'Tool keyword: "{query}" → No tools returned')

        # Check if expected tools are in results
        if expected_tools and matched:
            for expected in expected_tools:
                if expected not in tools:
                    issues.append(f'Expected tool "{expected}" not found in: {tools[:5]}')

        results.append(TestResult(
            category="tool_keywords",
            input_query=query,
            expected_intent=str(expected_tools),
            actual_result=str(tools[:5]) if tools else "None",
            matched=matched,
            confidence=1.0 if matched else 0.0,
            issues=issues
        ))

    return results, gaps


def scan_hardcoded_paths() -> List[Dict]:
    """Scan C# files for hardcoded paths"""
    hardcoded_issues = []

    # Files to scan
    scan_files = [
        "RevitMCP_core/App.cs",
        "RevitMCP_core/UI/EnhancerPanel.xaml.cs",
        "RevitMCP_core/UI/ChatPanel.xaml.cs",
    ]

    base_dir = os.path.join(os.path.dirname(__file__), "../..")

    for file_path in scan_files:
        full_path = os.path.join(base_dir, file_path)
        if not os.path.exists(full_path):
            continue

        with open(full_path, 'r', encoding='utf-8') as f:
            content = f.read()
            lines = content.split('\n')

        for line_no, line in enumerate(lines, 1):
            for pattern in HARDCODED_PATH_PATTERNS:
                if re.search(pattern, line, re.IGNORECASE):
                    # Skip comments
                    stripped = line.strip()
                    if stripped.startswith('//') or stripped.startswith('/*'):
                        continue

                    hardcoded_issues.append({
                        "file": file_path,
                        "line": line_no,
                        "content": line.strip()[:80],
                        "pattern": pattern
                    })

    return hardcoded_issues


# =============================================================================
# REPORT GENERATION
# =============================================================================

def generate_report() -> CoverageReport:
    """Generate complete coverage report"""
    report = CoverageReport()
    report.timestamp = datetime.now().isoformat()

    print("=" * 70)
    print("RevitMCP UX Coverage Test Suite")
    print("=" * 70)
    print(f"Running tests at: {report.timestamp}")
    print()

    # Test template matching
    print("[*] Testing Template Matching...")
    template_results, template_gaps = test_template_matching()
    report.test_results.extend(template_results)
    report.gaps.extend(template_gaps)

    if template_results:
        matched = sum(1 for r in template_results if r.matched and r.expected_intent != "unknown")
        total = len([r for r in template_results if r.expected_intent != "unknown"])
        report.template_matched = matched
        report.template_total = total
        report.template_coverage = matched / total if total > 0 else 0
        print(f"  [+] Template Coverage: {matched}/{total} ({report.template_coverage*100:.1f}%)")
    else:
        print("  [!] No template results (modules not loaded)")

    # Test quick commands
    print("[*] Testing Quick Command Parser...")
    quick_results, quick_gaps = test_quick_commands()
    report.test_results.extend(quick_results)
    report.gaps.extend(quick_gaps)

    if quick_results:
        matched = sum(1 for r in quick_results if r.matched)
        total = len(quick_results)
        report.quick_matched = matched
        report.quick_total = total
        report.quick_command_coverage = matched / total if total > 0 else 0
        print(f"  [+] Quick Command Coverage: {matched}/{total} ({report.quick_command_coverage*100:.1f}%)")
    else:
        print("  [!] No quick command results (modules not loaded)")

    # Test tool keywords
    print("[*] Testing Tool Keyword Selector...")
    tool_results, tool_gaps = test_tool_keywords()
    report.test_results.extend(tool_results)
    report.gaps.extend(tool_gaps)

    if tool_results:
        matched = sum(1 for r in tool_results if r.matched)
        total = len(tool_results)
        report.tool_matched = matched
        report.tool_total = total
        report.tool_keyword_coverage = matched / total if total > 0 else 0
        print(f"  [+] Tool Keyword Coverage: {matched}/{total} ({report.tool_keyword_coverage*100:.1f}%)")
    else:
        print("  [!] No tool keyword results (modules not loaded)")

    # Test vector-based matching
    print("[*] Testing Vector-based Template Matching...")
    vector_results, vector_gaps = test_vector_matching()
    report.test_results.extend(vector_results)
    report.gaps.extend(vector_gaps)

    if vector_results:
        matched = sum(1 for r in vector_results if r.matched)
        total = len(vector_results)
        report.vector_matched = matched
        report.vector_total = total
        report.vector_matching_coverage = matched / total if total > 0 else 0
        print(f"  [+] Vector Matching Coverage: {matched}/{total} ({report.vector_matching_coverage*100:.1f}%)")
    else:
        print("  [!] No vector matching results")

    # Test hybrid matching (templates.py with vectors)
    print("[*] Testing Hybrid Matching (templates.py + vectors)...")
    hybrid_results, hybrid_gaps = test_hybrid_matching()
    report.test_results.extend(hybrid_results)
    report.gaps.extend(hybrid_gaps)

    if hybrid_results:
        matched = sum(1 for r in hybrid_results if r.matched)
        total = len(hybrid_results)
        print(f"  [+] Hybrid Matching Coverage: {matched}/{total} ({matched/total*100:.1f}%)")
    else:
        print("  [!] No hybrid matching results")

    # Scan for hardcoded paths
    print("[*] Scanning for Hardcoded Paths...")
    hardcoded = scan_hardcoded_paths()
    report.hardcoded_paths = hardcoded
    if hardcoded:
        print(f"  [!] Found {len(hardcoded)} hardcoded path(s)")
        for issue in hardcoded[:5]:  # Show first 5
            print(f"    - {issue['file']}:{issue['line']}")
    else:
        print("  [+] No hardcoded paths found")

    # Generate recommendations
    print("\n[*] Generating Recommendations...")
    report.recommendations = generate_recommendations(report)

    return report


def generate_recommendations(report: CoverageReport) -> List[str]:
    """Generate recommendations based on test results"""
    recommendations = []

    # Template coverage recommendations
    if report.template_coverage < 0.7:
        recommendations.append(
            f"[!] Template coverage is low ({report.template_coverage*100:.1f}%). "
            "Add more trigger variations to templates."
        )

    # Quick command recommendations
    if report.quick_command_coverage < 0.5:
        recommendations.append(
            f"[!] Quick command coverage is low ({report.quick_command_coverage*100:.1f}%). "
            "Add more regex patterns to QuickCommandParser."
        )

    # Hardcoded paths
    if report.hardcoded_paths:
        recommendations.append(
            f"[!] CRITICAL: Found {len(report.hardcoded_paths)} hardcoded path(s). "
            "Replace with Assembly.GetExecutingAssembly().Location() for production."
        )

    # Common gaps
    low_confidence = [r for r in report.test_results if r.confidence > 0 and r.confidence < 0.5]
    if len(low_confidence) > 5:
        recommendations.append(
            f"[!] {len(low_confidence)} queries returned low confidence. "
            "Consider adding more trigger keywords."
        )

    # Contextual commands
    contextual_gaps = [g for g in report.gaps if "undo" in g.lower() or "repeat" in g.lower() or "duplicate" in g.lower()]
    if contextual_gaps:
        recommendations.append(
            "[i] Contextual commands (undo, repeat, duplicate) not supported. "
            "Add to QuickCommandParser or implement context tracking."
        )

    # Spatial references
    spatial_gaps = [g for g in report.gaps if "there" in g.lower() or "here" in g.lower()]
    if spatial_gaps:
        recommendations.append(
            "[i] Spatial references ('there', 'here') not supported. "
            "This requires selection context tracking."
        )

    return recommendations


def print_report(report: CoverageReport):
    """Print formatted report to console"""
    print()
    print("=" * 70)
    print("UX COVERAGE REPORT")
    print("=" * 70)
    print()

    # Summary
    print("[*] SUMMARY")
    print("-" * 70)
    print(f"Template Matching:    {report.template_coverage*100:5.1f}%  ({report.template_matched}/{report.template_total} matched)")
    print(f"Vector Matching:      {report.vector_matching_coverage*100:5.1f}%  ({report.vector_matched}/{report.vector_total} matched)")
    print(f"Quick Commands:       {report.quick_command_coverage*100:5.1f}%  ({report.quick_matched}/{report.quick_total} matched)")
    print(f"Tool Keywords:        {report.tool_keyword_coverage*100:5.1f}%  ({report.tool_matched}/{report.tool_total} matched)")
    print()

    # Show improvement
    if report.template_coverage > 0 and report.vector_matching_coverage > 0:
        improvement = ((report.vector_matching_coverage - report.template_coverage) / report.template_coverage) * 100
        print(f"[*] Vector matching is {improvement:+.0f}% better than keyword matching")
        print()

    # Hardcoded paths
    if report.hardcoded_paths:
        print("[!] HARDCODED PATHS (Production Blockers)")
        print("-" * 70)
        for issue in report.hardcoded_paths:
            print(f"  {issue['file']}:{issue['line']}")
            print(f"    {issue['content']}")
        print()

    # Gaps
    if report.gaps:
        print("[!] IDENTIFIED GAPS")
        print("-" * 70)
        for gap in report.gaps[:20]:  # Show first 20
            print(f"  • {gap}")
        if len(report.gaps) > 20:
            print(f"  ... and {len(report.gaps) - 20} more")
        print()

    # Recommendations
    if report.recommendations:
        print("[*] RECOMMENDATIONS")
        print("-" * 70)
        for rec in report.recommendations:
            print(f"  {rec}")
        print()

    # Detailed failures
    failures = [r for r in report.test_results if r.issues]
    if failures:
        print("[*] DETAILED FAILURES")
        print("-" * 70)
        for result in failures[:15]:  # Show first 15
            print(f"  [{result.category}] \"{result.input_query}\"")
            for issue in result.issues:
                print(f"    - {issue}")
        if len(failures) > 15:
            print(f"  ... and {len(failures) - 15} more failures")
        print()

    print("=" * 70)


def save_json_report(report: CoverageReport, output_path: str = None):
    """Save report to JSON file"""
    if output_path is None:
        output_path = os.path.join(
            os.path.dirname(__file__),
            f"ux_coverage_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )

    with open(output_path, 'w') as f:
        json.dump(report.to_dict(), f, indent=2)

    print(f"[*] Report saved to: {output_path}")
    return output_path


# =============================================================================
# MAIN ENTRY
# =============================================================================

def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="RevitMCP UX Coverage Test Suite")
    parser.add_argument("--json", action="store_true", help="Output JSON only")
    parser.add_argument("--output", "-o", help="Output file path for JSON report")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    args = parser.parse_args()

    # Generate report
    report = generate_report()

    # Print or export
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print_report(report)

    # Save JSON if requested
    if args.output or not args.json:
        save_json_report(report, args.output)

    # Exit code based on critical issues
    if report.hardcoded_paths:
        return 1  # Critical: hardcoded paths
    elif report.template_coverage < 0.5:
        return 2  # Warning: low coverage
    else:
        return 0


if __name__ == "__main__":
    sys.exit(main())
