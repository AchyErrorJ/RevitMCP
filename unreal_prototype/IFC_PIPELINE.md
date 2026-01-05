# IFC Pipeline for AI-Enhanced Arch-VR

## Why IFC?

IFC (Industry Foundation Classes) preserves **semantic BIM data**:

```
IFC File
├── IfcWall           → Select all walls → AI enhance brick texture
├── IfcSlab           → Select floors → AI enhance wood/tile
├── IfcRoof           → Roofing materials
├── IfcWindow         → Glass, reflections
├── IfcDoor           → Door materials
├── IfcCovering       → Wall finishes, ceilings
├── IfcFurnishingElement → Furniture
├── IfcBuildingElementProxy → Generic elements
└── Properties, Materials, Relationships
```

---

## Revit 2026 → IFC Export

### Export Settings:
1. File → Export → IFC
2. **IFC Version**: IFC4 (best support) or IFC2x3 (wider compatibility)
3. **File Type**: .ifc
4. **Space boundaries**: 2nd level (for room detection)
5. **Export base quantities**: ON
6. **Split walls by level**: ON (cleaner geometry)
7. **Export Revit property sets**: ON (preserves parameters)

### What Gets Exported:
- Geometry (meshes)
- Materials (names + basic colors)
- Element categories (Wall, Door, Window, etc.)
- Properties (dimensions, fire rating, etc.)
- Spatial structure (Site → Building → Storey → Space)
- Relationships (wall hosts window, etc.)

---

## Unreal Engine IFC Import

### Enable Plugin:
1. Edit → Plugins
2. Search "Datasmith"
3. Enable **Datasmith Importer**
4. Restart editor

### Import IFC:
1. File → Import into Level
2. Select your `.ifc` file
3. Options:
   - Import geometry: ON
   - Import metadata: ON
   - Generate lightmap UVs: ON
4. Import

### Result:
- Each IFC element becomes a Static Mesh Actor
- Metadata stored in Actor tags/properties
- Can query by IFC class in Blueprints

---

## Python IFC Parsing (for AI Pipeline)

### Install ifcopenshell:
```bash
pip install ifcopenshell
```

### Parse IFC for Element Selection:
```python
import ifcopenshell

# Load IFC
ifc = ifcopenshell.open("building.ifc")

# Get all walls
walls = ifc.by_type("IfcWall")
print(f"Found {len(walls)} walls")

# Get all windows
windows = ifc.by_type("IfcWindow")

# Get element by ID
element = ifc.by_id(123)

# Get element properties
for wall in walls:
    print(f"Wall: {wall.Name}")
    print(f"  GlobalId: {wall.GlobalId}")
    print(f"  Material: {wall.HasAssociations}")
```

### Generate Mask by Element Type:
```python
def get_elements_by_type(ifc_path, element_type):
    """Get all elements of a specific IFC type."""
    ifc = ifcopenshell.open(ifc_path)
    return ifc.by_type(element_type)

# Element types you can select:
IFC_TYPES = [
    "IfcWall",
    "IfcWallStandardCase",
    "IfcSlab",
    "IfcRoof",
    "IfcWindow",
    "IfcDoor",
    "IfcColumn",
    "IfcBeam",
    "IfcStair",
    "IfcRailing",
    "IfcCovering",
    "IfcFurnishingElement",
    "IfcBuildingElementProxy",
]
```

---

## AI Enhancement by Element Type

### Workflow:
1. Load IFC in Python
2. User selects element type (e.g., "IfcWall")
3. Render element ID pass (each element = unique color)
4. Create mask from selected elements
5. AI enhance only masked region
6. Composite back

### Element ID Rendering:
```python
def element_id_to_color(global_id):
    """Convert IFC GlobalId to unique RGB color."""
    import hashlib
    hash_bytes = hashlib.md5(global_id.encode()).digest()
    r = hash_bytes[0]
    g = hash_bytes[1]
    b = hash_bytes[2]
    return (r, g, b)
```

### Selective Enhancement API:
```
POST /api/enhance_elements
{
    "ifc_path": "building.ifc",
    "element_types": ["IfcWall"],
    "prompt": "red brick walls, detailed mortar",
    "strength": 0.4
}
```

---

## Custom Engine IFC Support

For your custom engine, use these libraries:

| Language | Library | Notes |
|----------|---------|-------|
| Python | ifcopenshell | Full IFC parsing, geometry |
| C++ | IfcOpenShell | Same, C++ bindings |
| Rust | ifc-rs | Newer, less complete |
| C++ | Open CASCADE | Geometry kernel (used by IfcOpenShell) |

### Geometry Extraction:
```python
import ifcopenshell
import ifcopenshell.geom

settings = ifcopenshell.geom.settings()
settings.set(settings.USE_WORLD_COORDS, True)

ifc = ifcopenshell.open("building.ifc")

for wall in ifc.by_type("IfcWall"):
    shape = ifcopenshell.geom.create_shape(settings, wall)

    # Get mesh data
    verts = shape.geometry.verts  # Flat list: [x1,y1,z1, x2,y2,z2, ...]
    faces = shape.geometry.faces  # Triangle indices

    # Convert to your engine format
    vertices = [(verts[i], verts[i+1], verts[i+2])
                for i in range(0, len(verts), 3)]
    triangles = [(faces[i], faces[i+1], faces[i+2])
                 for i in range(0, len(faces), 3)]
```

---

## Next Steps

1. [ ] Export IFC from Revit 2026
2. [ ] Install ifcopenshell in Python env
3. [ ] Create element selection API endpoint
4. [ ] Add element ID channel to render server
5. [ ] Build selective AI enhancement by element type
6. [ ] Import IFC to Unreal for VR walkthrough
