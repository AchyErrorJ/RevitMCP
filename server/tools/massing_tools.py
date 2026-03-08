"""
Generative Massing Tools for RevitMCP

Provides tools for parametric design exploration, constraint-based
generation, and intelligent variation of building masses.

This layer connects the massing_core algorithms to the MCP/Revit API.
"""

import httpx
import json
import copy
from typing import List, Dict, Any, Optional, Union
from mcp.server.fastmcp import Context
from .registry import mcp, register_tool

# Import massing core modules
from ..massing_core.parametric import (
    ParametricModel, ParametricVariable, VariableType, VariableRelationship
)
from ..massing_core.generators import (
    PermutationGenerator, MorphGenerator, ArrayGenerator, GenerationStrategy
)
from ..massing_core.constraints import (
    Constraint, ConstraintType, ConstraintSolver, OptimizationMethod
)
from ..massing_core.analysis import (
    MassGeometry, MassAnalyzer, FloorAreaAnalyzer, SolarAnalyzer, FacadeAnalyzer
)
from ..massing_core.recommendations import (
    SlotFiller, DesignContext, BuildingType,
    auto_complete_design, analyze_design_feasibility, get_building_recommendations
)

# --- Configuration ---
REVIT_API_URL = "http://localhost:48884/revit_mcp"

# --- Helper Functions ---
async def revit_post(endpoint: str, payload: Union[Dict, List], ctx: Context = None) -> dict:
    """Standard helper to send POST requests."""
    url = f"{REVIT_API_URL}{endpoint}"
    if not url.endswith("/"):
        url += "/"
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json=payload, timeout=120.0)
            return resp.json()
        except Exception as e:
            return {"status": "error", "message": f"Connection failed: {str(e)}"}

def format_response(response: Union[Dict, str]) -> str:
    """Format API responses consistently"""
    if isinstance(response, dict):
        return json.dumps(response, indent=2)
    return str(response)

# Store parametric models in memory (in production, use persistent storage)
_parametric_models: Dict[str, ParametricModel] = {}


# =============================================================================
# PARAMETRIC MODEL TOOLS
# =============================================================================

@mcp.tool()
@register_tool
async def create_parametric_model(
    name: str,
    variables: List[Dict[str, Any]],
    relationships: List[Dict[str, Any]] = None,
    description: str = "",
    ctx: Context = None
) -> str:
    """
    Create a parametric model for generative massing.

    Defines the design space with variables and their relationships.

    Args:
        name: Model name (e.g., "Office Tower", "Campus Building")
        variables: List of variable definitions
            Each variable: {
                "name": "height",
                "type": "float|integer|choice|boolean|point",
                "default_value": 100,
                "min_value": 50,
                "max_value": 200,
                "choices": [10, 20, 30],  # for choice type
                "description": "Building height in feet"
            }
        relationships: Optional list of relationships between variables
            Each relationship: {
                "name": "floor_area_calc",
                "target_variable": "floor_area",
                "expression": "length * width",
                "description": "Calculate floor area"
            }
        description: Model description

    Returns:
        Model creation confirmation with variable count

    Example:
        create_parametric_model(
            name="Office Tower",
            variables=[
                {"name": "height", "type": "float", "min_value": 50, "max_value": 200},
                {"name": "length", "type": "float", "min_value": 80, "max_value": 150},
                {"name": "width", "type": "float", "min_value": 60, "max_value": 120}
            ]
        )
    """
    try:
        model = ParametricModel(name, description)

        # Add variables
        for var_data in variables:
            var_type = VariableType(var_data["type"])
            var = ParametricVariable(
                name=var_data["name"],
                var_type=var_type,
                default_value=var_data.get("default_value"),
                min_value=var_data.get("min_value"),
                max_value=var_data.get("max_value"),
                choices=var_data.get("choices", []),
                description=var_data.get("description", "")
            )
            model.add_variable(var)

        # Add relationships
        if relationships:
            for rel_data in relationships:
                rel = VariableRelationship(
                    name=rel_data["name"],
                    target_variable=rel_data["target_variable"],
                    expression=rel_data["expression"],
                    description=rel_data.get("description", "")
                )
                model.add_relationship(rel)

        # Store model
        _parametric_models[name] = model

        return json.dumps({
            "status": "success",
            "model_name": name,
            "variables_count": len(model.variables),
            "relationships_count": len(model.relationships),
            "message": f"Created parametric model '{name}' with {len(model.variables)} variables"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to create parametric model: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def add_variable_relationship(
    model_name: str,
    relationship_name: str,
    target_variable: str,
    expression: str,
    description: str = "",
    ctx: Context = None
) -> str:
    """
    Add a formula relationship between variables in a parametric model.

    Use this to create calculated variables that depend on other variables.

    Args:
        model_name: Name of the parametric model
        relationship_name: Name for this relationship
        target_variable: Variable that will be calculated
        expression: Python expression (e.g., "length * width", "height / floor_count")
        description: Relationship description

    Returns:
        Confirmation message

    Example:
        add_variable_relationship(
            model_name="Office Tower",
            relationship_name="volume_calc",
            target_variable="volume",
            expression="length * width * height"
        )
    """
    try:
        if model_name not in _parametric_models:
            return json.dumps({
                "status": "error",
                "message": f"Parametric model '{model_name}' not found"
            }, indent=2)

        model = _parametric_models[model_name]

        rel = VariableRelationship(
            name=relationship_name,
            target_variable=target_variable,
            expression=expression,
            description=description
        )
        model.add_relationship(rel)

        return json.dumps({
            "status": "success",
            "message": f"Added relationship '{relationship_name}' to model '{model_name}'"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to add relationship: {str(e)}"
        }, indent=2)


# =============================================================================
# GENERATION TOOLS
# =============================================================================

@mcp.tool()
@register_tool
async def generate_massing_variations(
    model_name: str,
    count: int = 50,
    strategy: str = "latin_hypercube",
    fixed_values: Dict[str, Any] = None,
    ctx: Context = None
) -> str:
    """
    Generate multiple massing design variations.

    Explores the design space using different strategies:
    - random: Pure random sampling
    - permutation: Systematic grid sampling
    - latin_hypercube: Space-filling sampling (recommended)
    - orthogonal: Balanced design of experiments

    Args:
        model_name: Name of parametric model
        count: Number of variations to generate
        strategy: Generation strategy (random/permutation/latin_hypercube/orthogonal)
        fixed_values: Optional variables to fix for all designs (e.g., {"height": 150})

    Returns:
        Generated design variations with metadata

    Example:
        generate_massing_variations(
            model_name="Office Tower",
            count=100,
            strategy="latin_hypercube"
        )
    """
    try:
        if model_name not in _parametric_models:
            return json.dumps({
                "status": "error",
                "message": f"Parametric model '{model_name}' not found"
            }, indent=2)

        model = _parametric_models[model_name]
        fixed_values = fixed_values or {}

        # Map strategy string to enum
        strategy_map = {
            "random": GenerationStrategy.RANDOM,
            "permutation": GenerationStrategy.PERMUTATION,
            "latin_hypercube": GenerationStrategy.LATIN_HYPERCUBE,
            "orthogonal": GenerationStrategy.ORTHOGONAL
        }
        strategy_enum = strategy_map.get(strategy, GenerationStrategy.LATIN_HYPERCUBE)

        # Generate designs
        generator = PermutationGenerator(model)
        designs = generator.generate(count, strategy_enum, fixed_values)

        # Analyze designs
        analyzer = MassAnalyzer()
        analyzed = []
        for i, design in enumerate(designs):
            metrics = analyzer.analyze(design)
            metrics["design_index"] = i
            analyzed.append(metrics)

        return json.dumps({
            "status": "success",
            "model_name": model_name,
            "strategy": strategy,
            "count": len(designs),
            "designs": analyzed[:10],  # Return first 10 for preview
            "message": f"Generated {len(designs)} design variations (showing first 10)"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to generate variations: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def morph_massing_shapes(
    model_name: str,
    design_a: Dict[str, Any],
    design_b: Dict[str, Any],
    steps: int = 10,
    ease: str = "linear",
    ctx: Context = None
) -> str:
    """
    Create smooth transitions between two massing designs.

    Generates intermediate designs by interpolating between
    two base designs. Useful for creating gradual variations.

    Args:
        model_name: Name of parametric model
        design_a: Starting design (variable name -> value)
        design_b: Ending design
        steps: Number of intermediate designs
        ease: Easing function (linear/ease_in/ease_out/ease_in_out)

    Returns:
        List of morphed designs

    Example:
        morph_massing_shapes(
            model_name="Office Tower",
            design_a={"height": 100, "length": 100, "width": 80},
            design_b={"height": 200, "length": 150, "width": 120},
            steps=20
        )
    """
    try:
        if model_name not in _parametric_models:
            return json.dumps({
                "status": "error",
                "message": f"Parametric model '{model_name}' not found"
            }, indent=2)

        model = _parametric_models[model_name]

        # Create morph generator
        morph_gen = MorphGenerator(model)
        designs = morph_gen.morph_between(design_a, design_b, steps, ease)

        # Analyze designs
        analyzer = MassAnalyzer()
        analyzed = []
        for i, design in enumerate(designs):
            metrics = analyzer.analyze(design)
            metrics["design_index"] = i
            analyzed.append(metrics)

        return json.dumps({
            "status": "success",
            "model_name": model_name,
            "steps": steps,
            "ease": ease,
            "count": len(designs),
            "designs": analyzed,
            "message": f"Generated {len(designs)} morphed designs"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to morph designs: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def create_mass_array(
    model_name: str,
    base_design: Dict[str, Any],
    array_type: str = "linear",
    rows: int = 1,
    cols: int = 5,
    spacing: float = 100.0,
    radius: float = 100.0,
    position_var: str = "position",
    ctx: Context = None
) -> str:
    """
    Create patterned repetitions of a base mass design.

    Generates arrays of masses for campus layouts, urban blocks,
    or other repetitive arrangements.

    Args:
        model_name: Name of parametric model
        base_design: Base design to replicate
        array_type: Array type (linear/radial/grid)
        rows: Number of rows (for grid arrays)
        cols: Number of columns (for grid/linear arrays)
        spacing: Distance between instances
        radius: Radius for radial arrays
        position_var: Variable name for position (must be 'point' type)

    Returns:
        List of designs arranged in pattern

    Example:
        create_mass_array(
            model_name="Campus Building",
            base_design={"length": 60, "width": 40, "height": 50},
            array_type="grid",
            rows=3,
            cols=4,
            spacing=80
        )
    """
    try:
        if model_name not in _parametric_models:
            return json.dumps({
                "status": "error",
                "message": f"Parametric model '{model_name}' not found"
            }, indent=2)

        model = _parametric_models[model_name]
        array_gen = ArrayGenerator(model)

        if array_type == "linear":
            designs = array_gen.create_linear_array(
                base_design, count=cols, spacing=spacing,
                position_var=position_var
            )
        elif array_type == "radial":
            designs = array_gen.create_radial_array(
                base_design, count=cols, radius=radius,
                position_var=position_var
            )
        elif array_type == "grid":
            designs = array_gen.create_grid_array(
                base_design, rows=rows, cols=cols,
                x_spacing=spacing, y_spacing=spacing,
                position_var=position_var
            )
        else:
            return json.dumps({
                "status": "error",
                "message": f"Unknown array type: {array_type}"
            }, indent=2)

        # Analyze designs
        analyzer = MassAnalyzer()
        analyzed = []
        for i, design in enumerate(designs):
            metrics = analyzer.analyze(design)
            metrics["design_index"] = i
            analyzed.append(metrics)

        return json.dumps({
            "status": "success",
            "model_name": model_name,
            "array_type": array_type,
            "count": len(designs),
            "designs": analyzed,
            "message": f"Created {len(designs)} designs in {array_type} array"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to create array: {str(e)}"
        }, indent=2)


# =============================================================================
# CONSTRAINT TOOLS
# =============================================================================

@mcp.tool()
@register_tool
async def create_constraint(
    name: str,
    constraint_type: str,
    value: float,
    weight: float = 1.0,
    description: str = "",
    ctx: Context = None
) -> str:
    """
    Create a design constraint for filtering massing designs.

    Constraint types:
    - volume_min/max: Building volume constraints
    - height_min/max: Height limits
    - floor_area_min/max: Floor area requirements
    - footprint_area_min/max: Footprint size limits
    - aspect_ratio_min/max: Length/width ratio limits

    Args:
        name: Constraint name
        constraint_type: Type of constraint
        value: Constraint threshold value
        weight: Importance for optimization (0-1)
        description: Constraint description

    Returns:
        Constraint creation confirmation

    Example:
        create_constraint(
            name="max_height",
            constraint_type="height_max",
            value=200,
            description="Zoning height limit"
        )
    """
    try:
        # Map constraint type string to enum
        constraint_type_map = {
            "volume_min": ConstraintType.VOLUME_MIN,
            "volume_max": ConstraintType.VOLUME_MAX,
            "height_min": ConstraintType.HEIGHT_MIN,
            "height_max": ConstraintType.HEIGHT_MAX,
            "floor_area_min": ConstraintType.FLOOR_AREA_MIN,
            "floor_area_max": ConstraintType.FLOOR_AREA_MAX,
            "footprint_area_min": ConstraintType.FOOTPRINT_AREA_MIN,
            "footprint_area_max": ConstraintType.FOOTPRINT_AREA_MAX,
            "aspect_ratio_min": ConstraintType.ASPECT_RATIO_MIN,
            "aspect_ratio_max": ConstraintType.ASPECT_RATIO_MAX,
        }

        if constraint_type not in constraint_type_map:
            return json.dumps({
                "status": "error",
                "message": f"Unknown constraint type: {constraint_type}"
            }, indent=2)

        constraint = Constraint(
            name=name,
            constraint_type=constraint_type_map[constraint_type],
            value=value,
            weight=weight,
            description=description
        )

        return json.dumps({
            "status": "success",
            "constraint": constraint.to_dict(),
            "message": f"Created constraint '{name}'"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to create constraint: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def filter_designs_by_constraints(
    designs: List[Dict[str, Any]],
    constraints: List[Dict[str, Any]],
    return_violations: bool = False,
    ctx: Context = None
) -> str:
    """
    Filter designs to only those satisfying all constraints.

    Args:
        designs: List of designs to filter
        constraints: List of constraint definitions
            Each constraint: {name, type, value, weight, description}
        return_violations: If true, return violations for invalid designs

    Returns:
        Filtered designs and statistics

    Example:
        filter_designs_by_constraints(
            designs=[...],
            constraints=[
                {"name": "max_height", "type": "height_max", "value": 200},
                {"name": "min_volume", "type": "volume_min", "value": 50000}
            ]
        )
    """
    try:
        # Create constraint objects
        constraint_objs = []
        for c_data in constraints:
            constraint_type_map = {
                "volume_min": ConstraintType.VOLUME_MIN,
                "volume_max": ConstraintType.VOLUME_MAX,
                "height_min": ConstraintType.HEIGHT_MIN,
                "height_max": ConstraintType.HEIGHT_MAX,
                "floor_area_min": ConstraintType.FLOOR_AREA_MIN,
                "floor_area_max": ConstraintType.FLOOR_AREA_MAX,
                "footprint_area_min": ConstraintType.FOOTPRINT_AREA_MIN,
                "footprint_area_max": ConstraintType.FOOTPRINT_AREA_MAX,
                "aspect_ratio_min": ConstraintType.ASPECT_RATIO_MIN,
                "aspect_ratio_max": ConstraintType.ASPECT_RATIO_MAX,
            }

            if c_data["type"] not in constraint_type_map:
                continue

            constraint = Constraint(
                name=c_data["name"],
                constraint_type=constraint_type_map[c_data["type"]],
                value=c_data["value"],
                weight=c_data.get("weight", 1.0),
                description=c_data.get("description", "")
            )
            constraint_objs.append(constraint)

        # Create solver and filter
        solver = ConstraintSolver()
        solver.add_constraints(constraint_objs)

        filtered = solver.filter_designs(designs, return_violations=return_violations)

        return json.dumps({
            "status": "success",
            "input_count": len(designs),
            "valid_count": len([d for d in filtered if isinstance(d, dict) and "violations" not in d]),
            "filtered": filtered[:20],  # Return first 20
            "message": f"Filtered {len(designs)} designs, {len(filtered)} passed constraints"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to filter designs: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def optimize_mass_design(
    design: Dict[str, Any],
    model_name: str,
    constraints: List[Dict[str, Any]],
    objective: str = "maximize_floor_area",
    method: str = "hill_climbing",
    max_iterations: int = 100,
    ctx: Context = None
) -> str:
    """
    Optimize a mass design to satisfy constraints and maximize objective.

    Iteratively improves the design using the specified optimization method.

    Args:
        design: Starting design
        model_name: Name of parametric model
        constraints: List of constraints to satisfy
        objective: Objective to maximize (maximize_floor_area/minimize_volume/etc)
        method: Optimization method (hill_climbing/simulated_annealing/random_search)
        max_iterations: Maximum optimization iterations

    Returns:
        Optimized design and improvement metrics

    Example:
        optimize_mass_design(
            design={"height": 150, "length": 100, "width": 80},
            model_name="Office Tower",
            constraints=[{"name": "max_height", "type": "height_max", "value": 200}],
            objective="maximize_floor_area"
        )
    """
    try:
        if model_name not in _parametric_models:
            return json.dumps({
                "status": "error",
                "message": f"Parametric model '{model_name}' not found"
            }, indent=2)

        model = _parametric_models[model_name]

        # Create constraint objects
        constraint_objs = []
        for c_data in constraints:
            constraint_type_map = {
                "volume_max": ConstraintType.VOLUME_MAX,
                "height_max": ConstraintType.HEIGHT_MAX,
                "floor_area_max": ConstraintType.FLOOR_AREA_MAX,
            }

            if c_data["type"] not in constraint_type_map:
                continue

            constraint = Constraint(
                name=c_data["name"],
                constraint_type=constraint_type_map[c_data["type"]],
                value=c_data["value"],
                weight=c_data.get("weight", 1.0),
                description=c_data.get("description", "")
            )
            constraint_objs.append(constraint)

        # Define objective function
        def objective_func(d):
            analyzer = MassAnalyzer()
            metrics = analyzer.analyze(d)
            if objective == "maximize_floor_area":
                return metrics.get("floor_area", 0)
            elif objective == "minimize_volume":
                return -metrics.get("volume", 0)
            elif objective == "maximize_efficiency":
                return metrics.get("floor_area_ratio", 0)
            else:
                return 0

        # Create solver and optimize
        solver = ConstraintSolver()
        solver.add_constraints(constraint_objs)

        method_map = {
            "hill_climbing": OptimizationMethod.HILL_CLIMBING,
            "simulated_annealing": OptimizationMethod.SIMULATED_ANNEALING,
            "random_search": OptimizationMethod.RANDOM_SEARCH,
        }
        optimization_method = method_map.get(method, OptimizationMethod.HILL_CLIMBING)

        optimized = solver.optimize_design(
            design, model, objective_func,
            method=optimization_method,
            max_iterations=max_iterations
        )

        # Analyze results
        analyzer = MassAnalyzer()
        initial_metrics = analyzer.analyze(design)
        optimized_metrics = analyzer.analyze(optimized)

        return json.dumps({
            "status": "success",
            "method": method,
            "iterations": max_iterations,
            "initial_design": design,
            "optimized_design": optimized,
            "initial_metrics": initial_metrics,
            "optimized_metrics": optimized_metrics,
            "message": "Design optimization complete"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to optimize design: {str(e)}"
        }, indent=2)


# =============================================================================
# MASS CREATION TOOLS
# =============================================================================

@mcp.tool()
@register_tool
async def create_conceptual_mass(
    points: List[List[float]],
    height: float,
    mass_name: str = "Conceptual Mass",
    category_name: str = "Mass",
    base_offset: float = 0.0,
    ctx: Context = None
) -> str:
    """
    Create a single conceptual mass in Revit from a 2D profile.

    Creates a mass by extruding a 2D profile vertically.

    Args:
        points: 2D profile points (Z=0) as [[x, y], [x, y], ...]
        height: Extrusion height
        mass_name: Name for the mass element
        category_name: Revit category (Mass, Generic Models, etc.)
        base_offset: Base elevation offset

    Returns:
        Mass creation confirmation with element ID

    Example:
        create_conceptual_mass(
            points=[[0, 0], [100, 0], [100, 80], [0, 80]],
            height=150,
            mass_name="Office Tower Mass"
        )
    """
    try:
        payload = {
            "points": points,
            "height": height,
            "mass_name": str(mass_name),
            "category_name": str(category_name),
            "base_offset": base_offset
        }

        response = await revit_post("/massing/create_conceptual_mass/", payload, ctx)
        return format_response(response)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to create conceptual mass: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def create_masses_batch(
    masses: List[Dict[str, Any]],
    mass_name_prefix: str = "Mass",
    ctx: Context = None
) -> str:
    """
    Create multiple conceptual masses in Revit batch operation.

    Efficiently creates many masses at once.

    Args:
        masses: List of mass definitions
            Each mass: {
                "points": [[x, y], ...],
                "height": float,
                "position": [x, y, z],
                "name": str (optional)
            }
        mass_name_prefix: Prefix for auto-generated mass names

    Returns:
        Batch creation results with success/failure counts

    Example:
        create_masses_batch(
            masses=[
                {"points": [[0, 0], [50, 0], [50, 40], [0, 40]], "height": 100, "position": [0, 0, 0]},
                {"points": [[0, 0], [60, 0], [60, 50], [0, 50]], "height": 120, "position": [100, 0, 0]}
            ],
            mass_name_prefix="Campus Building"
        )
    """
    try:
        # Normalize mass definitions
        clean_masses = []
        for i, mass in enumerate(masses):
            clean_mass = {
                "points": mass["points"],
                "height": mass["height"],
                "position": mass.get("position", [0, 0, 0]),
                "name": mass.get("name", f"{mass_name_prefix}_{i+1}")
            }
            clean_masses.append(clean_mass)

        payload = {
            "masses": clean_masses,
            "mass_name_prefix": mass_name_prefix
        }

        response = await revit_post("/massing/create_masses_batch/", payload, ctx)
        return format_response(response)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to create masses batch: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def create_mass_from_profile(
    profile_type: str,
    profile_data: Dict[str, Any],
    mass_name: str = "Profile Mass",
    category_name: str = "Mass",
    ctx: Context = None
) -> str:
    """
    Create a conceptual mass using advanced profile operations.

    Supports multiple profile types:
    - extrude: Simple extrusion of 2D profile
    - revolve: Revolve profile around axis
    - sweep: Sweep profile along path
    - blend: Blend between two profiles

    Args:
        profile_type: Type of profile operation (extrude/revolve/sweep/blend)
        profile_data: Profile-specific data
            For extrude: {profile, height}
            For revolve: {profile, axis, axis_point, angle}
            For sweep: {profile, path}
            For blend: {profile_bottom, profile_top, height}
        mass_name: Name for the mass
        category_name: Revit category

    Returns:
        Mass creation confirmation

    Example:
        create_mass_from_profile(
            profile_type="blend",
            profile_data={
                "profile_bottom": [[0, 0], [100, 0], [100, 100], [0, 100]],
                "profile_top": [[20, 20], [80, 20], [80, 80], [20, 80]],
                "height": 150
            },
            mass_name="Tapered Tower"
        )
    """
    try:
        payload = {
            "profile_type": profile_type,
            "profile_data": profile_data,
            "mass_name": str(mass_name),
            "category_name": str(category_name)
        }

        response = await revit_post("/massing/mass_from_profile/", payload, ctx)
        return format_response(response)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to create mass from profile: {str(e)}"
        }, indent=2)


# =============================================================================
# ANALYSIS TOOLS
# =============================================================================

@mcp.tool()
@register_tool
async def analyze_mass_geometry(
    design: Dict[str, Any],
    ctx: Context = None
) -> str:
    """
    Analyze mass geometry and calculate key metrics.

    Computes volume, areas, dimensions, ratios, and facade breakdown.

    Args:
        design: Mass design with parameters (length, width, height, etc.)

    Returns:
        Complete geometric analysis

    Example:
        analyze_mass_geometry(
            design={"length": 120, "width": 80, "height": 150, "floor_count": 30}
        )
    """
    try:
        analyzer = MassAnalyzer()
        metrics = analyzer.analyze(design)

        return json.dumps({
            "status": "success",
            "metrics": metrics,
            "message": "Geometry analysis complete"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to analyze geometry: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def calculate_floor_areas(
    design: Dict[str, Any],
    site_area: float = None,
    ctx: Context = None
) -> str:
    """
    Calculate detailed floor area breakdown.

    Provides gross area, net area, core area, circulation area,
    and efficiency metrics. Optionally calculates FAR.

    Args:
        design: Mass design parameters
        site_area: Optional site area for FAR calculation

    Returns:
        Floor area breakdown and metrics

    Example:
        calculate_floor_areas(
            design={"length": 100, "width": 80, "floor_count": 20, "core_ratio": 0.25},
            site_area=50000
        )
    """
    try:
        analyzer = FloorAreaAnalyzer()
        breakdown = analyzer.breakdown(design)

        result = {
            "breakdown": breakdown,
            "status": "success"
        }

        if site_area:
            far_metrics = analyzer.calculate_far(design, site_area)
            result["far"] = far_metrics

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to calculate floor areas: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def analyze_solar_access(
    design: Dict[str, Any],
    latitude: float = 40.7,
    orientation: float = 0.0,
    site_boundary: List[List[float]] = None,
    ctx: Context = None
) -> str:
    """
    Analyze solar access and solar envelope constraints.

    Calculates solar potential and checks compliance with
    solar envelope requirements.

    Args:
        design: Mass design parameters
        latitude: Site latitude (default: 40.7 = New York)
        orientation: Building orientation from north (degrees)
        site_boundary: Optional site boundary for solar envelope

    Returns:
        Solar access analysis results

    Example:
        analyze_solar_access(
            design={"length": 100, "width": 80, "height": 150},
            latitude=40.7,
            site_boundary=[[0, 0], [200, 0], [200, 150], [0, 150]]
        )
    """
    try:
        analyzer = SolarAnalyzer()
        solar_access = analyzer.calculate_solar_access(design, latitude, orientation)

        result = {
            "status": "success",
            "solar_access": solar_access
        }

        if site_boundary:
            solar_envelope = analyzer.calculate_solar_envelope(
                design, site_boundary, latitude
            )
            result["solar_envelope"] = solar_envelope

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to analyze solar access: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def analyze_facades(
    design: Dict[str, Any],
    target_wwr: float = 0.4,
    ctx: Context = None
) -> str:
    """
    Analyze facades by orientation and calculate glazing requirements.

    Breaks down facade areas by cardinal direction and calculates
    required glazing area based on target window-to-wall ratio.

    Args:
        design: Mass design parameters
        target_wwr: Target window-to-wall ratio (0-1)

    Returns:
        Facade analysis and glazing requirements

    Example:
        analyze_facades(
            design={"length": 120, "width": 80, "height": 150},
            target_wwr=0.4
        )
    """
    try:
        analyzer = FacadeAnalyzer()
        facade_analysis = analyzer.analyze_facades(design)
        glazing_reqs = analyzer.calculate_glazing_requirements(design, target_wwr)

        return json.dumps({
            "status": "success",
            "facade_analysis": facade_analysis,
            "glazing_requirements": glazing_reqs
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to analyze facades: {str(e)}"
        }, indent=2)


# =============================================================================
# WORKFLOW TOOL
# =============================================================================

@mcp.tool()
@register_tool
async def generate_and_create_massing_study(
    model_name: str,
    generation_count: int = 50,
    constraints: List[Dict[str, Any]] = None,
    create_count: int = 10,
    mass_name_prefix: str = "Massing Study",
    position_var: str = "position",
    ctx: Context = None
) -> str:
    """
    End-to-end workflow: generate, filter, and create masses in Revit.

    This comprehensive tool:
    1. Generates design variations
    2. Filters by constraints (if provided)
    3. Selects top designs
    4. Creates masses in Revit

    Args:
        model_name: Name of parametric model
        generation_count: Number of variations to generate
        constraints: Optional constraints for filtering
        create_count: Number of top designs to create
        mass_name_prefix: Prefix for mass names
        position_var: Variable for positioning (for array layout)

    Returns:
        Complete workflow results with created mass IDs

    Example:
        generate_and_create_massing_study(
            model_name="Office Tower",
            generation_count=100,
            constraints=[
                {"name": "max_height", "type": "height_max", "value": 200},
                {"name": "min_floor_area", "type": "floor_area_min", "value": 50000}
            ],
            create_count=20
        )
    """
    try:
        if model_name not in _parametric_models:
            return json.dumps({
                "status": "error",
                "message": f"Parametric model '{model_name}' not found"
            }, indent=2)

        model = _parametric_models[model_name]

        # Step 1: Generate designs
        generator = PermutationGenerator(model)
        all_designs = generator.generate(generation_count, GenerationStrategy.LATIN_HYPERCUBE)

        # Step 2: Filter by constraints (if provided)
        if constraints:
            constraint_objs = []
            for c_data in constraints:
                constraint_type_map = {
                    "volume_min": ConstraintType.VOLUME_MIN,
                    "volume_max": ConstraintType.VOLUME_MAX,
                    "height_min": ConstraintType.HEIGHT_MIN,
                    "height_max": ConstraintType.HEIGHT_MAX,
                    "floor_area_min": ConstraintType.FLOOR_AREA_MIN,
                    "floor_area_max": ConstraintType.FLOOR_AREA_MAX,
                }

                if c_data["type"] in constraint_type_map:
                    constraint = Constraint(
                        name=c_data["name"],
                        constraint_type=constraint_type_map[c_data["type"]],
                        value=c_data["value"],
                        weight=c_data.get("weight", 1.0)
                    )
                    constraint_objs.append(constraint)

            solver = ConstraintSolver()
            solver.add_constraints(constraint_objs)
            filtered_designs = solver.filter_designs(all_designs)
        else:
            filtered_designs = all_designs

        # Step 3: Select top designs
        selected_designs = filtered_designs[:min(create_count, len(filtered_designs))]

        # Step 4: Prepare masses for creation
        analyzer = MassAnalyzer()
        masses_to_create = []

        for i, design in enumerate(selected_designs):
            metrics = analyzer.analyze(design)

            # Create rectangular profile from design
            length = design.get("length", 100)
            width = design.get("width", 80)
            height = design.get("height", 100)

            # Position in grid
            grid_cols = int((len(selected_designs)) ** 0.5) + 1
            row = i // grid_cols
            col = i % grid_cols
            spacing = max(length, width) * 1.5
            position = [col * spacing, row * spacing, 0]

            # Convert to profile points
            points = [
                [0, 0],
                [length, 0],
                [length, width],
                [0, width]
            ]

            mass_def = {
                "points": points,
                "height": height,
                "position": position,
                "name": f"{mass_name_prefix}_{i+1}"
            }
            masses_to_create.append(mass_def)

        # Step 5: Create masses in Revit
        if masses_to_create:
            payload = {
                "masses": masses_to_create,
                "mass_name_prefix": mass_name_prefix
            }
            response = await revit_post("/massing/create_masses_batch/", payload, ctx)

            return json.dumps({
                "status": "success",
                "workflow": {
                    "generated": len(all_designs),
                    "filtered": len(filtered_designs),
                    "selected": len(selected_designs),
                    "created": len(masses_to_create)
                },
                "mass_creation": response,
                "message": f"Massing study complete: Generated {len(all_designs)}, filtered to {len(filtered_designs)}, created {len(masses_to_create)} masses"
            }, indent=2)
        else:
            return json.dumps({
                "status": "warning",
                "workflow": {
                    "generated": len(all_designs),
                    "filtered": len(filtered_designs),
                    "selected": 0,
                    "created": 0
                },
                "message": "No designs passed constraints - no masses created"
            }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Massing study failed: {str(e)}"
        }, indent=2)


# =============================================================================
# DESIGN RECOMMENDATION TOOLS
# =============================================================================

@mcp.tool()
@register_tool
async def recommend_design_values(
    model_name: str,
    partial_design: Dict[str, Any],
    building_type: str = "office",
    site_area: float = 0,
    zoning_far: float = 0,
    height_limit: float = 0,
    ctx: Context = None
) -> str:
    """
    Get intelligent recommendations for undefined design parameters.

    Uses building type best practices, zoning constraints, and design
    efficiency rules to suggest appropriate values for missing slots.

    Args:
        model_name: Name of parametric model
        partial_design: Partially-specified design
        building_type: Type of building (office/residential/hotel/lab/retail/etc)
        site_area: Site area in square feet
        zoning_far: Maximum Floor Area Ratio
        height_limit: Maximum building height in feet

    Returns:
        Recommended values with confidence scores

    Example:
        recommend_design_values(
            model_name="Office Tower",
            partial_design={"floor_count": 30},
            building_type="office",
            site_area=50000,
            zoning_far=10.0
        )
    """
    try:
        if model_name not in _parametric_models:
            return json.dumps({
                "status": "error",
                "message": f"Parametric model '{model_name}' not found"
            }, indent=2)

        model = _parametric_models[model_name]

        # Create context
        try:
            building_type_enum = BuildingType(building_type)
        except ValueError:
            building_type_enum = BuildingType.OFFICE

        context = DesignContext(
            building_type=building_type_enum,
            site_area=site_area,
            zoning_far=zoning_far,
            height_limit=height_limit
        )

        # Get recommendations
        filler = SlotFiller()
        recommendations = filler.recommend_values(model, partial_design, context)

        # Format results
        result = {
            "status": "success",
            "model_name": model_name,
            "context": {
                "building_type": building_type,
                "site_area": site_area,
                "zoning_far": zoning_far,
                "height_limit": height_limit
            },
            "partial_design": partial_design,
            "recommendations": {}
        }

        for var_name, (value, confidence) in recommendations.items():
            if var_name not in partial_design:
                result["recommendations"][var_name] = {
                    "value": value,
                    "confidence": confidence,
                    "level": "high" if confidence >= 0.8 else "medium" if confidence >= 0.6 else "low"
                }

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to generate recommendations: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def auto_complete_design(
    model_name: str,
    partial_design: Dict[str, Any],
    building_type: str = "office",
    site_area: float = 0,
    zoning_far: float = 0,
    height_limit: float = 0,
    ctx: Context = None
) -> str:
    """
    Automatically complete a partial design by filling missing parameters.

    Uses intelligent slot filling to create a complete, valid design
    from a partial specification.

    Args:
        model_name: Name of parametric model
        partial_design: Partially-specified design
        building_type: Type of building
        site_area: Site area in square feet
        zoning_far: Maximum Floor Area Ratio
        height_limit: Maximum building height

    Returns:
        Complete design with all parameters filled

    Example:
        auto_complete_design(
            model_name="Office Tower",
            partial_design={"floor_count": 30},
            building_type="office",
            site_area=50000
        )
    """
    try:
        if model_name not in _parametric_models:
            return json.dumps({
                "status": "error",
                "message": f"Parametric model '{model_name}' not found"
            }, indent=2)

        model = _parametric_models[model_name]

        # Create context
        try:
            building_type_enum = BuildingType(building_type)
        except ValueError:
            building_type_enum = BuildingType.OFFICE

        context = DesignContext(
            building_type=building_type_enum,
            site_area=site_area,
            zoning_far=zoning_far,
            height_limit=height_limit
        )

        # Complete design
        filler = SlotFiller()
        complete = filler.complete_design(model, partial_design, context)

        # Get recommendations for transparency
        recommendations = filler.recommend_values(model, partial_design, context)

        return json.dumps({
            "status": "success",
            "model_name": model_name,
            "original_design": partial_design,
            "completed_design": complete,
            "filled_parameters": {
                var: {"value": val, "confidence": conf}
                for var, (val, conf) in recommendations.items()
                if var not in partial_design
            },
            "message": f"Design auto-completed with {len(complete) - len(partial_design)} filled parameters"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to auto-complete design: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def analyze_design_feasibility(
    design: Dict[str, Any],
    building_type: str = "office",
    site_area: float = 0,
    zoning_far: float = 0,
    height_limit: float = 0,
    ctx: Context = None
) -> str:
    """
    Analyze a design's feasibility against zoning and design constraints.

    Evaluates the design and provides:
    - Feasibility score (0-1)
    - Critical issues that must be addressed
    - Minor suggestions for improvement

    Args:
        design: Design to analyze
        building_type: Type of building
        site_area: Site area in square feet
        zoning_far: Maximum Floor Area Ratio
        height_limit: Maximum building height

    Returns:
        Feasibility analysis with score and recommendations

    Example:
        analyze_design_feasibility(
            design={"height": 300, "length": 120, "width": 80, "floor_count": 25},
            site_area=50000,
            zoning_far=10.0,
            height_limit=250
        )
    """
    try:
        # Import the analysis function
        from ..massing_core.recommendations import analyze_design_feasibility as analyze_feas

        result = analyze_feas(
            design=design,
            building_type=building_type,
            site_area=site_area,
            zoning_far=zoning_far,
            height_limit=height_limit
        )

        result["status"] = "success"

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to analyze feasibility: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def get_building_type_recommendations(
    building_type: str,
    ctx: Context = None
) -> str:
    """
    Get typical design parameters for a specific building type.

    Returns recommended ranges and typical values for:
    - Floor-to-floor heights
    - Core ratios
    - Area per person
    - And other building-type-specific parameters

    Args:
        building_type: Type of building (office/residential/hotel/lab/retail/etc)

    Returns:
        Building type recommendations and typical values

    Example:
        get_building_type_recommendations(building_type="office")
    """
    try:
        recommendations = get_building_recommendations(building_type)

        return json.dumps({
            "status": "success",
            "building_type": building_type,
            "recommendations": recommendations
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to get recommendations: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def load_massing_template(
    template_name: str,
    model_name: str = None,
    min_height: float = None,
    max_height: float = None,
    min_floor_area: float = None,
    max_floor_area: float = None,
    ctx: Context = None
) -> str:
    """
    Load a pre-built parametric model template.

    Templates provide starting points for common building types:
    - office_tower: High-rise office building
    - campus_office: Low-rise campus office
    - multifamily: Apartment building
    - townhouse: Row housing
    - mixed_use: Podium + tower development
    - lab_research: Research facility

    Args:
        template_name: Name of template to load
        model_name: Name to assign to the model (default: template name)
        min_height: Override minimum height
        max_height: Override maximum height
        min_floor_area: Override minimum floor area
        max_floor_area: Override maximum floor area

    Returns:
        Loaded template confirmation with model info

    Example:
        load_massing_template(
            template_name="office_tower",
            model_name="My Office Tower",
            min_height=150,
            max_height=400
        )
    """
    try:
        from ..massing_templates import get_all_templates

        templates = get_all_templates()

        if template_name not in templates:
            return json.dumps({
                "status": "error",
                "message": f"Template '{template_name}' not found. Available: {list(templates.keys())}"
            }, indent=2)

        model = templates[template_name]
        model_name = model_name or template_name

        # Store the model
        _parametric_models[model_name] = model

        return json.dumps({
            "status": "success",
            "template_name": template_name,
            "model_name": model_name,
            "variables_count": len(model.variables),
            "relationships_count": len(model.relationships),
            "variables": {name: var.to_dict() for name, var in model.variables.items()},
            "message": f"Loaded template '{template_name}' as model '{model_name}'"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to load template: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def list_massing_templates(
    ctx: Context = None
) -> str:
    """
    List all available parametric model templates.

    Returns information about each template including:
    - Name and description
    - Typical height and area ranges
    - Key variables

    Example:
        list_massing_templates()
    """
    try:
        from ..massing_templates import TEMPLATE_METADATA

        return json.dumps({
            "status": "success",
            "templates": TEMPLATE_METADATA,
            "count": len(TEMPLATE_METADATA)
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to list templates: {str(e)}"
        }, indent=2)


@mcp.tool()
@register_tool
async def rank_and_select_designs(
    designs: List[Dict[str, Any]],
    criteria: List[Dict[str, Any]],
    top_n: int = 10,
    ctx: Context = None
) -> str:
    """
    Rank and select the best designs from a set based on multiple criteria.

    Uses a weighted scoring system to evaluate designs across
    multiple objectives (floor area, efficiency, cost, etc.).

    Args:
        designs: List of designs to rank
        criteria: Scoring criteria
            Each criterion: {
                "metric": "floor_area" | "volume" | "efficiency" | "aspect_ratio",
                "weight": 0-1 (relative importance),
                "direction": "maximize" | "minimize" | "target",
                "target_value": value (for "target" direction)
            }
        top_n: Number of top designs to return

    Returns:
        Ranked designs with scores

    Example:
        rank_and_select_designs(
            designs=[...],
            criteria=[
                {"metric": "floor_area", "weight": 0.4, "direction": "maximize"},
                {"metric": "efficiency", "weight": 0.3, "direction": "maximize"},
                {"metric": "volume", "weight": 0.3, "direction": "minimize"}
            ],
            top_n=20
        )
    """
    try:
        analyzer = MassAnalyzer()

        # Analyze all designs
        analyzed = []
        for i, design in enumerate(designs):
            metrics = analyzer.analyze(design)
            metrics["design_index"] = i
            metrics["design"] = design
            analyzed.append(metrics)

        # Calculate scores
        scored = []
        for metrics in analyzed:
            total_score = 0.0
            detail_scores = {}

            for criterion in criteria:
                metric_name = criterion["metric"]
                weight = criterion.get("weight", 1.0)
                direction = criterion.get("direction", "maximize")

                # Get metric value
                value = metrics.get(metric_name, 0)

                # Normalize score (simplified - assumes all designs use similar ranges)
                if direction == "maximize":
                    # Find max for normalization
                    max_val = max(m.get(metric_name, 0) for m in analyzed) if analyzed else 1
                    if max_val > 0:
                        score = (value / max_val) * weight
                    else:
                        score = 0
                elif direction == "minimize":
                    # Find min for normalization
                    min_val = min(m.get(metric_name, float('inf')) for m in analyzed if m.get(metric_name, 0) > 0)
                    if min_val > 0:
                        score = (min_val / max(value, 1)) * weight
                    else:
                        score = 0
                elif direction == "target":
                    target = criterion.get("target_value", 0)
                    diff = abs(value - target)
                    max_diff = max(abs(m.get(metric_name, 0) - target) for m in analyzed)
                    if max_diff > 0:
                        score = (1 - diff / max_diff) * weight
                    else:
                        score = weight if value == target else 0
                else:
                    score = 0

                total_score += score
                detail_scores[metric_name] = score

            scored.append({
                "design": metrics["design"],
                "total_score": total_score,
                "detail_scores": detail_scores,
                "metrics": {k: v for k, v in metrics.items() if k != "design"}
            })

        # Sort by score (descending)
        scored.sort(key=lambda x: x["total_score"], reverse=True)

        # Return top N
        top_designs = scored[:top_n]

        return json.dumps({
            "status": "success",
            "total_designs": len(designs),
            "returned": len(top_designs),
            "ranked_designs": top_designs,
            "criteria_used": criteria,
            "message": f"Ranked {len(designs)} designs, returning top {len(top_designs)}"
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Failed to rank designs: {str(e)}"
        }, indent=2)
