"""
RevitMCP Integration Tests

These tests verify end-to-end workflows with a running Revit instance.

Usage:
    pytest tests/test_integration.py -v              # Run all tests
    pytest tests/test_integration.py -v -k discovery # Run discovery tests only
    pytest tests/test_integration.py -v -k physics   # Run physics tests only
    pytest tests/test_integration.py -v --no-revit   # Run offline tests only

Requirements:
    - Revit 2024+ running with RevitMCP plugin loaded
    - Python environment with pytest installed
    - Server running on localhost:48884
"""

import pytest
import asyncio
import json
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Try to import server functions
try:
    from server import revit_post, revit_get
    REVIT_AVAILABLE = True
except ImportError:
    REVIT_AVAILABLE = False
    revit_post = None
    revit_get = None


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def skip_if_no_revit():
    """Skip test if Revit is not available"""
    if not REVIT_AVAILABLE:
        pytest.skip("Revit connection not available")


# =============================================================================
# TEST 1: CONNECTION & STATUS
# =============================================================================

class TestConnection:
    """Test basic connectivity to Revit"""

    @pytest.mark.asyncio
    async def test_revit_status(self, skip_if_no_revit):
        """Verify Revit is connected and responsive"""
        result = await revit_get("/status")
        assert result is not None
        data = json.loads(result) if isinstance(result, str) else result
        assert "version" in data or "status" in data

    @pytest.mark.asyncio
    async def test_server_manifest(self, skip_if_no_revit):
        """Verify server manifest is available"""
        result = await revit_get("/manifest")
        assert result is not None


# =============================================================================
# TEST 2: DISCOVERY OPERATIONS (Read-Only)
# =============================================================================

class TestDiscovery:
    """Test read-only discovery operations - safe on any model"""

    @pytest.mark.asyncio
    async def test_list_levels(self, skip_if_no_revit):
        """List all levels in the model"""
        result = await revit_get("/levels")
        assert result is not None
        data = json.loads(result) if isinstance(result, str) else result
        # Should return a list (even if empty)
        assert isinstance(data, (list, dict))

    @pytest.mark.asyncio
    async def test_list_views(self, skip_if_no_revit):
        """List all views in the model"""
        result = await revit_get("/views")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_walls(self, skip_if_no_revit):
        """List all walls in the model"""
        result = await revit_get("/walls")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_wall_types(self, skip_if_no_revit):
        """List available wall types"""
        result = await revit_get("/wall-types")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_door_types(self, skip_if_no_revit):
        """List available door types"""
        result = await revit_get("/door-types")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_window_types(self, skip_if_no_revit):
        """List available window types"""
        result = await revit_get("/window-types")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_floor_types(self, skip_if_no_revit):
        """List available floor types"""
        result = await revit_get("/floor-types")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_families(self, skip_if_no_revit):
        """List all loaded families"""
        result = await revit_get("/families")
        assert result is not None

    @pytest.mark.asyncio
    async def test_model_info(self, skip_if_no_revit):
        """Get model information"""
        result = await revit_get("/model-info")
        assert result is not None


# =============================================================================
# TEST 3: PHYSICS ANALYSIS (Calculations Only)
# =============================================================================

class TestPhysicsAnalysis:
    """Test physics analysis tools - calculations only, no Revit changes"""

    @pytest.mark.asyncio
    async def test_analyze_beam_wood(self, skip_if_no_revit):
        """Analyze a typical wood beam"""
        payload = {
            "span_ft": 12.0,
            "tributary_width_ft": 8.0,
            "dead_load_psf": 15.0,
            "live_load_psf": 40.0,
            "material": "wood_spf",
            "depth_in": 9.25,
            "width_in": 3.5
        }
        result = await revit_post("/analyze-beam", payload)
        assert result is not None
        data = json.loads(result) if isinstance(result, str) else result
        assert "status" in data

    @pytest.mark.asyncio
    async def test_analyze_column_wood(self, skip_if_no_revit):
        """Analyze a typical wood column"""
        payload = {
            "height_ft": 9.0,
            "axial_load_lbs": 8000,
            "material": "wood_spf",
            "depth_in": 5.5,
            "width_in": 5.5
        }
        result = await revit_post("/analyze-column", payload)
        assert result is not None

    @pytest.mark.asyncio
    async def test_estimate_fasteners_wall(self, skip_if_no_revit):
        """Estimate fasteners for a wall assembly"""
        payload = {
            "assembly_type": "wall",
            "length_ft": 40.0,
            "height_ft": 9.0
        }
        result = await revit_post("/estimate-fasteners", payload)
        assert result is not None

    @pytest.mark.asyncio
    async def test_estimate_fasteners_floor(self, skip_if_no_revit):
        """Estimate fasteners for a floor assembly"""
        payload = {
            "assembly_type": "floor",
            "length_ft": 40.0,
            "width_ft": 30.0
        }
        result = await revit_post("/estimate-fasteners", payload)
        assert result is not None

    @pytest.mark.asyncio
    async def test_thermal_analysis(self, skip_if_no_revit):
        """Analyze thermal performance of assembly"""
        payload = {
            "assembly_name": "ext_wall_2x6",
            "interior_temp_f": 70.0,
            "exterior_temp_f": 0.0,
            "relative_humidity_pct": 40.0
        }
        result = await revit_post("/analyze-thermal", payload)
        assert result is not None

    @pytest.mark.asyncio
    async def test_heat_loss_calculation(self, skip_if_no_revit):
        """Calculate building heat loss"""
        payload = {
            "climate_zone": 5,
            "floor_area_sqft": 1200.0,
            "wall_area_sqft": 800.0,
            "roof_area_sqft": 1200.0,
            "window_area_sqft": 150.0,
            "volume_cuft": 10800.0
        }
        result = await revit_post("/calculate-heat-loss", payload)
        assert result is not None


# =============================================================================
# TEST 4: TEMPLATE DETECTION
# =============================================================================

class TestTemplates:
    """Test template detection and execution"""

    def test_import_templates(self):
        """Verify templates module can be imported"""
        from templates import detect_template, get_template_names
        assert detect_template is not None
        assert get_template_names is not None

    def test_template_names_available(self):
        """Verify template names list is populated"""
        from templates import get_template_names
        names = get_template_names()
        assert len(names) > 0
        assert isinstance(names, list)

    def test_detect_house_template(self):
        """Test house template detection"""
        from templates import detect_template
        result = detect_template("create a 40x30 house")
        assert result is not None
        assert "plan" in result
        assert "name" in result

    def test_detect_material_schedule_template(self):
        """Test material schedule template detection"""
        from templates import detect_template
        result = detect_template("create a material schedule")
        assert result is not None
        assert "plan" in result

    def test_detect_structural_analysis_template(self):
        """Test structural analysis template detection"""
        from templates import detect_template
        result = detect_template("run structural analysis")
        assert result is not None
        assert "plan" in result

    def test_detect_cd_set_template(self):
        """Test construction document template detection"""
        from templates import detect_template
        result = detect_template("create cd set")
        assert result is not None
        assert "plan" in result

    def test_no_template_for_random_query(self):
        """Verify no template for unrelated query"""
        from templates import detect_template
        result = detect_template("what is the weather today")
        assert result is None


# =============================================================================
# TEST 5: CREATION WORKFLOWS (Modifies Model - Use With Caution)
# =============================================================================

@pytest.mark.slow
class TestCreation:
    """
    Test creation workflows - CAUTION: These modify the model!
    Only run on test models, not production files.
    """

    @pytest.mark.asyncio
    async def test_create_level(self, skip_if_no_revit):
        """Create a new level"""
        payload = {
            "elevation": 100.0,  # High elevation to avoid conflicts
            "name": "Test Level - DELETE ME"
        }
        result = await revit_post("/create-level", payload)
        assert result is not None
        data = json.loads(result) if isinstance(result, str) else result
        # Should have created or returned existing
        assert "status" in data or "id" in data or "level" in str(data).lower()

    @pytest.mark.asyncio
    async def test_create_wall(self, skip_if_no_revit):
        """Create a test wall"""
        payload = {
            "start_point": [1000, 1000, 0],  # Far from origin to avoid conflicts
            "end_point": [1020, 1000, 0],
            "level_name": "Level 1",
            "height": 10.0
        }
        result = await revit_post("/create-wall", payload)
        assert result is not None

    @pytest.mark.asyncio
    async def test_create_floor_plan_view(self, skip_if_no_revit):
        """Create a floor plan view"""
        payload = {
            "level_name": "Level 1",
            "view_name": "Test View - DELETE ME"
        }
        result = await revit_post("/create-floor-plan", payload)
        assert result is not None


# =============================================================================
# TEST 6: ERROR HANDLING
# =============================================================================

class TestErrorHandling:
    """Test error handling and validation"""

    @pytest.mark.asyncio
    async def test_invalid_level_name(self, skip_if_no_revit):
        """Test error when referencing non-existent level"""
        payload = {
            "start_point": [0, 0, 0],
            "end_point": [10, 0, 0],
            "level_name": "NonExistentLevel12345",
            "height": 10.0
        }
        result = await revit_post("/create-wall", payload)
        # Should return error, not crash
        assert result is not None
        data = json.loads(result) if isinstance(result, str) else result
        # Should indicate error
        assert "error" in str(data).lower() or "not found" in str(data).lower()

    @pytest.mark.asyncio
    async def test_invalid_element_id(self, skip_if_no_revit):
        """Test error when referencing non-existent element"""
        payload = {
            "element_id": 999999999
        }
        result = await revit_post("/get-element-parameters", payload)
        # Should return error, not crash
        assert result is not None


# =============================================================================
# TEST 7: BATCH OPERATIONS
# =============================================================================

@pytest.mark.slow
class TestBatchOperations:
    """Test batch creation operations"""

    @pytest.mark.asyncio
    async def test_create_levels_batch(self, skip_if_no_revit):
        """Create multiple levels at once"""
        payload = {
            "levels": [
                {"name": "Batch Test L1", "elevation": 200.0},
                {"name": "Batch Test L2", "elevation": 210.0}
            ]
        }
        result = await revit_post("/create-levels-batch", payload)
        assert result is not None

    @pytest.mark.asyncio
    async def test_create_walls_batch(self, skip_if_no_revit):
        """Create multiple walls at once"""
        payload = {
            "walls": [
                {"start_point": [2000,0,0], "end_point": [2020,0,0], "level_name": "Level 1", "height": 10},
                {"start_point": [2020,0,0], "end_point": [2020,15,0], "level_name": "Level 1", "height": 10}
            ]
        }
        result = await revit_post("/create-walls-batch", payload)
        assert result is not None


# =============================================================================
# TEST 8: TOOL MODULE IMPORTS (Offline)
# =============================================================================

class TestToolModuleImports:
    """Test that all tool modules import correctly - no Revit needed"""

    def test_export_tools_import(self):
        """Verify export_tools module imports"""
        from tools import export_tools
        assert hasattr(export_tools, 'export_dwg')
        assert hasattr(export_tools, 'export_pdf')
        assert hasattr(export_tools, 'export_ifc')

    def test_stair_tools_import(self):
        """Verify stair_tools module imports"""
        from tools import stair_tools
        assert hasattr(stair_tools, 'create_stair_by_run')
        assert hasattr(stair_tools, 'create_railing')
        assert hasattr(stair_tools, 'list_stair_types')

    def test_curtain_wall_tools_import(self):
        """Verify curtain_wall_tools module imports"""
        from tools import curtain_wall_tools
        assert hasattr(curtain_wall_tools, 'create_curtain_wall')
        assert hasattr(curtain_wall_tools, 'add_curtain_grid_line')
        assert hasattr(curtain_wall_tools, 'add_mullion')

    def test_structural_tools_import(self):
        """Verify structural_tools module imports"""
        from tools import structural_tools
        assert hasattr(structural_tools, 'create_beam')
        assert hasattr(structural_tools, 'create_column')
        assert hasattr(structural_tools, 'list_beam_types')

    def test_import_tools_import(self):
        """Verify import_tools module imports"""
        from tools import import_tools
        assert hasattr(import_tools, 'import_cad')
        assert hasattr(import_tools, 'link_cad')
        assert hasattr(import_tools, 'link_point_cloud')

    def test_view_filter_tools_import(self):
        """Verify view_filter_tools module imports"""
        from tools import view_filter_tools
        assert hasattr(view_filter_tools, 'create_rule_filter')
        assert hasattr(view_filter_tools, 'set_category_visibility')
        assert hasattr(view_filter_tools, 'apply_view_template')

    def test_detail_tools_import(self):
        """Verify detail_tools module imports"""
        from tools import detail_tools
        assert hasattr(detail_tools, 'create_detail_line')
        assert hasattr(detail_tools, 'create_filled_region')
        assert hasattr(detail_tools, 'create_drafting_view')

    def test_tool_registry_count(self):
        """Verify expected number of tools are registered"""
        from tools import TOOL_FUNCTIONS
        # Should have at least 250 tools after all additions
        assert len(TOOL_FUNCTIONS) >= 250, f"Expected 250+ tools, got {len(TOOL_FUNCTIONS)}"


# =============================================================================
# TEST 9: VALIDATION MODULE (Offline)
# =============================================================================

class TestValidation:
    """Test input validation functions - no Revit needed"""

    def test_validate_point_list(self):
        """Test point validation with list input"""
        from tools.validation import validate_point
        result = validate_point([10, 20, 30], "test_point")
        assert result == [10.0, 20.0, 30.0]

    def test_validate_point_2d(self):
        """Test point validation with 2D input"""
        from tools.validation import validate_point
        result = validate_point([10, 20], "test_point")
        assert result == [10.0, 20.0, 0.0]

    def test_validate_point_dict(self):
        """Test point validation with dict input"""
        from tools.validation import validate_point
        result = validate_point({"x": 10, "y": 20, "z": 30}, "test_point")
        assert result == [10.0, 20.0, 30.0]

    def test_validate_point_invalid(self):
        """Test point validation rejects invalid input"""
        from tools.validation import validate_point, ValidationError
        with pytest.raises(ValidationError):
            validate_point("not a point", "test_point")

    def test_validate_positive(self):
        """Test positive number validation"""
        from tools.validation import validate_positive
        assert validate_positive(10, "height") == 10.0
        assert validate_positive(0.5, "width") == 0.5

    def test_validate_positive_rejects_negative(self):
        """Test positive validation rejects negative"""
        from tools.validation import validate_positive, ValidationError
        with pytest.raises(ValidationError):
            validate_positive(-5, "height")

    def test_validate_level_name(self):
        """Test level name validation"""
        from tools.validation import validate_level_name
        assert validate_level_name("Level 1") == "Level 1"
        assert validate_level_name("Ground Floor") == "Ground Floor"

    def test_validate_level_name_incomplete(self):
        """Test level name rejects incomplete names"""
        from tools.validation import validate_level_name, ValidationError
        with pytest.raises(ValidationError):
            validate_level_name("Level")  # Too generic

    def test_validate_element_id(self):
        """Test element ID validation"""
        from tools.validation import validate_element_id
        assert validate_element_id(12345) == 12345
        assert validate_element_id("67890") == 67890

    def test_validate_element_id_invalid(self):
        """Test element ID rejects invalid input"""
        from tools.validation import validate_element_id, ValidationError
        with pytest.raises(ValidationError):
            validate_element_id(-1)
        with pytest.raises(ValidationError):
            validate_element_id("not_a_number")

    def test_validate_wall_params(self):
        """Test wall parameter validation"""
        from tools.validation import validate_wall_params
        result = validate_wall_params([0, 0, 0], [10, 0, 0], 10)
        assert "start_point" in result
        assert "end_point" in result
        assert "length" in result
        assert result["length"] == 10.0

    def test_validate_wall_params_zero_length(self):
        """Test wall validation rejects zero-length walls"""
        from tools.validation import validate_wall_params, ValidationError
        with pytest.raises(ValidationError):
            validate_wall_params([0, 0, 0], [0, 0, 0])


# =============================================================================
# TEST 10: NEW TOOL DISCOVERY (Requires Revit)
# =============================================================================

class TestNewToolDiscovery:
    """Test discovery endpoints for new tool categories"""

    @pytest.mark.asyncio
    async def test_list_stair_types(self, skip_if_no_revit):
        """List available stair types"""
        result = await revit_get("/list_stair_types/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_railing_types(self, skip_if_no_revit):
        """List available railing types"""
        result = await revit_get("/list_railing_types/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_curtain_wall_types(self, skip_if_no_revit):
        """List available curtain wall types"""
        result = await revit_get("/list_curtain_wall_types/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_mullion_types(self, skip_if_no_revit):
        """List available mullion types"""
        result = await revit_get("/list_mullion_types/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_beam_types(self, skip_if_no_revit):
        """List available structural beam types"""
        result = await revit_get("/list_beam_types/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_column_types(self, skip_if_no_revit):
        """List available structural column types"""
        result = await revit_get("/list_column_types/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_view_filters(self, skip_if_no_revit):
        """List all view filters"""
        result = await revit_get("/list_view_filters/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_view_templates(self, skip_if_no_revit):
        """List all view templates"""
        result = await revit_get("/list_view_templates/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_line_styles(self, skip_if_no_revit):
        """List available line styles"""
        result = await revit_get("/list_line_styles/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_filled_region_types(self, skip_if_no_revit):
        """List filled region types"""
        result = await revit_get("/list_filled_region_types/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_linked_cad(self, skip_if_no_revit):
        """List linked CAD files"""
        result = await revit_get("/list_linked_cad/")
        assert result is not None

    @pytest.mark.asyncio
    async def test_list_revit_links(self, skip_if_no_revit):
        """List linked Revit models"""
        result = await revit_get("/list_revit_links/")
        assert result is not None


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    # Run with: python -m pytest tests/test_integration.py -v
    pytest.main([__file__, "-v"])
