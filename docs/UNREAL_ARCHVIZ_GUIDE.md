# Unreal Engine 5 - Architectural Visualization Guide

A practical crash course for creating photorealistic architectural renders.

## Table of Contents
1. [Setup & Installation](#1-setup--installation)
2. [Project Configuration](#2-project-configuration)
3. [Importing from Revit](#3-importing-from-revit)
4. [Lighting Setup](#4-lighting-setup)
5. [Materials & Textures](#5-materials--textures)
6. [Cameras & Composition](#6-cameras--composition)
7. [Post Processing](#7-post-processing)
8. [Rendering Output](#8-rendering-output)
9. [Optimization Tips](#9-optimization-tips)
10. [Common Issues](#10-common-issues)

---

## 1. Setup & Installation

### Download & Install
1. **Epic Games Launcher**: https://www.unrealengine.com/download
2. **Install Unreal Engine 5.4+** (latest stable)
3. During install, select:
   - "Starter Content"
   - "Templates and Feature Packs"

### System Requirements (Arch Viz)
| Component | Minimum | Recommended |
|-----------|---------|-------------|
| GPU | RTX 2070 | RTX 3080/4080 |
| VRAM | 8GB | 12GB+ |
| RAM | 32GB | 64GB |
| Storage | SSD (500GB free) | NVMe SSD |

---

## 2. Project Configuration

### Create New Project
```
1. Launch UE5 → Games → Blank
2. Project Settings:
   - Blueprint (not C++)
   - Raytracing: ON
   - Starter Content: ON
   - Target Platform: Desktop
```

### Essential Settings (Edit → Project Settings)

#### Engine > Rendering
```
Global Illumination:
  ☑ Lumen Global Illumination (NOT Screen Space)
  ☑ Hardware Ray Tracing (if RTX GPU)
  ☑ Use Hardware Ray Tracing when available

Reflections:
  ☑ Lumen Reflections

Shadows:
  ☑ Virtual Shadow Maps
  ☑ Ray Traced Shadows (optional, slower)

Default Settings:
  - Anti-Aliasing: TSR (Temporal Super Resolution)
  - Auto Exposure: OFF for arch viz (use manual)
```

#### Plugins to Enable
```
Edit → Plugins → Search and enable:
  ☑ Datasmith Importer (for Revit/CAD)
  ☑ Movie Render Queue (for final output)
  ☑ Quixel Bridge (free materials)
  ☑ Sun Position Calculator
```

---

## 3. Importing from Revit

### Method 1: Datasmith (Best Quality)
```
In Revit:
1. Install Datasmith Exporter plugin
2. Export → Datasmith (.udatasmith)
3. Include: Geometry, Materials, Metadata

In Unreal:
1. Datasmith → Import
2. Select your .udatasmith file
3. Options:
   - Import Geometry: Yes
   - Import Materials: Yes
   - Import Lights: Optional
```

### Method 2: FBX Export
```
In Revit:
1. File → Export → FBX
2. Settings:
   - Binary FBX
   - Include: Links, Room geometry
   - Level of Detail: High

In Unreal:
1. Content Browser → Import
2. FBX Import Options:
   - Import Mesh: Yes
   - Import Materials: Yes
   - Combine Meshes: No (keep separate)
   - Generate Lightmap UVs: Yes
```

### Method 3: OBJ + MTL
```
Export from Revit as OBJ
Import to Unreal:
  - Select .obj file
  - Materials will need manual assignment
```

### Post-Import Checklist
- [ ] Check scale (Revit uses feet/mm, UE uses cm)
- [ ] Verify normals (no black faces)
- [ ] Generate lightmap UVs if missing
- [ ] Organize in folders

---

## 4. Lighting Setup

### Basic Exterior Setup

#### Step 1: Add Sky System
```
Place Actors → Lights:
1. Directional Light (Sun)
   - Mobility: Movable
   - ☑ Atmosphere Sun Light
   - Intensity: 10 lux (daytime)
   - Temperature: 5500K (midday) to 3000K (golden hour)

2. Sky Atmosphere
   - Drag from Place Actors panel

3. Sky Light
   - Mobility: Movable
   - ☑ Real Time Capture
   - Intensity: 1.0
```

#### Step 2: Add Atmosphere
```
4. Exponential Height Fog
   - Fog Density: 0.02
   - Start Distance: 1000
   - ☑ Volumetric Fog (optional, expensive)

5. Volumetric Clouds (optional)
   - For dramatic skies
```

### Interior Lighting Setup
```
Key Lights:
- Rect Lights for windows (emissive alternative)
- Point Lights for lamps
- Spot Lights for focused areas

Settings for Interior:
- Lumen GI: Essential
- Indirect Lighting Intensity: 2-4
- Sky Light: Lower intensity (0.3-0.5)
```

### Golden Hour Quick Setup
```
Directional Light:
- Rotation: Pitch -15 to -25
- Temperature: 2700-3500K
- Intensity: 8-12 lux

Sky Atmosphere:
- Rayleigh Scattering: Increase blue channel
```

---

## 5. Materials & Textures

### Using Quixel Bridge (Free!)
```
1. Window → Quixel Bridge
2. Login with Epic account
3. Browse: Surfaces → Architecture
4. Download materials you need
5. Drag to Content Browser
6. Apply to meshes
```

### Essential Material Types

#### Brick Wall
```
Create Material Instance from M_Brick base:
- Base Color: Import albedo texture
- Normal: Import normal map
- Roughness: 0.7-0.9
- Tiling: Adjust to scale
```

#### Glass/Windows
```
Material Settings:
- Blend Mode: Translucent
- Shading Model: Default Lit
- Opacity: 0.1-0.3
- Roughness: 0.0-0.1
- Specular: 0.5
- Metallic: 0.0
```

#### Concrete
```
- Roughness: 0.6-0.85
- Add subtle normal detail
- Consider weathering/dirt masks
```

### Material Instance Workflow
```
1. Right-click Material → Create Material Instance
2. Adjust parameters without recompiling
3. Use for variations (wet/dry, clean/dirty)
```

---

## 6. Cameras & Composition

### Place Camera
```
1. Place Actors → Cinematic → Cine Camera Actor
2. Or press [ to pilot current camera
```

### Camera Settings for Arch Viz
```
Sensor Size: 36mm (full frame)
Focal Length:
  - Exterior wide: 18-24mm
  - Exterior standard: 24-35mm
  - Interior: 14-24mm
  - Detail shots: 50-85mm

Aperture: f/8-f/16 (deep DOF for arch)
Focus: Manual, set to building
```

### Composition Tips
```
1. Rule of thirds (enable grid: G)
2. Leading lines (paths, edges)
3. Frame within frame (doorways, windows)
4. Include human scale (people, furniture)
5. Foreground interest (plants, railings)
```

### Camera Sequencer (Animation)
```
1. Window → Cinematics → Sequencer
2. + Track → Camera Cut → Your Camera
3. + Track → Camera (for animation)
4. Keyframe position/rotation
```

---

## 7. Post Processing

### Post Process Volume Setup
```
1. Place Actors → Volumes → Post Process Volume
2. ☑ Infinite Extent (affects whole level)
3. Or scale to specific area
```

### Key Settings

#### Exposure (CRITICAL)
```
Metering Mode: Manual
Exposure Compensation: Adjust to taste
  - Daytime exterior: 10-13
  - Interior with windows: 8-11
  - Night: 0-5
```

#### Color Grading
```
Global:
- Saturation: 0.9-1.1
- Contrast: 1.0-1.1
- Gamma: 1.0

Shadows/Midtones/Highlights:
- Subtle adjustments only
- Warm shadows, cool highlights (cinematic)

Color Grading LUT:
- Import custom LUTs for film looks
```

#### Bloom
```
Intensity: 0.2-0.5 (subtle!)
Threshold: 1.0
```

#### Depth of Field
```
Method: Cinematic
Aperture (F-stop): f/2.8 for DOF, f/16 for sharp
Focus Distance: Set to subject
```

#### Vignette
```
Intensity: 0.2-0.4 (subtle)
```

---

## 8. Rendering Output

### Quick Screenshot (Preview)
```
~ (console) → HighResShot 2
Or: Ctrl+Shift+F11
```

### Movie Render Queue (Final Output)
```
1. Window → Cinematics → Movie Render Queue
2. + Render → Select your Sequence
3. Settings:
```

#### Output Settings
```
Output Directory: Choose folder
File Name Format: {sequence_name}_{frame_number}
Output Resolution:
  - 4K: 3840x2160
  - 8K: 7680x4320 (very slow)
Output Format: PNG (best) or EXR (compositing)
```

#### Anti-Aliasing
```
Spatial Sample Count: 8-16
Temporal Sample Count: 8-16
☑ Override Anti-Aliasing: ON
Anti-Aliasing Method: TSR or MSAA
```

#### High Quality Settings
```
Console Variables:
  r.ScreenPercentage 200
  r.MotionBlur.Quality 4
  r.DepthOfFieldQuality 4
  r.RayTracing.GlobalIllumination 1
```

#### Render
```
Click "Render (Local)"
Wait... (can take 1-10 min per frame at 4K)
```

---

## 9. Optimization Tips

### Performance Checklist
```
☑ Use Nanite for high-poly meshes
☑ Enable Level Streaming for large projects
☑ Use LODs for distant objects
☑ Compress textures (BC7 for quality)
☑ Use Material Instances (not unique materials)
☑ Cull distant/hidden geometry
```

### Lumen Optimization
```
☐ Lumen Scene Detail: Medium/High
☐ Final Gather Quality: Medium for preview, High for final
☐ Software Ray Tracing for compatibility
☐ Hardware Ray Tracing for quality (RTX)
```

### Memory Management
```
- 4K textures only for hero materials
- 2K for most surfaces
- 1K for distant/background
- Virtual Textures for large tileables
```

---

## 10. Common Issues

### Black Materials / Missing Textures
```
Solution:
1. Check texture paths in Material
2. Reimport textures
3. Rebuild shaders: Build → Build All Levels
```

### Dark Interior with Lumen
```
Solution:
1. Add Sky Light with Real Time Capture
2. Increase Indirect Lighting Intensity
3. Add subtle fill lights
4. Check windows have proper glass material
```

### Flickering / Noise
```
Solution:
1. Increase Lumen quality settings
2. Enable denoiser
3. Use more temporal samples in Movie Render Queue
4. Check for overlapping geometry
```

### Model Scale Wrong
```
Solution:
Revit exports in feet, Unreal uses cm
Scale factor: 30.48 (feet to cm)
Or re-export with correct units
```

### Light Bleeding
```
Solution:
1. Ensure walls have thickness
2. Check mesh has no holes
3. Use two-sided materials carefully
4. Increase shadow bias slightly
```

---

## Quick Start Checklist

```
[ ] 1. Create project with Raytracing ON
[ ] 2. Enable Datasmith, Movie Render Queue plugins
[ ] 3. Import Revit model via Datasmith
[ ] 4. Add: Directional Light + Sky Atmosphere + Sky Light
[ ] 5. Add: Exponential Height Fog
[ ] 6. Place Post Process Volume (Infinite Extent)
[ ] 7. Set Exposure to Manual (value ~12 for daytime)
[ ] 8. Place Cine Camera, set focal length 24-35mm
[ ] 9. Get materials from Quixel Bridge
[ ] 10. Test render with Movie Render Queue
```

---

## Resources

- **Official Docs**: https://docs.unrealengine.com/5.0/en-US/
- **Quixel Megascans**: https://quixel.com/megascans
- **Arch Viz Tutorials**: YouTube "UE5 ArchViz"
- **UE5 ArchViz Template**: Epic Games Launcher → Learn tab

---

## Your Workflow: Revit → Unreal → Post-Processing

```
1. REVIT
   Export Datasmith or FBX
   Include materials metadata

2. UNREAL
   Import with Datasmith
   Setup lighting (sun, sky, fog)
   Apply Quixel materials
   Place cameras
   Render with Movie Render Queue (PNG)

3. YOUR TOOLS (RevitMCP)
   Upload render to AI Enhancer
   Generate masks (sky, ground, exterior)
   Enhance environment with AI
   Upscale to 8K
   Apply post-processing
```

This gives you:
- Accurate geometry/lighting from Unreal
- Flexible AI enhancement for environment
- Professional post-processing control
