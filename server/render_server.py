# render_server.py
print("=== STARTING SERVER ===")
import time
import numpy as np
from pathlib import Path
import tempfile
from PIL import Image
import json
import base64
import torch
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from postprocessor import ArchitecturalPostProcessor, POSTPROCESS_PRESETS

# Initialize Warp FIRST
import warp as wp
wp.init()

from channel_extractor_warp import WarpChannelExtractor
import trimesh

print("Modules loaded")

app = Flask(__name__)
CORS(app)
# Add this global to store Revit camera
class State:
    mesh_path = None
    mesh = None
    center = None
    bounds = None
    size = None
    extractor = None
    postprocessor = None
    out_dir = Path(tempfile.gettempdir()) / "render_server"
    
    # AI (lazy loaded)
    enhancer = None
    upscaler = None
    
    # Revit camera (direct)
    revit_camera = None

    # Revit environment sync
    section_box = None  # Clipping bounds from Revit
    sun_settings = None  # Sun/lighting settings

    # Live sync
    live_sync_enabled = False
    live_sync_data = None  # Latest pushed data from Revit
    live_sync_timestamp = None

state = State()


# ============================================================
# LIVE SYNC - Receives pushed updates from Revit
# ============================================================
@app.route('/api/live_sync', methods=['POST'])
def api_live_sync_receive():
    """Receives live camera/section box updates pushed from Revit."""
    data = request.json

    if data:
        state.live_sync_data = data
        state.live_sync_timestamp = time.time()

        # Update camera if present
        if 'camera' in data:
            cam = data['camera']
            state.revit_camera = {
                "Eye": cam.get('eye', [0, 0, 0]),
                "Forward": cam.get('forward', [0, 1, 0]),
                "Up": cam.get('up', [0, 0, 1]),
                "IsPerspective": cam.get('isPerspective', True),
                "FieldOfView": cam.get('fov', 0.785),
                "NearClip": 1.0,
                "FarClip": state.size * 5 if state.size else 100000
            }

        # Update section box if present
        if 'sectionBox' in data and data['sectionBox']:
            state.section_box = data['sectionBox']

        return jsonify({"status": "ok"})

    return jsonify({"status": "error", "message": "No data"}), 400


@app.route('/api/live_sync/status', methods=['GET'])
def api_live_sync_status():
    """Get current live sync status and latest data."""
    return jsonify({
        "enabled": state.live_sync_enabled,
        "hasData": state.live_sync_data is not None,
        "lastUpdate": state.live_sync_timestamp,
        "viewName": state.live_sync_data.get('viewName') if state.live_sync_data else None
    })


@app.route('/api/live_sync/latest', methods=['GET'])
def api_live_sync_latest():
    """Get the latest synced camera/view data."""
    if state.live_sync_data:
        return jsonify({
            "status": "ok",
            "data": state.live_sync_data,
            "age_ms": (time.time() - state.live_sync_timestamp) * 1000 if state.live_sync_timestamp else None
        })
    return jsonify({"status": "ok", "data": None, "message": "No live sync data yet"})


@app.route('/api/debug/section_box', methods=['GET'])
def api_debug_section_box():
    """Debug endpoint to check section box state."""
    import requests

    result = {
        "python_state": {
            "section_box": state.section_box,
            "has_extractor": state.extractor is not None,
            "extractor_has_method": hasattr(state.extractor, 'set_section_box') if state.extractor else False,
            "extractor_section_box": getattr(state.extractor, 'section_box', None) if state.extractor else None
        },
        "revit_response": None
    }

    # Try to fetch from Revit
    try:
        resp = requests.get("http://localhost:48884/revit_mcp/export_section_box/", timeout=5)
        result["revit_response"] = resp.json()
        result["revit_status_code"] = resp.status_code
    except Exception as e:
        result["revit_error"] = str(e)

    return jsonify(result)


@app.route('/api/set_section_box', methods=['POST'])
def api_set_section_box():
    """
    Manually set section box bounds for testing (bypasses Revit).

    POST body: {
        "min": [x, y, z],  // in mm
        "max": [x, y, z],  // in mm
        "enabled": true
    }

    Or use "auto" to estimate from mesh bounds:
    POST body: {"auto": true, "margin": 0.1}  // 10% margin
    """
    if not state.extractor:
        return jsonify({"error": "No mesh loaded"}), 400

    data = request.json or {}

    if data.get("auto"):
        # Auto-calculate from mesh bounds
        margin = data.get("margin", 0.1)
        if state.bounds is not None:
            bounds = np.array(state.bounds)
            size = bounds[1] - bounds[0]
            box_min = bounds[0] + size * margin
            box_max = bounds[1] - size * margin

            section_box = {
                "enabled": True,
                "min": box_min.tolist(),
                "max": box_max.tolist(),
                "source": "auto"
            }
        else:
            return jsonify({"error": "No mesh bounds available"}), 400
    elif "min" in data and "max" in data:
        section_box = {
            "enabled": data.get("enabled", True),
            "min": data["min"],
            "max": data["max"],
            "source": "manual"
        }
    elif data.get("enabled") == False:
        # Disable section box
        state.section_box = None
        if hasattr(state.extractor, 'clear_section_box'):
            state.extractor.clear_section_box()
        return jsonify({"status": "ok", "message": "Section box disabled"})
    else:
        return jsonify({"error": "Provide min/max arrays or auto:true"}), 400

    # Apply to state and extractor
    state.section_box = section_box
    if hasattr(state.extractor, 'set_section_box'):
        state.extractor.set_section_box(section_box)

    return jsonify({
        "status": "ok",
        "section_box": section_box,
        "message": "Section box set. Run /api/reextract to apply."
    })


@app.route('/api/live_sync/toggle', methods=['POST'])
def api_live_sync_toggle():
    """Toggle live sync on/off in Revit."""
    import requests

    action = request.json.get('action', 'toggle')

    try:
        if action == 'start' or (action == 'toggle' and not state.live_sync_enabled):
            resp = requests.get("http://localhost:48884/revit_mcp/live_sync/start/", timeout=5)
            result = resp.json()
            if result.get('status') == 'ok':
                state.live_sync_enabled = True
            return jsonify(result)
        else:
            resp = requests.get("http://localhost:48884/revit_mcp/live_sync/stop/", timeout=5)
            result = resp.json()
            if result.get('status') == 'ok':
                state.live_sync_enabled = False
            return jsonify(result)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})


state.out_dir.mkdir(exist_ok=True)

def get_postprocessor():
    if state.postprocessor is None:
        state.postprocessor = ArchitecturalPostProcessor()
    return state.postprocessor


@app.route('/api/sync_revit', methods=['POST'])
def api_sync_revit():
    """Full sync from Revit: camera, section box, sun settings, then re-extract channels."""
    import requests

    sync_result = {
        "camera": None,
        "section_box": None,
        "sun": None,
        "channels_extracted": False
    }

    # 1. Sync camera - use response data directly
    cam_data = None
    try:
        resp = requests.get("http://localhost:48884/revit_mcp/export_camera/", timeout=5)
        cam_result = resp.json()
        sync_result["camera"] = cam_result.get("status", "ok")
        # Get camera data directly from response (new format)
        if cam_result.get("camera"):
            cam_data = cam_result["camera"]
        print(f"Camera synced: {cam_result.get('viewName', 'unknown')}")
    except Exception as e:
        sync_result["camera"] = f"error: {e}"

    # 2. Try to get section box
    try:
        resp = requests.get("http://localhost:48884/revit_mcp/export_section_box/", timeout=5)
        if resp.status_code == 200:
            box_data = resp.json()
            if box_data.get("status") == "ok":
                state.section_box = box_data
                sync_result["section_box"] = "synced" if box_data.get("enabled") else "disabled"
                print(f"Section box synced: enabled={box_data.get('enabled')}")
            else:
                sync_result["section_box"] = box_data.get("message", "not available")
        else:
            sync_result["section_box"] = "not available"
    except Exception as e:
        sync_result["section_box"] = f"not available: {e}"

    # 3. Try to get sun/lighting settings
    try:
        resp = requests.get("http://localhost:48884/revit_mcp/export_sun_settings/", timeout=5)
        if resp.status_code == 200:
            sun_data = resp.json()
            if sun_data.get("status") == "ok":
                state.sun_settings = sun_data
                sync_result["sun"] = "synced"
                print(f"Sun settings synced: {sun_data.get('sun', {})}")
            else:
                sync_result["sun"] = sun_data.get("message", "not available")
        else:
            sync_result["sun"] = "not available"
    except Exception as e:
        sync_result["sun"] = f"not available: {e}"

    # 4. Auto re-extract channels with new camera
    if state.extractor and sync_result["camera"] == "ok":
        try:
            # Use camera data from response, fallback to file
            cam = cam_data
            if not cam:
                json_path = Path(r"C:\Users\jerro\Desktop\channel_test\camera.json")
                if state.mesh_path:
                    alt_path = Path(state.mesh_path).parent / "camera.json"
                    if alt_path.exists():
                        json_path = alt_path
                if json_path.exists():
                    with open(json_path) as f:
                        cam = json.load(f)

            if cam:
                FEET_TO_MM = 304.8
                eye = np.array(cam["Eye"]) * FEET_TO_MM
                forward = np.array(cam["Forward"])
                forward = forward / np.linalg.norm(forward)
                up = np.array(cam.get("Up", [0, 0, 1]))
                up = up / np.linalg.norm(up)

                state.revit_camera = {
                    "Eye": eye.tolist(),
                    "Forward": forward.tolist(),
                    "Up": up.tolist(),
                    "IsPerspective": cam.get("IsPerspective", True),
                    "FieldOfView": cam.get("FieldOfView", 0.785),
                    "NearClip": 1.0,
                    "FarClip": state.size * 5 if state.size else 100000
                }

                # Update extractor with camera and section box
                state.extractor.update_camera(state.revit_camera)

                # Apply section box clipping if enabled
                if state.section_box and state.section_box.get("enabled"):
                    if hasattr(state.extractor, 'set_section_box'):
                        state.extractor.set_section_box(state.section_box)
                        print(f"Section box applied: {state.section_box.get('min')} to {state.section_box.get('max')}")
                    else:
                        print("WARNING: Extractor doesn't have set_section_box method - restart server!")
                else:
                    if hasattr(state.extractor, 'clear_section_box'):
                        state.extractor.clear_section_box()
                    print("Section box disabled or not available")

                # Extract channels with synced camera
                channels = ['depth', 'normals', 'edges', 'shadow', 'ao']
                result = state.extractor.extract(channels=channels, resolution=(960, 540))

                for ch_name, ch_img in result.items():
                    if ch_img is not None:
                        out_path = state.out_dir / f"{ch_name}.png"
                        ch_img.save(out_path)

                sync_result["channels_extracted"] = True
                print("Channels re-extracted with synced camera")

        except Exception as e:
            sync_result["channels_extracted"] = f"error: {e}"
            print(f"Channel extraction failed: {e}")

    return jsonify(sync_result)


@app.route('/api/reextract', methods=['POST'])
def api_reextract():
    """Re-extract channels with current camera (no Revit sync needed)."""
    if not state.revit_camera:
        return jsonify({"error": "No camera data. Sync from Revit first."}), 400

    # Reload mesh if extractor was destroyed (happens after AI enhancement)
    if not state.extractor:
        if state.mesh_path:
            print("Reloading mesh for channel extraction...")
            # Unload AI to free GPU
            if state.enhancer is not None:
                state.enhancer = None
                import torch
                import gc
                gc.collect()
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()

            load_mesh(state.mesh_path)
        else:
            return jsonify({"error": "No mesh loaded. Load a mesh first."}), 400

    t0 = time.time()

    try:
        # Update extractor with current camera
        state.extractor.update_camera(state.revit_camera)

        # Re-extract all channels with current settings
        channels = ['depth', 'normals', 'edges', 'shadow', 'ao']
        state.extractor.extract_all(str(state.out_dir), (960, 540), channels)

        return jsonify({
            "status": "ok",
            "channels": channels,
            "time": time.time() - t0
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/near_clip_offset', methods=['POST'])
def api_near_clip_offset():
    """
    Set near clip offset to skip through geometry near camera.
    Useful for interior views where exterior walls block the view.

    POST body: {"offset_mm": 1000}  (e.g., 1000mm = 1 meter)
    """
    if not state.extractor:
        return jsonify({"error": "No mesh loaded"}), 400

    data = request.json or {}
    offset = float(data.get('offset_mm', 0))

    if hasattr(state.extractor, 'set_near_clip_offset'):
        state.extractor.set_near_clip_offset(offset)
        return jsonify({
            "status": "ok",
            "offset_mm": offset,
            "message": f"Near clip offset set to {offset}mm. Re-extract to apply."
        })
    else:
        return jsonify({"error": "Extractor doesn't support near clip offset"}), 400


@app.route('/api/camera', methods=['GET'])
def api_camera():
    import requests

    # Try to trigger Revit export
    try:
        resp = requests.get("http://localhost:48884/revit_mcp/export_camera/", timeout=5)
        result = resp.json()
        print(f"Revit export: {result}")
    except Exception as e:
        print(f"Revit not available: {e}")
    
    # Load camera.json
    json_path = Path(r"C:\Users\jerro\Desktop\channel_test\camera.json")
    
    if state.mesh_path:
        alt_path = Path(state.mesh_path).parent / "camera.json"
        if alt_path.exists():
            json_path = alt_path
    
    if json_path.exists():
        with open(json_path) as f:
            cam = json.load(f)
        
        # Convert feet to mm
        FEET_TO_MM = 304.8
        
        eye = np.array(cam["Eye"]) * FEET_TO_MM
        forward = np.array(cam["Forward"])
        forward = forward / np.linalg.norm(forward)
        up = np.array(cam.get("Up", [0, 0, 1]))
        up = up / np.linalg.norm(up)
        
        # Store the ACTUAL Revit camera for direct use
        state.revit_camera = {
            "Eye": eye.tolist(),
            "Forward": forward.tolist(),
            "Up": up.tolist(),
            "IsPerspective": cam.get("IsPerspective", True),
            "FieldOfView": cam.get("FieldOfView", 0.785),
            "NearClip": 1.0,
            "FarClip": state.size * 5 if state.size else 100000
        }
        
        # Also compute spherical for UI sliders
        az = float(np.degrees(np.arctan2(-forward[0], forward[1])) % 360)
        el = float(np.degrees(np.arcsin(np.clip(-forward[2], -1, 1))))
        
        if state.center is not None:
            dist_to_center = np.linalg.norm(eye - state.center)
            distance = dist_to_center / state.size
        else:
            distance = 1.5
        
        print(f"Revit camera stored: eye={eye}, forward={forward}")
        print(f"UI: az={az:.1f}°, el={el:.1f}°, dist={distance:.2f}x")
        
        return jsonify({
            "status": "ok",
            "azimuth": az,
            "elevation": el,
            "distance": distance,
            "viewName": cam.get("ViewName", "Unknown"),
            "timestamp": cam.get("Timestamp", ""),
            "useRevitDirect": True  # Tell UI we have direct camera
        })
    
    return jsonify({"error": "No camera.json found"}), 404


@app.route('/api/extract', methods=['POST'])
def api_extract():
    if state.extractor is None:
        if state.mesh_path:
            load_mesh(state.mesh_path)
        else:
            return jsonify({"error": "No mesh loaded"}), 400
    
    data = request.json
    channels = data.get('channels', ['depth'])
    resolution = tuple(data.get('resolution', [960, 540]))
    use_revit_camera = data.get('useRevitCamera', False)
    
    t0 = time.time()
    
    # Use Revit camera directly if available and requested
    if use_revit_camera and state.revit_camera:
        print("Using Revit camera directly")
        camera = state.revit_camera
    else:
        azimuth = data.get('azimuth', 45)
        elevation = data.get('elevation', 25)
        distance = data.get('distance', 1.5)
        camera = get_camera(azimuth, elevation, distance)
    
    state.extractor.update_camera(camera)
    state.extractor.extract_all(str(state.out_dir), resolution, channels)
    
    elapsed = time.time() - t0
    
    results = {}
    for ch in channels:
        p = state.out_dir / f"{ch}.png"
        if p.exists():
            with open(p, 'rb') as f:
                results[ch] = base64.b64encode(f.read()).decode('utf-8')
    
    return jsonify({
        "status": "ok",
        "time": elapsed,
        "channels": results
    })


def load_mesh(path):
    print(f"Loading: {path}")
    t0 = time.time()
    
    state.mesh = trimesh.load(path)
    if hasattr(state.mesh, 'to_geometry'):
        state.mesh = state.mesh.to_geometry()
    
    state.mesh_path = path
    state.center = state.mesh.centroid
    state.bounds = state.mesh.bounds
    state.size = np.linalg.norm(state.bounds[1] - state.bounds[0])
    
    camera = get_camera(45, 25, 1.5)
    state.extractor = WarpChannelExtractor(path, camera, state.bounds.flatten())
    
    # Pre-compile
    state.extractor.extract_all(str(state.out_dir), (240, 135), ["depth"])
    
    elapsed = time.time() - t0
    print(f"Loaded in {elapsed:.2f}s")
    return elapsed


def get_camera(azimuth, elevation, distance):
    if state.center is None:
        return None
    
    az = np.radians(azimuth)
    el = np.radians(elevation)
    dist = state.size * distance
    
    eye = state.center + np.array([
        dist * np.cos(el) * np.sin(az),
        -dist * np.cos(el) * np.cos(az),
        dist * np.sin(el)
    ])
    
    forward = state.center - eye
    forward = forward / np.linalg.norm(forward)
    
    return {
        "Eye": eye.tolist(),
        "Forward": forward.tolist(),
        "Up": [0, 0, 1],
        "IsPerspective": True,
        "FieldOfView": 0.785,
        "NearClip": 1.0,
        "FarClip": state.size * 5
    }


def get_enhancer():
    """Lazy load the AI enhancer - completely free GPU first."""
    if state.enhancer is None:
        print("Freeing GPU memory for AI...")
        import torch
        import gc
        
        # Completely destroy the extractor
        if state.extractor is not None:
            state.extractor = None
        
        # Force Warp cleanup
        wp.synchronize()
        
        # Multiple rounds of cleanup
        for _ in range(3):
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.synchronize()
        
        print("Loading AI enhancer...")
        from ai_enhancer import ChannelEnhancer
        state.enhancer = ChannelEnhancer()
        print("Enhancer ready!")
    return state.enhancer


@app.route('/')
def index():
    return send_file('render_ui.html')

@app.route('/api/extract_from_image', methods=['POST'])
def api_extract_from_image():
    """
    Extract channels (depth, normals, edges, AO, shadow) from a 2D image using AI.
    No mesh required - works with any screenshot or render.

    POST body (JSON):
        channels: list of channels to extract (default: all)

    Or POST with multipart/form-data:
        file: image file to extract from
        channels: comma-separated list (optional)

    If no file provided, uses the existing base.png
    """
    from image_channels import get_image_extractor

    t0 = time.time()

    try:
        # Get image - either from upload or existing base
        if request.files and 'file' in request.files:
            file = request.files['file']
            img = Image.open(file.stream).convert('RGB')
            # Also save as base
            base_path = state.out_dir / "base.png"
            img.save(base_path, 'PNG')
            print(f"Using uploaded image: {file.filename}")
        else:
            base_path = state.out_dir / "base.png"
            if not base_path.exists():
                return jsonify({"error": "No base image. Upload an image first."}), 400
            img = Image.open(base_path).convert('RGB')
            print("Using existing base.png")

        # Get channels to extract
        if request.is_json:
            data = request.json or {}
            channels = data.get('channels', ['depth', 'normals', 'edges', 'ao', 'shadow'])
        else:
            channels_str = request.form.get('channels', '')
            if channels_str:
                channels = [c.strip() for c in channels_str.split(',')]
            else:
                channels = ['depth', 'normals', 'edges', 'ao', 'shadow']

        # Free GPU if AI enhancer is loaded
        if state.enhancer is not None:
            print("Freeing AI enhancer for depth estimation...")
            state.enhancer = None
            import gc
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

        # Extract channels
        extractor = get_image_extractor()
        results = extractor.extract_all(img, str(state.out_dir), channels)

        # Build response with base64 images
        channel_data = {}
        for ch_name in results:
            ch_path = state.out_dir / f"{ch_name}.png"
            if ch_path.exists():
                with open(ch_path, 'rb') as f:
                    channel_data[ch_name] = base64.b64encode(f.read()).decode('utf-8')

        return jsonify({
            "status": "ok",
            "channels": list(results.keys()),
            "time": time.time() - t0,
            "images": channel_data
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/upload_base', methods=['POST'])
def api_upload_base():
    """Upload a base image for AI enhancement."""
    try:
        if not request.files:
            return jsonify({"error": "No files in request"}), 400
        
        file = request.files.get('file')
        if not file or not file.filename:
            return jsonify({"error": "No file selected"}), 400
        
        # Load image
        img = Image.open(file.stream).convert('RGB')
        
        # Save as base.png
        base_path = state.out_dir / "base.png"
        img.save(base_path, 'PNG')
        
        print(f"Base image saved: {base_path} ({img.size})")
        
        # Return as base64
        with open(base_path, 'rb') as f:
            b64 = base64.b64encode(f.read()).decode('utf-8')
        
        return jsonify({
            "status": "ok",
            "size": list(img.size),
            "image": b64
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
def clear_gpu_for_ai():
    """Free GPU memory before loading AI models."""
    import torch
    import gc
    
    print("Clearing GPU for AI...")
    state.extractor = None
    wp.synchronize()
    
    for _ in range(3):
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize()

# Upscaler is now loaded per-request with get_upscaler(type) from upscaler.py
# This allows choosing between realesrgan, ultra, sd, or simple modes

# Replace the postprocess endpoint
@app.route('/api/postprocess', methods=['POST'])
def api_postprocess():
    """Apply post-processing effects."""
    data = request.json or {}
    
    # Get preset or individual settings
    preset_name = data.get('preset', 'none')
    preset = POSTPROCESS_PRESETS.get(preset_name, {}).copy()
    
    # Override with any individual settings
    for key in ['exposure', 'contrast', 'saturation', 'temperature', 'vibrance',
                'bloom_intensity', 'bloom_threshold', 'vignette', 'grain', 'sharpness',
                'ao_strength', 'edge_darkening', 'shadow_boost', 'depth_fog', 'dof_amount', 'dof_focus']:
        if key in data:
            preset[key] = data[key]
    
    # Get image to process - always use original, not already-processed
    # Priority: enhanced_original (preserved AI result) > enhanced > base
    input_path = state.out_dir / "enhanced_original.png"
    if not input_path.exists():
        input_path = state.out_dir / "enhanced.png"
        # If enhanced exists but original doesn't, create the backup now
        if input_path.exists():
            import shutil
            shutil.copy(input_path, state.out_dir / "enhanced_original.png")
            input_path = state.out_dir / "enhanced_original.png"
    if not input_path.exists():
        input_path = state.out_dir / "base.png"

    if not input_path.exists():
        return jsonify({"error": "No image to process"}), 400
    
    t0 = time.time()
    
    try:
        pp = get_postprocessor()
        
        # Load image and channels
        img = Image.open(input_path).convert('RGB')
        
        depth = None
        edges = None
        shadow = None
        ao = None
        
        depth_path = state.out_dir / "depth.png"
        if depth_path.exists():
            depth = Image.open(depth_path)
        
        edges_path = state.out_dir / "edges.png"
        if edges_path.exists():
            edges = Image.open(edges_path)
        
        shadow_path = state.out_dir / "shadow.png"
        if shadow_path.exists():
            shadow = Image.open(shadow_path)
        
        ao_path = state.out_dir / "ao.png"
        if ao_path.exists():
            ao = Image.open(ao_path)
        
        # Process
        result = pp.process(
            image=img,
            depth=depth,
            edges=edges,
            shadow=shadow,
            ao=ao,
            **preset
        )
        
        # Save
        output_path = state.out_dir / "postprocessed.png"
        result.save(output_path)
        
        # Also update enhanced for upscaling
        result.save(state.out_dir / "enhanced.png")
        
        with open(output_path, 'rb') as f:
            result_b64 = base64.b64encode(f.read()).decode('utf-8')
        
        return jsonify({
            "status": "ok",
            "time": time.time() - t0,
            "image": result_b64,
            "preset": preset_name
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
    
@app.route('/api/upscale', methods=['POST'])
def api_upscale():
    """
    4x upscale the enhanced image.

    Options:
        upscaler: "realesrgan" (fast), "ultra" (slow, max quality), "sd" (creative), "simple"
        prompt: Text prompt for SD/ultra modes
        num_passes: For ultra mode, 1-3 refinement passes (default 2)
        refinement_strength: For ultra mode, 0.15-0.35 (default 0.25)
        refinement_steps: For ultra mode, 20-50 (default 30)
        return_path: If true, return file path instead of base64 (faster for large images)
    """
    from upscaler import get_upscaler

    data = request.json or {}
    upscaler_type = data.get('upscaler', 'realesrgan')
    prompt = data.get('prompt', 'highly detailed architectural visualization, photorealistic, sharp details, professional photography')
    return_path = data.get('return_path', False)

    input_path = state.out_dir / "enhanced.png"
    if not input_path.exists():
        input_path = state.out_dir / "base.png"

    if not input_path.exists():
        return jsonify({"error": "No image to upscale. Enhance first."}), 400

    t0 = time.time()
    print(f"\n=== Upscaling with {upscaler_type} ===")

    try:
        upscaler = get_upscaler(upscaler_type)
        output_path = state.out_dir / "upscaled.png"

        # Build kwargs for different upscaler types
        kwargs = {"prompt": prompt}

        if upscaler_type == "ultra":
            # Pass depth map for better structure preservation
            depth_path = state.out_dir / "depth.png"
            if depth_path.exists():
                kwargs["depth_path"] = str(depth_path)

            kwargs["num_passes"] = data.get('num_passes', 2)
            kwargs["refinement_strength"] = data.get('refinement_strength', 0.25)
            kwargs["refinement_steps"] = data.get('refinement_steps', 30)
            kwargs["tile_size"] = data.get('tile_size', 768)

        upscaler.upscale(str(input_path), str(output_path), **kwargs)

        elapsed = time.time() - t0
        print(f"Upscale complete in {elapsed:.1f}s")

        # Return path or base64
        if return_path:
            return jsonify({
                "status": "ok",
                "time": elapsed,
                "upscaler": upscaler_type,
                "path": str(output_path),
                "url": "/channel/upscaled"
            })
        else:
            with open(output_path, 'rb') as f:
                result_b64 = base64.b64encode(f.read()).decode('utf-8')

            return jsonify({
                "status": "ok",
                "time": elapsed,
                "upscaler": upscaler_type,
                "image": result_b64
            })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
@app.route('/api/load', methods=['POST'])
def api_load():
    try:
        # Check for file upload FIRST (before any JSON checks)
        if request.files:
            file = request.files.get('file')
            if file and file.filename:
                temp_path = state.out_dir / file.filename
                file.save(temp_path)
                elapsed = load_mesh(str(temp_path))
                return jsonify({
                    "status": "ok",
                    "time": elapsed,
                    "name": file.filename,
                    "triangles": len(state.mesh.faces)
                })
        
        # Then check for JSON body
        data = request.get_json(silent=True) or {}
        path = data.get('path')
        
        if path:
            if not Path(path).exists():
                return jsonify({"error": f"File not found: {path}"}), 400
            
            elapsed = load_mesh(path)
            return jsonify({
                "status": "ok",
                "time": elapsed,
                "name": Path(path).name,
                "triangles": len(state.mesh.faces)
            })
        
        return jsonify({"error": "No file or path provided"}), 400
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/api/load_base_from_folder', methods=['POST'])
def api_load_base_from_folder():
    """Try to find and load a render image from the mesh folder."""
    if state.mesh_path is None:
        return jsonify({"error": "No mesh loaded"}), 400
    
    mesh_folder = Path(state.mesh_path).parent
    
    # Look for common render file names
    candidates = [
        "render.png", "render.jpg",
        "base.png", "base.jpg", 
        "view.png", "view.jpg",
        Path(state.mesh_path).stem + ".png",
        Path(state.mesh_path).stem + ".jpg",
    ]
    
    for name in candidates:
        img_path = mesh_folder / name
        if img_path.exists():
            img = Image.open(img_path).convert('RGB')
            
            # Save as base.png
            base_path = state.out_dir / "base.png"
            img.save(base_path, 'PNG')
            
            with open(base_path, 'rb') as f:
                b64 = base64.b64encode(f.read()).decode('utf-8')
            
            return jsonify({
                "status": "ok",
                "name": name,
                "size": img.size,
                "image": b64
            })
    
    return jsonify({"error": f"No render found in {mesh_folder}"}), 404


@app.route('/api/debug_camera', methods=['GET'])
def api_debug_camera():
    if state.center is None:
        return jsonify({"error": "No mesh loaded"})
    
    with open(r"C:\Users\jerro\Desktop\channel_test\camera.json") as f:
        cam = json.load(f)
    
    eye = np.array(cam["Eye"])
    forward = np.array(cam["Forward"])
    
    # Where is Revit looking? (eye + forward * some_distance)
    look_at = eye + forward * 50  # 50 feet ahead
    
    return jsonify({
        "mesh_center": state.center.tolist(),
        "mesh_bounds": state.bounds.tolist(),
        "revit_eye": eye.tolist(),
        "revit_forward": forward.tolist(),
        "revit_look_at": look_at.tolist(),
        "distance_eye_to_center": float(np.linalg.norm(eye - state.center))
    })
@app.route('/api/enhance', methods=['POST'])
def api_enhance():
    data = request.json

    prompt = data.get('prompt', 'architectural visualization, photorealistic')
    negative = data.get('negative', 'blurry, distorted, ugly, deformed')
    strength = float(data.get('strength', 0.8))
    controlnet_strength = float(data.get('controlnet_strength', 1.0))  # Structure preservation
    guidance = float(data.get('guidance', 7.5))
    use_depth = data.get('use_depth', True)
    use_normals = data.get('use_normals', False)
    use_edges = data.get('use_edges', False)
    use_segmentation = data.get('use_segmentation', False)
    
    # Get base image
    base_path = state.out_dir / "base.png"
    if not base_path.exists():
        base_path = state.out_dir / "depth.png"
    
    if not base_path.exists():
        return jsonify({"error": "No base image. Extract channels or upload first."}), 400
    
    t0 = time.time()
    
    try:
        enhancer = get_enhancer()
        
        base_img = Image.open(base_path).convert('RGB')
        w, h = base_img.size
        
        aspect = w / h
        if aspect > 1:
            new_w = 512
            new_h = (int(512 / aspect) // 8) * 8
        else:
            new_h = 512
            new_w = (int(512 * aspect) // 8) * 8
        new_h = max(new_h, 64)
        new_w = max(new_w, 64)
        
        # Get channel paths
        depth_path = state.out_dir / "depth.png" if use_depth else None
        edges_path = state.out_dir / "edges.png" if use_edges else None
        normals_path = state.out_dir / "normals.png" if use_normals else None
        seg_path = state.out_dir / "object_id.png" if use_segmentation else None
        
        result = enhancer.enhance(
            base_path=str(base_path),
            depth_path=str(depth_path) if depth_path and depth_path.exists() else None,
            edges_path=str(edges_path) if edges_path and edges_path.exists() else None,
            normals_path=str(normals_path) if normals_path and normals_path.exists() else None,
            segmentation_path=str(seg_path) if seg_path and seg_path.exists() else None,
            prompt=prompt,
            negative_prompt=negative,
            num_inference_steps=25,
            guidance_scale=guidance,
            controlnet_conditioning_scale=controlnet_strength,
            strength=strength,
            width=new_w,
            height=new_h
        )
        
        result = result.resize((w, h), Image.Resampling.LANCZOS)
        
        output_path = state.out_dir / "enhanced.png"
        result.save(output_path)

        # Save original for post-processing (so adjustments don't stack)
        original_path = state.out_dir / "enhanced_original.png"
        result.save(original_path)

        with open(output_path, 'rb') as f:
            result_b64 = base64.b64encode(f.read()).decode('utf-8')

        return jsonify({
            "status": "ok",
            "time": time.time() - t0,
            "image": result_b64
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/enhance_selective', methods=['POST'])
def api_enhance_selective():
    """Selective enhancement: strict on building, creative on environment."""
    data = request.json

    prompt_building = data.get('prompt_building', 'architectural photography, photorealistic building, detailed materials')
    prompt_environment = data.get('prompt_environment', 'beautiful sky, lush green landscaping, professional photography')
    negative_prompt = data.get('negative', 'blurry, distorted, ugly, deformed')
    building_strength = data.get('building_strength', 0.25)
    environment_strength = data.get('environment_strength', 0.6)
    building_controlnet = data.get('building_controlnet', 1.0)
    environment_controlnet = data.get('environment_controlnet', 0.3)
    depth_threshold = data.get('depth_threshold', 0.7)
    guidance = data.get('guidance', 7.5)

    # Get base image
    base_path = state.out_dir / "base.png"
    if not base_path.exists():
        return jsonify({"error": "No base image. Upload first."}), 400

    depth_path = state.out_dir / "depth.png"
    if not depth_path.exists():
        return jsonify({"error": "No depth channel. Extract channels first."}), 400

    t0 = time.time()

    try:
        enhancer = get_enhancer()

        base_img = Image.open(base_path).convert('RGB')
        w, h = base_img.size

        aspect = w / h
        if aspect > 1:
            new_w = 512
            new_h = (int(512 / aspect) // 8) * 8
        else:
            new_h = 512
            new_w = (int(512 * aspect) // 8) * 8
        new_h = max(new_h, 64)
        new_w = max(new_w, 64)

        result = enhancer.enhance_selective(
            base_path=str(base_path),
            depth_path=str(depth_path),
            prompt_building=prompt_building,
            prompt_environment=prompt_environment,
            negative_prompt=negative_prompt,
            building_strength=building_strength,
            environment_strength=environment_strength,
            building_controlnet=building_controlnet,
            environment_controlnet=environment_controlnet,
            depth_threshold=depth_threshold,
            guidance_scale=guidance,
            width=new_w,
            height=new_h
        )

        result = result.resize((w, h), Image.Resampling.LANCZOS)

        output_path = state.out_dir / "enhanced.png"
        result.save(output_path)

        # Save original for post-processing
        original_path = state.out_dir / "enhanced_original.png"
        result.save(original_path)

        with open(output_path, 'rb') as f:
            result_b64 = base64.b64encode(f.read()).decode('utf-8')

        return jsonify({
            "status": "ok",
            "time": time.time() - t0,
            "image": result_b64
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/inpaint_environment', methods=['POST'])
def api_inpaint_environment():
    """
    Generate environment around building using inpainting.

    The building stays 100% UNTOUCHED - only sky, landscape, context are generated.
    Uses depth map to auto-mask building vs environment.

    POST body:
        prompt: What environment to generate (e.g., "blue sky, green lawn, trees")
        negative_prompt: What to avoid
        threshold: Depth threshold for building detection (0-1, default 0.3)
        expand_pixels: Safety margin around building (default 10)
        feather: Mask edge blur (default 15)
        steps: Inference steps (default 30)
        guidance: Prompt guidance (default 7.5)
        model: "sd15" (faster) or "sdxl" (higher quality)
        seed: Random seed (optional)
    """
    from render.enhance.inpainting import get_inpainter

    data = request.json or {}

    prompt = data.get('prompt', 'beautiful blue sky with clouds, green grass lawn, trees, professional architectural photography, golden hour lighting')
    negative_prompt = data.get('negative_prompt', 'ugly, blurry, low quality, distorted, cartoon, anime, oversaturated')
    threshold = float(data.get('threshold', 0.3))
    expand_pixels = int(data.get('expand_pixels', 10))
    feather = int(data.get('feather', 15))
    steps = int(data.get('steps', 30))
    guidance = float(data.get('guidance', 7.5))
    model_type = data.get('model', 'sd15')
    seed = data.get('seed', None)

    # Get base image and depth
    base_path = state.out_dir / "base.png"
    if not base_path.exists():
        return jsonify({"error": "No base image. Upload first."}), 400

    depth_path = state.out_dir / "depth.png"
    if not depth_path.exists():
        return jsonify({"error": "No depth channel. Extract channels first (use 'Extract from Image' button)."}), 400

    t0 = time.time()

    try:
        # Free other AI models to make room
        if state.enhancer is not None:
            print("Freeing AI enhancer for inpainting...")
            state.enhancer = None
            import gc
            gc.collect()
            torch.cuda.empty_cache()

        # Load images
        base_img = Image.open(base_path).convert('RGB')
        depth_img = Image.open(depth_path).convert('L')

        print(f"Inpainting environment: model={model_type}, threshold={threshold}")
        print(f"  Prompt: {prompt[:60]}...")

        # Get inpainter
        inpainter = get_inpainter(model_type)

        # Generate environment
        result = inpainter.generate_environment(
            image=base_img,
            depth=depth_img,
            prompt=prompt,
            negative_prompt=negative_prompt,
            threshold=threshold,
            expand_pixels=expand_pixels,
            feather=feather,
            num_inference_steps=steps,
            guidance_scale=guidance,
            seed=seed
        )

        # Save results
        output_path = state.out_dir / "enhanced.png"
        result['result'].save(output_path)

        # Save mask for debugging
        mask_path = state.out_dir / "inpaint_mask.png"
        result['building_mask'].save(mask_path)

        # Save original for post-processing
        original_path = state.out_dir / "enhanced_original.png"
        result['result'].save(original_path)

        elapsed = time.time() - t0
        print(f"Environment generation complete in {elapsed:.1f}s")

        # Return URL instead of base64 for large images
        return jsonify({
            "status": "ok",
            "time": elapsed,
            "model": model_type,
            "url": "/channel/enhanced",
            "mask_url": "/channel/inpaint_mask",
            "path": str(output_path)
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/channel/<name>')
def get_channel(name):
    p = state.out_dir / f"{name}.png"
    if p.exists():
        return send_file(p, mimetype='image/png')
    return "Not found", 404


# Pre-load default mesh
DEFAULT_MESH = "C:\\Users\\jerro\\Desktop\\channel_test\\Small gothic cottage JR 3D View.obj"
if Path(DEFAULT_MESH).exists():
    load_mesh(DEFAULT_MESH)

print("\n=== SERVER READY ===")
print("Open http://localhost:5000")

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, threaded=False)