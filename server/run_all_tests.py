# run_all_tests.py
import asyncio
import sys

# ------------------------------------------------------------------
# 1. SETUP: Import your network functions
# ------------------------------------------------------------------
try:
    from server import revit_post, revit_get
except ImportError:
    print("❌ Could not import network functions from server.py")
    sys.exit(1)

# ------------------------------------------------------------------
# 2. SETUP: Import the tool modules you want to test
#    (Add more lines here as you test more files)
# ------------------------------------------------------------------
from tools.level_creation_tools import register_tools as reg_levels
from tools.
# from tools.walls_tools import register_tools as reg_walls (Uncomment when ready)

# ------------------------------------------------------------------
# 3. CONFIG: Define your checklist
# ------------------------------------------------------------------
TEST_CASES = [
    {'tool_name': 'load_architect_tools', 'inputs': {}, 'description': 'Auto-generated test for load_architect_tools'},
    {'tool_name': 'load_manager_tools', 'inputs': {}, 'description': 'Auto-generated test for load_manager_tools'},
    {'tool_name': 'load_mep_tools', 'inputs': {}, 'description': 'Auto-generated test for load_mep_tools'},
    {'tool_name': 'create_dimension', 'inputs': {'element_ids': 10, 'start_point': 15.5, 'end_point': 15.5, 'view_id': 10}, 'description': 'Auto-generated test for create_dimension'},
    {'tool_name': 'create_text_note', 'inputs': {'text': 'Test-text', 'point': 15.5, 'view_id': 10}, 'description': 'Auto-generated test for create_text_note'},
    {'tool_name': 'create_text_notes_batch', 'inputs': {'notes': 'Test-notes'}, 'description': 'Auto-generated test for create_text_notes_batch'},
    {'tool_name': 'create_tag', 'inputs': {'element_id': 10, 'point': 15.5, 'view_id': 10}, 'description': 'Auto-generated test for create_tag'},
    {'tool_name': 'create_tags_batch', 'inputs': {'tags': 'Test-tags'}, 'description': 'Auto-generated test for create_tags_batch'},
    {'tool_name': 'create_grids_batch', 'inputs': {'grids': 'Test-grids'}, 'description': 'Auto-generated test for create_grids_batch'},
    {'tool_name': 'create_reference_plane', 'inputs': {'start_point': 15.5, 'end_point': 15.5, 'name': 'Test-name', 'view_id': 10}, 'description': 'Auto-generated test for create_reference_plane'},
    {'tool_name': 'list_families', 'inputs': {}, 'description': 'Auto-generated test for list_families'},
    {'tool_name': 'place_family', 'inputs': {'family_name': 'Test-family_name', 'type_name': 'Test-type_name', 'point': 15.5, 'level_name': 'Test-level_name'}, 'description': 'Auto-generated test for place_family'},
    {'tool_name': 'place_door', 'inputs': {'host_id': 10, 'point': 15.5, 'family_name': 'Test-family_name', 'type_name': 'Test-type_name'}, 'description': 'Auto-generated test for place_door'},
    {'tool_name': 'place_window', 'inputs': {'host_id': 10, 'point': 15.5, 'family_name': 'Test-family_name', 'type_name': 'Test-type_name'}, 'description': 'Auto-generated test for place_window'},
    {'tool_name': 'place_hosted_batch', 'inputs': {'elements': 'Test-elements'}, 'description': 'Auto-generated test for place_hosted_batch'},
    {'tool_name': 'place_doors_batch', 'inputs': {'doors': 'Test-doors'}, 'description': 'Auto-generated test for place_doors_batch'},
    {'tool_name': 'place_windows_batch', 'inputs': {'window s': 'Test-windows'}, 'description': 'Auto-generated test for place_windows_batch'},
    {'tool_name': 'list_door_types', 'inputs': {}, 'description': 'Auto-generated test for list_door_types'},
    {'tool_name': 'list_window_types', 'inputs': {}, 'description': 'Auto-generated test for list_window_types'},
    {'tool_name': 'list_ceiling_types', 'inputs': {}, 'description': 'Auto-generated test for list_ceiling_types'},
    {'tool_name': 'list_furniture_types', 'inputs': {}, 'description': 'Auto-generated test for list_furniture_types'},
    {'tool_name': 'list_floor_types', 'inputs': {}, 'description': 'Auto-generated test for list_floor_types'},
    {'tool_name': 'create_floor', 'inputs': {'points': 'Test-points', 'level_name': 'Test-level_name', 'floor_type': 'Test-floor_type'}, 'description': 'Auto-generated test for create_floor'},
    {'tool_name': 'create_level', 'inputs': {'elevation': 15.5, 'name': 'Test-name', 'level_name': 'Test-level_name'}, 'description': 'Auto-generated test for create_level'},
    {'tool_name': 'create_levels_batch', 'inputs': {'levels': 'Test-levels'}, 'description': 'Auto-generated test for create_levels_batch'},
    {'tool_name': 'create_room_separation_lines', 'inputs': {'lines': 'Test-lines', 'level_name': 'Test-level_name'}, 'description': 'Auto-generated test for create_room_separation_lines'},
    {'tool_name': 'create_extrusion', 'inputs': {'points': 15.5, 'height': 15.5, 'category_name': 'Test-category_name', 'base_offset': 15.5}, 'description': 'Auto-generated test for create_extrusion'},
    {'tool_name': 'delete_element', 'inputs': {'element_id': 'Test-element_id'}, 'description': 'Auto-generated test for delete_element'},
    {'tool_name': 'change_type', 'inputs': {'element_id': 'Test-element_id', 'new_type_name': 'Test-new_type_name'}, 'description': 'Auto-generated test for change_type'},
    {'tool_name': 'get_revit_model_info', 'inputs': {}, 'description': 'Auto-generated test for get_revit_model_info'},
    {'tool_name': 'list_levels', 'inputs': {}, 'description': 'Auto-generated test for list_levels'},
    {'tool_name': 'list_elements_by_category', 'inputs': {'category_name': 'Test-category_name'}, 'description': 'Auto-generated test for list_elements_by_category'},
    {'tool_name': 'get_selected_elements', 'inputs': {}, 'description': 'Auto-generated test for get_selected_elements'},
    {'tool_name': 'select_elements', 'inputs': {'element_ids': 10}, 'description': 'Auto-generated test for select_elements'},
    {'tool_name': 'get_element_parameters', 'inputs': {'element_id': 10}, 'description': 'Auto-generated test for get_element_parameters'},
    {'tool_name': 'set_element_parameter', 'inputs': {'element_id': 10, 'param_name': 'Test-param_name', 'value': 'Test-value'}, 'description': 'Auto-generated test for set_element_parameter'},
    {'tool_name': 'list_roof_types', 'inputs': {}, 'description': 'Auto-generated test for list_roof_types'},
    {'tool_name': 'create_roof_footprint', 'inputs': {'points': 'Test-points', 'level_name': 'Test-level_name', 'slope_degrees': 15.5, 'roof_type': 'Test-roof_type'}, 'description': 'Auto-generated test for create_roof_footprint'},
    {'tool_name': 'create_room', 'inputs': {'level_name': 'Test-level_name', 'point': 15.5, 'name': 'Test-name', 'number': 'Test-number', 'auto_tag': True}, 'description': 'Auto-generated test for create_room'},
    {'tool_name': 'create_rooms_batch', 'inputs': {'rooms': 'Test-rooms'}, 'description': 'Auto-generated test for create_rooms_batch'},
    {'tool_name': 'create_schedule', 'inputs': {'category_name': 'Test-category_name', 'name': 'Test-name'}, 'description': 'Auto-generated test for create_schedule'},
    {'tool_name': 'get_schedulable_fields', 'inputs': {'schedule_id': 10}, 'description': 'Auto-generated test for get_schedulable_fields'},
    {'tool_name': 'add_schedule_fields', 'inputs': {'schedule_id': 10, 'parameter_names': 'Test-parameter_names'}, 'description': 'Auto-generated test for add_schedule_fields'},
    {'tool_name': 'search_family_library', 'inputs': {'query': 'Test-query', 'category_filter': 'Test-category_filter', 'limit': 10}, 'description': 'Auto-generated test for search_family_library'},
    {'tool_name': 'load_family', 'inputs': {'file_path': 'Test-file_path'}, 'description': 'Auto-generated test for load_family'},
    {'tool_name': 'index_family_library', 'inputs': {'folder_path': 'Test-folder_path'}, 'description': 'Auto-generated test for index_family_library'},
    {'tool_name': 'list_sheets', 'inputs': {}, 'description': 'Auto-generated test for list_sheets'},
    {'tool_name': 'create_sheet', 'inputs': {'name': 'Test-name', 'number': 'Test-number', 'titleblock': 'Test-titleblock'}, 'description': 'Auto-generated test for create_sheet'},
    {'tool_name': 'create_sheets_batch', 'inputs': {'sheets': 'Test-sheets'}, 'description': 'Auto-generated test for create_sheets_batch'},
    {'tool_name': 'place_view_on_sheet', 'inputs': {'sheet_id': 10, 'view_id': 10, 'point': 15.5}, 'description': 'Auto-generated test for place_view_on_sheet'},
    {'tool_name': 'place_views_batch', 'inputs': {'placements': 'Test-placements'}, 'description': 'Auto-generated test for place_views_batch'},
    {'tool_name': 'get_revit_status', 'inputs': {}, 'description': 'Auto-generated test for get_revit_status'},
    {'tool_name': 'get_server_manifest', 'inputs': {}, 'description': 'Auto-generated test for get_server_manifest'},
    {'tool_name': 'list_views', 'inputs': {}, 'description': 'Auto-generated test for list_views'},
    {'tool_name': 'create_floor_plan', 'inputs': {'level_name': 'Test-level_name', 'view_name': 'Test-view_name'}, 'description': 'Auto-generated test for create_floor_plan'},
    {'tool_name': 'create_ceiling_plan', 'inputs': {'level_name': 'Test-level_name', 'view_name': 'Test-view_name'}, 'description': 'Auto-generated test for create_ceiling_plan'},
    {'tool_name': 'create_section', 'inputs': {'start_point': 15.5, 'end_point': 15.5, 'height': 15.5, 'view_name': 'Test-view_name'}, 'description': 'Auto-generated test for create_section'},
    {'tool_name': 'create_elevation', 'inputs': {'point': 15.5, 'view_name': 'Test-view_name', 'scale': 10}, 'description': 'Auto-generated test for create_elevation'},
    {'tool_name': 'place_views_batch', 'inputs': {'placements': 'Test-placements'}, 'description': 'Auto-generated test for place_views_batch'},
    {'tool_name': 'create_wall', 'inputs': {'start_point': 15.5, 'end_point': 15.5, 'level_name': 'Test-level_name', 'height': 15.5, 'flipped': True}, 'description': 'Auto-generated test for create_wall'},
    {'tool_name': 'create_walls_batch', 'inputs': {'walls': 'Test-walls'}, 'description': 'Auto-generated test for create_walls_batch'},
    {'tool_name': 'list_walls', 'inputs': {}, 'description': 'Auto-generated test for list_walls'},
    {'tool_name': 'list_wall_types', 'inputs': {}, 'description': 'Auto-generated test for list_wall_types'},
]

# ------------------------------------------------------------------
# 4. SYSTEM: The Test Logic (Do not touch)
# ------------------------------------------------------------------
class MockMCP:
    def __init__(self): self.tools = {}
    def tool(self, name=None):
        def decorator(func):
            self.tools[name or func.__name__] = func
            return func
        return decorator

async def run_suite():
    print(f"🚀 Starting Test Suite: {len(TEST_CASES)} tests queued.\n")
    
    # Initialize the "Virtual Server"
    mock_server = MockMCP()
    
    # Register all the modules we imported above
    # (We catch errors in case a module is broken)
    try:
        reg_levels(mock_server, revit_get, revit_post)
        # reg_walls(mock_server, revit_get, revit_post) 
    except Exception as e:
        print(f"⚠️ Error registering tools: {e}")

    passed = 0
    failed = 0

    for i, test in enumerate(TEST_CASES):
        t_name = test['tool_name']
        t_args = test['inputs']
        desc = test['description']
        
        print(f"[{i+1}/{len(TEST_CASES)}] Testing: {t_name} ({desc})...")
        
        if t_name not in mock_server.tools:
            print(f"   ❌ SKIPPED: Tool '{t_name}' not found/registered.")
            failed += 1
            continue

        try:
            func = mock_server.tools[t_name]
            # Run the tool
            result = await func(**t_args)
            print(f"   ✅ PASS. Result: {result}")
            passed += 1
        except Exception as e:
            print(f"   ❌ FAIL. Error: {e}")
            failed += 1
        
        print("-" * 40)

    print(f"\n🏁 SUMMARY: {passed} Passed, {failed} Failed.")

if __name__ == "__main__":
    asyncio.run(run_suite())
