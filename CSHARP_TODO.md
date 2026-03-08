# RevitMCP C# Development Notes

This document tracks what needs to be done on the C# (Revit add-in) side.

## Build Requirements

- Visual Studio 2019+ or Visual Studio 2022
- Revit SDK (matches your Revit version)
- .NET Framework 4.8 (for Revit 2022+) or 4.7.2 (for Revit 2020-2021)

## Building the Project

1. Open `RevitMCP_core/RevitMCP_core.sln` in Visual Studio
2. Ensure Revit API references are correct for your version
3. Build in **Release** mode
4. Output goes to your Revit add-ins folder

## Recently Added Routes (Need Testing)

### ✅ PDF Export
**File:** `Routes/ViewExportRoute.cs`

| Route | Method | Status |
|-------|--------|--------|
| `/revit_mcp/export_pdf` | `ExportPdf()` | Added - needs testing |
| `/revit_mcp/export_sheets_to_pdf` | `ExportSheetsToPdf()` | Added - needs testing |

**Known Issues:**
- PDF export uses Revit's built-in PDF exporter (Revit 2022+)
- For older Revit versions, may need to use `Print` method instead

### ✅ Stairs
**File:** `Routes/StairsRoute.cs`

| Route | Method | Status |
|-------|--------|--------|
| `/revit_mcp/list_stair_types` | `ListStairTypes()` | Added - needs testing |
| `/revit_mcp/list_stairs` | `ListStairs()` | Added - needs testing |
| `/revit_mcp/create_u_shaped_stair` | `CreateUShapedStair()` | Added - needs testing |

**Known Issues:**
- Stair creation in Revit API is complex - may fail for some configurations
- The U-shaped stair implementation may need adjustment based on project defaults
- Stair type family must be loaded in project

---

## Routes That Still Need C# Implementation

### ❌ None Currently

All routes referenced by Python tools have C# implementations. If you see "Route not found" errors, check:
1. The route is registered in `RequestHandler.cs`
2. The C# project was rebuilt
3. Revit was restarted to reload the add-in

---

## Debugging Tips

### Check Route Registration
All routes must be added to the `switch` statement in `RequestHandler.cs`:

```csharp
case "/revit_mcp/your_route_name":
    LogStreamer.Log("Your action...", "info");
    responseJson = Routes.YourRoute.YourMethod(doc, CurrentRequest.JsonPayload);
    break;
```

### Common Errors

| Error | Cause | Fix |
|-------|-------|-----|
| "Route not found" | Route not in switch statement | Add case to RequestHandler.cs |
| "Element not found" | Invalid element ID | Check ID exists with list_* tools |
| "Transaction failed" | Revit API error | Check Revit journal for details |
| "Level not found" | Level name mismatch | Use exact level name (case-sensitive) |

### Log Streaming
The server logs to `LogStreamer` - check server console for detailed error messages.

---

## Adding New Routes

1. **Create the route method** in appropriate `Routes/*.cs` file:
   ```csharp
   public static string YourMethod(Document doc, string jsonPayload)
   {
       try
       {
           JObject data = JObject.Parse(jsonPayload);
           // Your logic here
           return JsonConvert.SerializeObject(new { status = "success", ... });
       }
       catch (Exception ex)
       {
           return JsonConvert.SerializeObject(new { error = ex.Message });
       }
   }
   ```

2. **Register in RequestHandler.cs**:
   ```csharp
   case "/revit_mcp/your_route":
       LogStreamer.Log("Doing your action...", "info");
       responseJson = Routes.YourRoute.YourMethod(doc, CurrentRequest.JsonPayload);
       break;
   ```

3. **Rebuild the C# project**

4. **Restart Revit** (add-in loads on Revit startup)

---

## Element ID Handling

Different Revit versions use different ID types:

```csharp
// Revit 2024+
ElementId id = new ElementId(longValue);

// Revit 2023 and earlier
ElementId id = new ElementId(intValue);

// Use preprocessor directives:
#if R2024_OR_GREATER
    ElementId id = new ElementId(idToken.Value<long>());
#else
    ElementId id = new ElementId(idToken.Value<int>());
#endif
```

---

## Python Tool Endpoint Format

Python tools should call routes with the full path:

```python
# CORRECT
response = await revit_post("/revit_mcp/export_pdf", payload, ctx)

# INCORRECT (old format)
response = await revit_post("/export_pdf/", payload, ctx)
```

The route in Python must match exactly what's in `RequestHandler.cs` switch statement.

---

## Testing Checklist

After making C# changes:

- [ ] Rebuild project in Visual Studio
- [ ] Restart Revit
- [ ] Restart MCP server (Python)
- [ ] Test with curl or the Control UI
- [ ] Check server logs for errors
- [ ] Check Revit journal if transaction fails

---

## File Structure

```
RevitMCP_core/
├── RequestHandler.cs      # Main router (switch statement for all routes)
├── App.cs                 # Revit add-in entry point
├── Utils.cs               # Helper functions
├── Routes/
│   ├── AnnotationsRoute.cs    # Dimensions, text, tags
│   ├── CameraRoute.cs         # 3D camera export
│   ├── DatumRoutes.cs         # Grids, levels, reference planes
│   ├── ElementsRoute.cs       # List/delete elements
│   ├── FamilyLoadRoute.cs     # Load families
│   ├── FamilyTypesRoute.cs    # List door/window/furniture types
│   ├── FloorsRoute.cs         # Floor creation
│   ├── LevelCreationRoutes.cs # Create levels
│   ├── ModelAdvancedRoutes.cs # Selection, etc.
│   ├── ModelLinesRoute.cs     # Detail lines, separation lines
│   ├── ModelRoute.cs          # Model info
│   ├── ParametersRoute.cs     # Get/set parameters
│   ├── PlacementRoute.cs      # Place families, doors, windows
│   ├── RoofsRoute.cs          # Roof creation
│   ├── RoomsRoute.cs          # Room creation
│   ├── SchedulesRoute.cs      # Schedule creation/management
│   ├── SearchRoute.cs         # Search types
│   ├── SectionBoxRoute.cs     # Section box export
│   ├── SheetsRoute.cs         # Sheet creation, place views
│   ├── StatusRoute.cs         # Server status
│   ├── StairsRoute.cs         # Stair creation (NEW)
│   ├── SunSettingsRoute.cs    # Sun settings
│   ├── ViewExportRoute.cs     # Image/PDF export (UPDATED)
│   ├── ViewsRoute.cs          # Create floor plans, sections, elevations
│   ├── WallTypesRoute.cs      # Wall type creation, assembly views
│   └── WallsRoute.cs          # Wall creation
└── Handlers/
    └── ChannelExportHandler.cs
```

---

## Contact

If you encounter issues:
1. Check this file first
2. Check server logs (Python side)
3. Check Revit journal (C# side)
4. Check `TROUBLESHOOTING.md` in the root
