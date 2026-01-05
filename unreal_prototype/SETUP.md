# Arch-VR Unreal Prototype Setup

## Overview
AI-enhanced architectural VR walkthrough using:
- Unreal Engine 5.x
- SteamVR (Vive/Index)
- Python AI Render Server (existing)
- Revit via Datasmith

## Prerequisites
- Unreal Engine 5.0+ (via Epic Games Launcher)
- SteamVR installed (optional - can test without headset)
- Revit 2026 (built-in FBX/IFC export)
- Python AI server running (localhost:5000)

---

## Step 1: Export from Revit 2026

Revit 2026 has built-in export options (no plugins needed):

### Option A: FBX Export (Recommended for visuals)
1. Open your Revit project
2. File → Export → FBX
3. Settings:
   - Include: Current view or entire model
   - Levels of detail: Fine
   - Export materials: ON
4. Save as `.fbx` file

### Option B: IFC Export (Best for element control)
1. Open your Revit project
2. File → Export → IFC
3. Settings:
   - IFC Version: IFC4 (or IFC2x3 for compatibility)
   - Include: Model elements
   - Export base quantities: ON
4. Save as `.ifc` file

**Why IFC?** Preserves semantic data - walls know they're walls, doors know they're doors. Essential for AI enhancement per-element.

## Step 2: Create UE5 Project

1. Open Epic Games Launcher → Unreal Engine → Launch
2. Games → Virtual Reality → Create Project
3. Settings:
   - Project Name: `ArchVR_Prototype`
   - Location: `X:\ARCH\Software\RevitMCP-rendering\unreal_prototype`
   - Blueprint (not C++ for now)
   - Starter Content: OFF
   - Raytracing: ON
   - Target Platform: Desktop
4. Create Project

## Step 3: Enable Required Plugins

In UE5 Editor → Edit → Plugins, enable:

- [x] **Datasmith Importer** (for Revit import)
- [x] **OpenXR** (VR runtime)
- [x] **SteamVR** (for Vive/Index)
- [x] **HTTP Blueprint** or **VaRest** (for AI server API calls)
- [x] **Niagara** (particle effects)
- [x] **Lumen Global Illumination** (should be on by default)

Restart editor after enabling.

## Step 4: Project Settings for VR

Edit → Project Settings:

### Engine → Rendering
- Global Illumination: Lumen
- Reflections: Lumen
- Shadow Map Method: Virtual Shadow Maps
- Anti-Aliasing: TSR (Temporal Super Resolution)

### Engine → Rendering → VR
- Instanced Stereo: ON
- Mobile Multi-View: OFF (PC VR)
- Round Robin Occlusion: ON

### Project → Maps & Modes
- Default GameMode: VRGameMode (we'll create this)
- Default Pawn: VRPawn (we'll create this)

### Plugins → OpenXR
- Enable OpenXR: ON

---

## Step 5: Import to Unreal

### Import FBX:
1. Content Browser → Import
2. Select your `.fbx` file
3. FBX Import Options:
   - Skeletal Mesh: OFF (static architecture)
   - Import Materials: ON
   - Import Textures: ON
   - Combine Meshes: OFF (keep elements separate)
4. Import

### Import IFC (requires Datasmith plugin):
1. Edit → Plugins → Enable "Datasmith Importer"
2. Restart editor
3. File → Import into Level → Select `.ifc` file
4. Datasmith IFC Import Options:
   - Import geometry: ON
   - Import metadata: ON
5. Import

Your model will appear in Content/[ProjectName]/

---

## Step 7: AI Server Integration

The AI server runs at `http://localhost:5000`

Key endpoints for Unreal:
- `POST /api/enhance` - AI enhance a rendered frame
- `POST /api/upscale` - 4x upscale an image
- `POST /api/postprocess` - Color grading, effects
- `POST /api/inpaint_environment` - Generate sky/landscape

We'll create Blueprints to call these from Unreal.

---

## Project Structure

```
ArchVR_Prototype/
├── Content/
│   ├── Blueprints/
│   │   ├── BP_VRPawn           # VR player controller
│   │   ├── BP_VRGameMode       # Game mode
│   │   └── BP_AIEnhancer       # AI server communication
│   ├── Materials/
│   │   └── AI_Enhanced/        # AI-upscaled textures
│   ├── Maps/
│   │   └── MainLevel           # Main VR level
│   ├── Datasmith/
│   │   └── [RevitExports]/     # Imported Revit models
│   └── UI/
│       └── WBP_VRHUD           # VR UI widgets
├── Config/
└── Source/ (if using C++)
```

---

## Next Steps

1. [ ] Install Datasmith Exporter in Revit
2. [ ] Create UE5 VR project
3. [ ] Export test model from Revit
4. [ ] Import via Datasmith
5. [ ] Set up VR pawn and locomotion
6. [ ] Connect to AI server via HTTP
7. [ ] Test AI-enhanced texture workflow

