# VR Pawn Setup for Architectural Walkthrough

## Overview
Create a VR pawn optimized for architectural walkthroughs with:
- Smooth locomotion (thumbstick movement)
- Teleport option
- Snap turning
- Proper scale (1:1 with real architecture)
- Collision for walls/floors

## Step 1: Create VR Pawn Blueprint

1. Content Browser → Right-click → Blueprint Class
2. Parent: **Pawn**
3. Name: `BP_VRPawn`

## Step 2: Add Components

In BP_VRPawn, add these components:

```
BP_VRPawn (Pawn)
├── VROrigin (Scene Component)           # Root for VR tracking
│   ├── Camera (Camera Component)        # HMD camera
│   ├── LeftController (Motion Controller)
│   │   └── LeftHand (Skeletal Mesh)     # Optional hand mesh
│   └── RightController (Motion Controller)
│       └── RightHand (Skeletal Mesh)
├── CapsuleCollision (Capsule Component) # Player collision
└── FloatingPawnMovement               # Built-in movement
```

### Component Settings:

**VROrigin:**
- Location: 0, 0, 0
- Tracking Origin: Floor Level

**Camera:**
- Attach to VROrigin
- Lock to HMD: ON

**Motion Controllers:**
- Motion Source: Left/Right
- Display Device Model: ON (shows controller in VR)

**CapsuleCollision:**
- Radius: 35
- Half Height: 88 (average eye height)
- Collision: BlockAll

## Step 3: Input Setup

### Project Settings → Input → Action Mappings:

```
Move_X          Thumbstick X-Axis (Left Controller)
Move_Y          Thumbstick Y-Axis (Left Controller)
Turn            Thumbstick X-Axis (Right Controller)
Teleport        Trigger (Left Controller)
Interact        Trigger (Right Controller)
Menu            Menu Button (Left Controller)
```

### Enhanced Input (UE5):

Create Input Actions:
- `IA_Move` (Vector2D) - Left thumbstick
- `IA_Turn` (Float) - Right thumbstick X
- `IA_Teleport` (Bool) - Left trigger
- `IA_Interact` (Bool) - Right trigger

## Step 4: Movement Blueprint

### Smooth Locomotion (Event Graph):

```
Event Tick
    ↓
[Get IA_Move Value] → (X, Y)
    ↓
[Get Camera Forward Vector] → Flatten (Z=0) → Normalize
[Get Camera Right Vector] → Flatten (Z=0) → Normalize
    ↓
[Forward * Y + Right * X] → Move Direction
    ↓
[Add Movement Input]
    Direction: Move Direction
    Scale: 1.0
    Force: false
```

### Snap Turn (45°):

```
[Get IA_Turn Value]
    ↓
[Branch: Value > 0.8]
    True → [Add Controller Yaw: 45°] → [Set Cooldown]
    ↓
[Branch: Value < -0.8]
    True → [Add Controller Yaw: -45°] → [Set Cooldown]
```

### Teleport System:

```
[IA_Teleport Started]
    ↓
[Line Trace from Right Controller]
    Direction: Forward
    Distance: 5000
    ↓
[Branch: Hit?]
    True → [Show Teleport Marker at Hit Location]
    ↓
[IA_Teleport Completed]
    ↓
[Teleport Pawn to Marker]
    Sweep: true (collision check)
```

## Step 5: Architectural-Specific Features

### Human Scale Reference

```
In Construction Script:
    [Set Capsule Half Height: 88]  # ~5'10" eye level
    [Set Walk Speed: 250]           # ~3 mph, comfortable indoor
    [Set Capsule Radius: 35]        # Typical shoulder width
```

### Door Opening

```
On Interact (near door):
    [Find Overlapping Actors: Class BP_Door]
    [For Each Door]
        [Toggle Door Open/Closed]
        [Play Sound]
```

### Floor Detection (Multi-level buildings)

```
Event Tick:
    [Line Trace Down from Camera]
    Distance: 300
    ↓
    [If Hit Floor]
        [Lerp VROrigin Z to Floor + Eye Height]
```

### Collision Override for Furniture

```
CapsuleCollision Settings:
    - Block: WorldStatic, WorldDynamic
    - Overlap: Pawn, PhysicsBody
    - Ignore: (custom Furniture channel - walk through chairs)
```

## Step 6: VR Game Mode

Create `BP_VRGameMode`:

1. Blueprint Class → Game Mode Base
2. Settings:
   - Default Pawn Class: `BP_VRPawn`
   - Player Controller Class: `PlayerController` (default)

Set in Project Settings → Maps & Modes:
- Default GameMode: `BP_VRGameMode`

## Step 7: Comfort Settings

### Vignette During Movement

```
[On Movement Started]
    ↓
[Set Post Process: Vignette Intensity → 0.5]
    ↓
[On Movement Stopped]
    ↓
[Lerp Vignette Intensity → 0.0]
```

### Teleport-Only Mode (for VR-sensitive users)

```
Variable: bTeleportOnly (Boolean, default false)

[On IA_Move Input]
    [Branch: bTeleportOnly?]
        True → Return (ignore smooth movement)
        False → [Do Smooth Movement]
```

## Testing Checklist

- [ ] HMD tracking works
- [ ] Controllers visible and tracked
- [ ] Thumbstick movement smooth
- [ ] Snap turn works (no drift)
- [ ] Collision stops at walls
- [ ] Can't walk through floors
- [ ] Scale feels correct (doors ~7ft tall)
- [ ] No motion sickness at default speed

## Common Issues

**Pawn falls through floor:**
- Check collision is enabled on floor mesh
- CapsuleCollision collision preset: Pawn

**Tracking offset:**
- VROrigin should be at 0,0,0
- Camera attached to VROrigin, not root

**Wrong scale:**
- World Settings → World to Meters: 100 (default)
- Datasmith import scale: 1.0 (centimeters)

**Jittery movement:**
- Use Smooth movement component
- Enable Frame Interpolation in Project Settings
