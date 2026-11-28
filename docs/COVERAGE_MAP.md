# Coverage Map — RevitMCP (this fork) vs. Autodesk's 2027 AI stack

Drawn 2026-11-28. Sources: Autodesk Help (Revit 2027 / Revit Public MCP Server), BIMsmith, Architosh,
HMK Tools + aecpilot comparisons, forum testing. Autodesk's side moves fast (three server configs since
June 2026) — re-verify before quoting numbers.

## What Autodesk ships (two separate products)

**1. Autodesk Assistant** — chat panel inside Revit 2027. Tech Preview. Autodesk-account sign-in, cloud-backed.
Six tool groups: **model queries · exports · sheets/documentation · rooms · schedules/data · element operations.**
Also: reads attached files as context (PDF spec, Word, Excel, image), Prompt Library (cloud), usage Insights.
Official language: English. Autodesk says prompts/history aren't used for training.

**2. Revit Public MCP Server** — official STDIO MCP server, separate download (Autodesk Account → Extensions).
Revit **2027.2+** only. Three configs (as of 2026-09-29):

| Config | Tools | What |
|---|---|---|
| Read | 7 | list Revit instances, query model, element data, open view, select elements, zoom to elements, export views |
| Write | Read + 3 | adds model-changing operations |
| Experimental | 39 named | the full evolving list |

## Our tool surface: 122 C# commands + the Python layer

C# add-in (port 48884), counted from `RequestHandler.cs`: **122 tool commands**, organized here against
Autodesk's six groups.

### The six groups — head-to-head

| Autodesk group | Autodesk has | We have (commands) | Verdict |
|---|---|---|---|
| Model queries | query_model, element data | `list_elements`, `search_types`, `get_element_parameters`, `model_info`, `get_selection`, `select_elements`, `list_levels/walls/views/schedules/sheets/families`, 17 `list_*_types` | **Deeper** — 40+ query/list commands |
| Sheets & documentation | sheets, views, tagging | `create_sheet`, `create_sheets_batch`, `place_view_on_sheet`, `place_views_batch`, `create_tag`, `create_tags_batch`, `create_text_note(s)`, `create_dimension`, `create_section/elevation/rcp/floor_plan`, `export_sheets_to_pdf` | **Full** incl. batch + PDF |
| Rooms | room mgmt | `create_room`, `create_rooms_batch`, `create_separation_lines` + room data via schedules/queries | Covered |
| Schedules & data | schedules | `create_schedule`, `add/remove_schedule_field`, `set_schedule_filter`, `set_schedule_grouping`, `set_schedule_sorting`, `get_schedulable_fields`, `get_schedule_data`, `delete_schedule` | **Full pipeline** incl. formatting |
| Exports | export views | `export_view`, `export_pdf`, `export_sheets_to_pdf`, `export_section_box`, `export_camera`, `export_sun_settings`, `export_element_ids`, `export_view_for_channels`, `live_sync/start` | **Beyond** — channel-packed renders + live Unreal streaming |
| Element operations | 3 write tools | `create_wall(s)`, `create_wall_type`, `duplicate_wall_type`, `get_wall_type_layers`, `create_floor/roof`, 5 stair constructors + `check_stair_code` + `modify_stair_properties`, railings, `place_door/window`, `place_hosted_batch`, `place_family`, `create_grids_batch`, `create_level(s)_batch`, `create_reference_plane`, `create_directshape_mass`, `change_type`, `set_parameter`, `delete_elements` | **Far beyond** |

### We have, they don't (zero Autodesk equivalent)

- **Family authoring suite** — 20 `family/*` commands: create family, extrusion, void, blend, sweep, cut,
  lock, dimensions, ref planes, parameters, types, save, load-into-project, verify. No one else ships this.
- **Code/structural** — `check_stair_code`, `create_assembly_view`, beam-test layer (Python).
- **ML/graphics pipeline** — `export_view_for_channels` (channel-packed renders), `live_sync/*` (streaming
  to the Unreal prototype), daylight/lux/RT60/thermal viz, `ifc_tools`/`ifc_renderer`.
- **Construction docs from prompts** — `detail_tools.py` (brick/TJI/cathedral detail sheets), image→table.
- **Local-first AI chain** — Hugging Face → LM Studio → Claude/Gemini fallback, hybrid template matcher,
  runs on his GPU box via the tunnel. No cloud required, no student data leaves the building.

### They have, we don't (the honest gaps)

1. **File attachments as context** — their Assistant reads a PDF spec / Excel / image into the chat. Our
   nearest: `create_table_from_image`. *Fixable: document ingestion into the orchestrator's context.*
2. **Product help** — documentation Q&A ("how do I transfer project standards?"). We're model-only.
3. **Permission governance** — their server ships `--tool-permission=StableReadOnly` modes. We have no
   read/write gate. *Worth stealing — matches a SemOS-style approval model.* See `docs/` TODO.
4. **Productization** — cloud Prompt Library, Insights, official support, entitlement, 2027.2+ guarantee.

## Verdict

Against the official MCP server we win on breadth (122 vs 39, and write coverage they barely start).
Against the Assistant we win on depth, local-first operation, French-capable teaching use, and open
internals. They win on governance, doc ingestion, and warranty. The moat that matters for the classroom:
every command we run is legible — students can read the HTTP bridge, the intent templates, and the
fallback chain. Theirs is a black box that happens to be correct more often than last month.
