"""
Physics Analysis Tools for MCP

Exposes structural, thermal, lighting, and acoustic analysis capabilities
through the MCP interface, enabling LLM agents to perform building physics
calculations and generate detail drawings.
"""

import json
import base64
import io
from typing import List, Dict, Optional, Any
from mcp.server.fastmcp import Context
from .registry import mcp, register_tool

# Import physics modules
import sys
sys.path.insert(0, '..')
from physics import (
    # Analyzers
    StructuralAnalyzer,
    ThermalAnalyzer,
    LightingAnalyzer,
    AcousticAnalyzer,
    # Visualizers
    StructuralVisualizer,
    ThermalVisualizer,
    LightingVisualizer,
    AcousticVisualizer,
    # Assemblies (thermal materials)
    Material,
    MaterialCategory,
    Layer,
    LayeredAssembly,
    DetailRenderer,
    get_all_assembly_presets,
    # Connections
    FastenerEstimator,
    ConnectionRenderer,
    # IFC Import
    IFC_IMPORT_AVAILABLE,
)
# Import structural Material class separately (different from assembly Material)
from physics.structural import Material as StructuralMaterial

if IFC_IMPORT_AVAILABLE:
    from physics import IFCImporter, import_ifc_assemblies


def format_response(response: Any) -> str:
    """Format response as JSON string."""
    if isinstance(response, dict):
        return json.dumps(response, indent=2)
    return str(response)


# =========================================================
# STRUCTURAL ANALYSIS TOOLS
# =========================================================

@mcp.tool()
@register_tool
async def analyze_beam(
    span_ft: float,
    tributary_width_ft: float,
    dead_load_psf: float = 15.0,
    live_load_psf: float = 40.0,
    material: str = "wood_spf",
    depth_in: float = 9.25,
    width_in: float = 3.5,
    ctx: Context = None
) -> str:
    """
    Analyze a beam for structural adequacy.

    Args:
        span_ft: Beam span in feet
        tributary_width_ft: Tributary width in feet
        dead_load_psf: Dead load in pounds per square foot (default 15)
        live_load_psf: Live load in pounds per square foot (default 40)
        material: Material type - 'wood_spf', 'wood_df', 'steel_a36', 'steel_a992'
        depth_in: Beam depth in inches
        width_in: Beam width in inches

    Returns:
        JSON with beam analysis results including stress ratios and pass/fail status
    """
    analyzer = StructuralAnalyzer()

    # Get material properties using class methods
    materials = {
        'wood_spf': StructuralMaterial.wood_spf(),
        'wood_df': StructuralMaterial.wood_df(),
        'steel_a36': StructuralMaterial.steel_a36(),
        'steel_a992': StructuralMaterial.steel_a992(),
    }
    mat = materials.get(material, StructuralMaterial.wood_spf())

    # Convert tributary loads to uniform load (plf)
    uniform_load_plf = (dead_load_psf + live_load_psf) * tributary_width_ft

    result = analyzer.analyze_simple_beam(
        span_ft=span_ft,
        width_in=width_in,
        depth_in=depth_in,
        material=mat,
        uniform_load_plf=uniform_load_plf
    )

    return format_response({
        "status": "success",
        "analysis": "beam",
        "input": {
            "span_ft": span_ft,
            "tributary_width_ft": tributary_width_ft,
            "dead_load_psf": dead_load_psf,
            "live_load_psf": live_load_psf,
            "uniform_load_plf": round(uniform_load_plf, 1),
            "size": f"{width_in}x{depth_in}"
        },
        "result": {
            "passes": result.passes,
            "max_stress_psi": round(result.max_stress_psi, 0),
            "allowable_stress_psi": round(result.allowable_stress_psi, 0),
            "utilization_ratio": round(result.utilization_ratio, 3),
            "actual_deflection_in": round(result.max_deflection_in, 3),
            "allowable_deflection_in": round(result.allowable_deflection_in, 3),
            "warnings": result.warnings
        }
    })


@mcp.tool()
@register_tool
async def analyze_column(
    height_ft: float,
    axial_load_lbs: float,
    material: str = "wood_spf",
    depth_in: float = 5.5,
    width_in: float = 5.5,
    unbraced_length_ft: Optional[float] = None,
    ctx: Context = None
) -> str:
    """
    Analyze a column for structural adequacy including buckling.

    Args:
        height_ft: Column height in feet
        axial_load_lbs: Axial load in pounds
        material: Material type - 'wood_spf', 'wood_df', 'steel_a36', 'steel_a992'
        depth_in: Column depth in inches
        width_in: Column width in inches
        unbraced_length_ft: Unbraced length (defaults to full height)

    Returns:
        JSON with column analysis including buckling check
    """
    analyzer = StructuralAnalyzer()

    # Get material properties using class methods
    materials = {
        'wood_spf': StructuralMaterial.wood_spf(),
        'wood_df': StructuralMaterial.wood_df(),
        'steel_a36': StructuralMaterial.steel_a36(),
        'steel_a992': StructuralMaterial.steel_a992(),
    }
    mat = materials.get(material, StructuralMaterial.wood_spf())

    result = analyzer.analyze_column(
        height_ft=height_ft,
        width_in=width_in,
        depth_in=depth_in,
        material=mat,
        axial_load_lbs=axial_load_lbs
    )

    return format_response({
        "status": "success",
        "analysis": "column",
        "input": {
            "height_ft": height_ft,
            "size": f"{width_in}x{depth_in}",
            "axial_load_lbs": axial_load_lbs
        },
        "result": {
            "passes": result.passes,
            "utilization_ratio": round(result.utilization_ratio, 3),
            "slenderness_ratio": round(result.slenderness_ratio, 2),
            "allowable_load_lbs": round(result.allowable_load_lbs, 0),
            "applied_load_lbs": round(result.applied_load_lbs, 0),
            "buckling_mode": result.buckling_mode,
            "warnings": result.warnings,
            "recommendations": result.recommendations
        }
    })


@mcp.tool()
@register_tool
async def analyze_floor_system(
    span_ft: float,
    floor_width_ft: float = 12.0,
    dead_load_psf: float = 15.0,
    live_load_psf: float = 40.0,
    ctx: Context = None
) -> str:
    """
    Analyze a floor joist system and get recommended joist size.

    Args:
        span_ft: Joist span in feet
        floor_width_ft: Floor width in feet (perpendicular to joists)
        dead_load_psf: Dead load in PSF
        live_load_psf: Live load in PSF

    Returns:
        JSON with floor system analysis including recommended joist size
    """
    analyzer = StructuralAnalyzer()

    result = analyzer.analyze_floor_system(
        span_ft=span_ft,
        floor_width_ft=floor_width_ft,
        dead_load_psf=dead_load_psf,
        live_load_psf=live_load_psf
    )

    return format_response({
        "status": "success",
        "analysis": "floor_system",
        "input": {
            "span_ft": span_ft,
            "floor_width_ft": floor_width_ft,
            "dead_load_psf": dead_load_psf,
            "live_load_psf": live_load_psf
        },
        "result": {
            "passes": result.passes,
            "joist_size": result.joist_size,
            "joist_spacing_in": result.joist_spacing_in,
            "joist_utilization": round(result.joist_utilization, 3),
            "total_depth_in": result.total_depth_in,
            "deflection_in": round(result.deflection_in, 3),
            "allowable_deflection_in": round(result.allowable_deflection_in, 3),
            "vibration_check": result.vibration_check,
            "warnings": result.warnings,
            "recommendations": result.recommendations
        }
    })


# =========================================================
# THERMAL ANALYSIS TOOLS
# =========================================================

@mcp.tool()
@register_tool
async def analyze_thermal_assembly(
    assembly_name: str,
    interior_temp_f: float = 70.0,
    exterior_temp_f: float = 0.0,
    relative_humidity_pct: float = 40.0,
    ctx: Context = None
) -> str:
    """
    Analyze thermal performance of a wall/floor/roof assembly.

    Args:
        assembly_name: Preset assembly name (use list_assembly_presets to see options)
        interior_temp_f: Interior temperature in Fahrenheit
        exterior_temp_f: Exterior design temperature in Fahrenheit
        relative_humidity_pct: Interior relative humidity percentage

    Returns:
        JSON with R-value, U-factor, temperature profile, and condensation risk
    """
    assembly = _get_assembly_by_name(assembly_name)

    if assembly is None:
        return format_response({
            "status": "error",
            "message": f"Unknown assembly: {assembly_name}",
            "available_presets": _get_all_preset_names()
        })

    # Get temperature profile
    profile = assembly.get_temperature_profile(interior_temp_f, exterior_temp_f)

    # Check condensation risk
    condensation_result = assembly.find_condensation_plane(
        interior_temp_f, exterior_temp_f, relative_humidity_pct
    )

    # Format condensation risk
    if condensation_result is None:
        condensation_risk = {
            "risk_level": "low",
            "message": "No condensation risk detected"
        }
    else:
        depth_in, layer_name, dew_point = condensation_result
        condensation_risk = {
            "risk_level": "high",
            "depth_in": round(float(depth_in), 2),
            "layer": layer_name,
            "dew_point_f": round(float(dew_point), 1),
            "message": f"Condensation risk at {layer_name} ({depth_in:.1f}\" from interior)"
        }

    return format_response({
        "status": "success",
        "analysis": "thermal",
        "assembly": {
            "name": assembly.name,
            "type": assembly.assembly_type,
            "total_thickness_in": round(assembly.total_thickness_in, 2),
            "r_value": round(assembly.total_r_value, 1),
            "u_factor": round(assembly.u_factor, 4),
        },
        "temperature_profile": [
            {"position_in": round(p, 2), "temp_f": round(t, 1), "layer": l}
            for p, t, l in profile
        ],
        "condensation_risk": condensation_risk
    })


@mcp.tool()
@register_tool
async def calculate_heat_loss(
    floor_area_sf: float,
    wall_area_sf: float,
    window_area_sf: float,
    ceiling_area_sf: float,
    wall_r_value: float = 21.0,
    ceiling_r_value: float = 49.0,
    window_u_factor: float = 0.30,
    design_temp_diff_f: float = 70.0,
    ach50: float = 3.0,
    ceiling_height_ft: float = 9.0,
    ctx: Context = None
) -> str:
    """
    Calculate building heat loss using simplified Manual J method.

    Args:
        floor_area_sf: Floor area in square feet
        wall_area_sf: Gross wall area in square feet
        window_area_sf: Window area in square feet
        ceiling_area_sf: Ceiling area in square feet
        wall_r_value: Wall assembly R-value
        ceiling_r_value: Ceiling assembly R-value
        window_u_factor: Window U-factor
        design_temp_diff_f: Indoor-outdoor temperature difference
        ach50: Air changes per hour at 50 Pa (blower door test)
        ceiling_height_ft: Ceiling height in feet

    Returns:
        JSON with heat loss breakdown and total BTU/hr
    """
    analyzer = ThermalAnalyzer()

    result = analyzer.calculate_heat_loss(
        floor_area_sf=floor_area_sf,
        wall_area_sf=wall_area_sf,
        window_area_sf=window_area_sf,
        ceiling_area_sf=ceiling_area_sf,
        wall_r_value=wall_r_value,
        ceiling_r_value=ceiling_r_value,
        window_u_factor=window_u_factor,
        design_temp_diff=design_temp_diff_f,
        ach50=ach50,
        ceiling_height_ft=ceiling_height_ft
    )

    return format_response({
        "status": "success",
        "analysis": "heat_loss",
        "result": {
            "wall_loss_btuh": round(result.wall_loss, 0),
            "window_loss_btuh": round(result.window_loss, 0),
            "ceiling_loss_btuh": round(result.ceiling_loss, 0),
            "infiltration_loss_btuh": round(result.infiltration_loss, 0),
            "total_loss_btuh": round(result.total_loss, 0),
            "btuh_per_sf": round(result.btuh_per_sf, 2),
            "recommendations": result.recommendations
        }
    })


# =========================================================
# LIGHTING ANALYSIS TOOLS
# =========================================================

@mcp.tool()
@register_tool
async def analyze_daylighting(
    room_depth_ft: float,
    room_width_ft: float,
    ceiling_height_ft: float,
    window_area_sf: float,
    window_head_height_ft: float,
    glazing_vlt: float = 0.70,
    space_type: str = "office",
    ctx: Context = None
) -> str:
    """
    Analyze daylighting potential for a space.

    Args:
        room_depth_ft: Room depth (perpendicular to window) in feet
        room_width_ft: Room width (parallel to window) in feet
        ceiling_height_ft: Ceiling height in feet
        window_area_sf: Total window area in square feet
        window_head_height_ft: Window head height from floor
        glazing_vlt: Visible light transmittance (0-1, typical 0.70)
        space_type: 'office', 'residential', 'classroom', 'retail', 'warehouse'

    Returns:
        JSON with daylight factor, daylight zone depth, and recommendations
    """
    analyzer = LightingAnalyzer()

    result = analyzer.analyze_daylight(
        room_depth_ft=room_depth_ft,
        room_width_ft=room_width_ft,
        ceiling_height_ft=ceiling_height_ft,
        window_area_sf=window_area_sf,
        window_head_height_ft=window_head_height_ft,
        glazing_vlt=glazing_vlt,
        space_type=space_type
    )

    return format_response({
        "status": "success",
        "analysis": "daylighting",
        "result": {
            "daylight_factor_pct": round(result.daylight_factor * 100, 1),
            "daylight_zone_depth_ft": round(result.daylight_zone_depth, 1),
            "window_to_floor_ratio": round(result.window_to_floor_ratio, 3),
            "meets_target": result.meets_target,
            "target_lux": result.target_lux,
            "recommendations": result.recommendations
        }
    })


@mcp.tool()
@register_tool
async def calculate_electric_lighting(
    room_area_sf: float,
    target_footcandles: float,
    fixture_lumens: float = 3000.0,
    coefficient_of_utilization: float = 0.70,
    light_loss_factor: float = 0.85,
    ctx: Context = None
) -> str:
    """
    Calculate required electric lighting using lumen method.

    Args:
        room_area_sf: Room area in square feet
        target_footcandles: Target illumination in footcandles
        fixture_lumens: Lumens per fixture
        coefficient_of_utilization: CU factor (0.5-0.9, typical 0.70)
        light_loss_factor: LLF for maintenance (typical 0.85)

    Returns:
        JSON with number of fixtures needed and lighting power density
    """
    analyzer = LightingAnalyzer()

    result = analyzer.calculate_electric_lighting(
        room_area_sf=room_area_sf,
        target_fc=target_footcandles,
        fixture_lumens=fixture_lumens,
        cu=coefficient_of_utilization,
        llf=light_loss_factor
    )

    return format_response({
        "status": "success",
        "analysis": "electric_lighting",
        "result": {
            "fixtures_required": result.fixtures_required,
            "total_lumens": round(result.total_lumens, 0),
            "watts_per_sf": round(result.watts_per_sf, 2),
            "achieved_footcandles": round(result.achieved_fc, 1),
            "recommendations": result.recommendations
        }
    })


# =========================================================
# ACOUSTIC ANALYSIS TOOLS
# =========================================================

@mcp.tool()
@register_tool
async def analyze_wall_stc(
    assembly_name: str,
    ctx: Context = None
) -> str:
    """
    Get STC (Sound Transmission Class) rating for a wall assembly.

    Args:
        assembly_name: Wall assembly preset name

    Returns:
        JSON with STC rating and noise reduction performance
    """
    analyzer = AcousticAnalyzer()
    presets = get_all_assembly_presets()

    if assembly_name not in presets:
        return format_response({
            "status": "error",
            "message": f"Unknown assembly: {assembly_name}",
            "available_presets": [k for k in presets.keys() if 'wall' in k.lower()]
        })

    assembly = presets[assembly_name]

    # Estimate STC based on assembly mass and layers
    total_mass = sum(
        layer.material.density_pcf * layer.thickness_in / 12
        for layer in assembly.layers
    )

    # Simplified STC estimation (mass law + construction bonus)
    base_stc = 20 * (1 + total_mass / 5)  # Mass law approximation

    # Add bonus for multiple layers, air gaps, resilient channels
    layer_count = len(assembly.layers)
    if layer_count > 4:
        base_stc += 5
    if any('insul' in l.material.name.lower() for l in assembly.layers):
        base_stc += 3

    stc = min(int(base_stc), 65)  # Cap at STC 65

    # Determine rating
    if stc >= 55:
        rating = "Excellent - Loud sounds barely audible"
    elif stc >= 50:
        rating = "Very Good - Loud speech not intelligible"
    elif stc >= 45:
        rating = "Good - Loud speech audible but not intelligible"
    elif stc >= 40:
        rating = "Fair - Normal speech audible"
    else:
        rating = "Poor - Normal speech easily understood"

    return format_response({
        "status": "success",
        "analysis": "acoustic_stc",
        "result": {
            "assembly": assembly.name,
            "estimated_stc": stc,
            "rating": rating,
            "surface_mass_psf": round(total_mass, 2),
            "recommendations": [
                "Add mass (extra drywall layer) for +3-5 STC",
                "Use resilient channels for +5-8 STC",
                "Add insulation in cavity for +3-5 STC",
                "Seal all penetrations and edges"
            ] if stc < 50 else ["Assembly meets typical residential requirements"]
        }
    })


@mcp.tool()
@register_tool
async def calculate_reverberation_time(
    room_volume_cf: float,
    surface_areas: Dict[str, float],
    occupancy_type: str = "office",
    ctx: Context = None
) -> str:
    """
    Calculate room reverberation time (RT60) using Sabine equation.

    Args:
        room_volume_cf: Room volume in cubic feet
        surface_areas: Dict of surface type to area in SF
            Example: {"gypsum_wall": 500, "carpet": 200, "acoustic_ceiling": 200}
        occupancy_type: 'office', 'classroom', 'auditorium', 'restaurant'

    Returns:
        JSON with RT60 and acoustic quality assessment
    """
    analyzer = AcousticAnalyzer()

    result = analyzer.calculate_rt60(
        room_volume_cf=room_volume_cf,
        surface_areas=surface_areas,
        occupancy_type=occupancy_type
    )

    return format_response({
        "status": "success",
        "analysis": "reverberation",
        "result": {
            "rt60_seconds": round(result.rt60, 2),
            "target_rt60": round(result.target_rt60, 2),
            "meets_target": result.meets_target,
            "total_absorption_sabins": round(result.total_absorption, 1),
            "recommendations": result.recommendations
        }
    })


# =========================================================
# ASSEMBLY & DETAIL TOOLS
# =========================================================

@mcp.tool()
@register_tool
async def list_assembly_presets(ctx: Context = None) -> str:
    """
    List all available wall, floor, and roof assembly presets.

    Returns:
        JSON with categorized list of assembly presets and their R-values
    """
    walls = {}
    floors = {}
    roofs = {}

    # Get all preset method names from LayeredAssembly
    preset_methods = [m for m in dir(LayeredAssembly)
                      if not m.startswith('_') and
                      (m.startswith('wall') or m.startswith('floor') or m.startswith('roof'))]

    for method_name in preset_methods:
        try:
            assembly = getattr(LayeredAssembly, method_name)()
            info = {
                "r_value": round(assembly.total_r_value, 1),
                "thickness_in": round(assembly.total_thickness_in, 2),
                "layers": len(assembly.layers)
            }

            if method_name.startswith('wall'):
                walls[method_name] = info
            elif method_name.startswith('floor'):
                floors[method_name] = info
            elif method_name.startswith('roof'):
                roofs[method_name] = info
        except Exception:
            pass

    return format_response({
        "status": "success",
        "presets": {
            "walls": walls,
            "floors": floors,
            "roofs": roofs
        }
    })


def _get_assembly_by_name(name: str):
    """Helper to get assembly by preset name."""
    if hasattr(LayeredAssembly, name):
        return getattr(LayeredAssembly, name)()
    return None

def _get_all_preset_names():
    """Helper to get all preset names."""
    return [m for m in dir(LayeredAssembly)
            if not m.startswith('_') and
            (m.startswith('wall') or m.startswith('floor') or m.startswith('roof'))]


@mcp.tool()
@register_tool
async def get_assembly_details(
    assembly_name: str,
    ctx: Context = None
) -> str:
    """
    Get detailed layer-by-layer breakdown of an assembly.

    Args:
        assembly_name: Name of assembly preset

    Returns:
        JSON with complete layer details including materials and R-values
    """
    assembly = _get_assembly_by_name(assembly_name)

    if assembly is None:
        return format_response({
            "status": "error",
            "message": f"Unknown assembly: {assembly_name}",
            "available_presets": _get_all_preset_names()
        })

    layers = []
    for layer in assembly.layers:
        layers.append({
            "material": layer.material.name,
            "category": layer.material.category.value,
            "thickness_in": round(layer.thickness_in, 3),
            "r_value": round(layer.r_value, 2),
            "is_framing_layer": layer.is_framing_layer,
        })

    return format_response({
        "status": "success",
        "assembly": {
            "name": assembly.name,
            "type": assembly.assembly_type,
            "total_r_value": round(assembly.total_r_value, 1),
            "u_factor": round(assembly.u_factor, 4),
            "total_thickness_in": round(assembly.total_thickness_in, 2),
            "layers": layers
        }
    })


@mcp.tool()
@register_tool
async def estimate_fasteners(
    assembly_type: str,
    area_sf: float,
    linear_ft: float = 0.0,
    ctx: Context = None
) -> str:
    """
    Estimate fastener counts for construction material takeoff.

    Args:
        assembly_type: 'wall', 'floor', or 'roof'
        area_sf: Area in square feet
        linear_ft: Linear feet of assembly (for walls, use perimeter)

    Returns:
        JSON with fastener schedule and quantities
    """
    estimator = FastenerEstimator()

    if assembly_type == "wall":
        schedule = estimator.estimate_wall_fasteners(
            wall_area_sf=area_sf,
            wall_height_ft=9.0,
            stud_spacing_in=16
        )
    elif assembly_type == "floor":
        schedule = estimator.estimate_floor_fasteners(
            floor_area_sf=area_sf,
            joist_spacing_in=16
        )
    elif assembly_type == "roof":
        schedule = estimator.estimate_roof_fasteners(
            roof_area_sf=area_sf,
            rafter_spacing_in=24,
            pitch=6.0
        )
    else:
        return format_response({
            "status": "error",
            "message": f"Unknown assembly type: {assembly_type}",
            "valid_types": ["wall", "floor", "roof"]
        })

    return format_response({
        "status": "success",
        "fastener_schedule": {
            "assembly_type": assembly_type,
            "area_sf": area_sf,
            "fasteners": {
                f.fastener_type.value: {
                    "quantity": f.quantity,
                    "description": f.description
                }
                for f in schedule.fasteners
            },
            "connectors": {
                c.connector_type.value: {
                    "quantity": c.quantity,
                    "model": c.model
                }
                for c in schedule.connectors
            }
        }
    })


# =========================================================
# IFC IMPORT TOOLS
# =========================================================

@mcp.tool()
@register_tool
async def check_ifc_support(ctx: Context = None) -> str:
    """
    Check if IFC import functionality is available.

    Returns:
        JSON with IFC support status
    """
    return format_response({
        "status": "success",
        "ifc_import_available": IFC_IMPORT_AVAILABLE,
        "message": "ifcopenshell is installed" if IFC_IMPORT_AVAILABLE
                   else "Install ifcopenshell for IFC support: pip install ifcopenshell"
    })


if IFC_IMPORT_AVAILABLE:
    @mcp.tool()
    @register_tool
    async def import_ifc_assemblies_tool(
        ifc_path: str,
        ctx: Context = None
    ) -> str:
        """
        Import wall, floor, and roof assemblies from an IFC file.

        Args:
            ifc_path: Path to IFC file

        Returns:
            JSON with imported assemblies and their layer information
        """
        try:
            importer = IFCImporter(ifc_path)
            summary = importer.get_layer_summary()

            return format_response({
                "status": "success",
                "import": summary
            })
        except Exception as e:
            return format_response({
                "status": "error",
                "message": str(e)
            })


# =========================================================
# MATERIAL REFERENCE TOOLS
# =========================================================

@mcp.tool()
@register_tool
async def list_materials(
    category: Optional[str] = None,
    ctx: Context = None
) -> str:
    """
    List available material presets.

    Args:
        category: Optional filter - 'wood', 'insulation', 'concrete', 'gypsum', etc.

    Returns:
        JSON with material presets and their thermal properties
    """
    # Get all material preset methods
    material_methods = [m for m in dir(Material) if not m.startswith('_') and callable(getattr(Material, m))]

    materials = {}
    for method_name in material_methods:
        try:
            mat = getattr(Material, method_name)()
            if category is None or category.lower() in mat.category.value.lower():
                materials[method_name] = {
                    "name": mat.name,
                    "category": mat.category.value,
                    "r_value_per_inch": mat.r_value_per_inch,
                    "density_pcf": mat.density_pcf
                }
        except:
            pass

    return format_response({
        "status": "success",
        "materials": materials
    })
