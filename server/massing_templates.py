"""
Parametric Massing Templates

Pre-built parametric models for common building types.
These templates provide starting points for generative massing studies.

Usage:
    from massing_templates import create_office_tower_model

    model = create_office_tower_model()
    designs = model.generate_designs(100)
"""

from typing import Dict, Any
from massing_core.parametric import (
    ParametricModel, ParametricVariable, VariableType, VariableRelationship
)


def create_office_tower_model(
    min_height: float = 100.0,
    max_height: float = 300.0,
    min_floor_plate: float = 10000.0,
    max_floor_plate: float = 50000.0
) -> ParametricModel:
    """
    Create a parametric model for an office tower.

    Variables:
    - height: Building height (feet)
    - floor_plate_size: Floor plate area (sq ft)
    - floor_count: Number of floors
    - core_ratio: Core-to-floor area ratio
    - floor_height: Floor-to-floor height

    Usage:
        model = create_office_tower_model(min_height=150, max_height=400)
    """
    model = ParametricModel(
        name="Office Tower",
        description="Parametric office tower with variable height, floor plate, and core"
    )

    # Add variables
    model.add_variable(ParametricVariable(
        name="height",
        var_type=VariableType.FLOAT,
        min_value=min_height,
        max_value=max_height,
        description="Building height in feet"
    ))

    model.add_variable(ParametricVariable(
        name="floor_plate_area",
        var_type=VariableType.FLOAT,
        min_value=min_floor_plate,
        max_value=max_floor_plate,
        description="Floor plate area in square feet"
    ))

    model.add_variable(ParametricVariable(
        name="floor_count",
        var_type=VariableType.INTEGER,
        min_value=10,
        max_value=80,
        description="Number of floors"
    ))

    model.add_variable(ParametricVariable(
        name="core_ratio",
        var_type=VariableType.FLOAT,
        min_value=0.20,
        max_value=0.35,
        description="Core area as percentage of floor area"
    ))

    model.add_variable(ParametricVariable(
        name="floor_height",
        var_type=VariableType.FLOAT,
        min_value=12.0,
        max_value=16.0,
        description="Floor-to-floor height in feet"
    ))

    # Add relationships
    model.add_relationship(VariableRelationship(
        name="total_floor_area",
        target_variable="total_floor_area",
        expression="floor_plate_area * floor_count",
        description="Total gross floor area"
    ))

    model.add_relationship(VariableRelationship(
        name="core_area",
        target_variable="core_area",
        expression="floor_plate_area * core_ratio",
        description="Core area per floor"
    ))

    model.add_relationship(VariableRelationship(
        name="rentable_area",
        target_variable="rentable_area",
        expression="floor_plate_area * (1 - core_ratio) * floor_count",
        description="Total rentable area"
    ))

    # Add derived variables for mass geometry
    model.add_variable(ParametricVariable(
        name="length",
        var_type=VariableType.FLOAT,
        min_value=100.0,
        max_value=250.0,
        description="Building length (approximate)"
    ))

    model.add_variable(ParametricVariable(
        name="width",
        var_type=VariableType.FLOAT,
        min_value=80.0,
        max_value=200.0,
        description="Building width (approximate)"
    ))

    return model


def create_campus_office_model(
    building_count: int = 5,
    min_height: float = 40.0,
    max_height: float = 80.0
) -> ParametricModel:
    """
    Create a parametric model for a low-rise campus office.

    Variables:
    - building_count: Number of buildings
    - height: Building height
    - footprint_length: Building length
    - footprint_width: Building width
    - courtyard_width: Width of courtyard (if applicable)

    Usage:
        model = create_campus_office_model(building_count=3)
    """
    model = ParametricModel(
        name="Campus Office",
        description="Low-rise campus office with optional courtyard configuration"
    )

    model.add_variable(ParametricVariable(
        name="height",
        var_type=VariableType.FLOAT,
        min_value=min_height,
        max_value=max_height,
        description="Building height in feet"
    ))

    model.add_variable(ParametricVariable(
        name="footprint_length",
        var_type=VariableType.FLOAT,
        min_value=120.0,
        max_value=300.0,
        description="Building footprint length"
    ))

    model.add_variable(ParametricVariable(
        name="footprint_width",
        var_type=VariableType.FLOAT,
        min_value=80.0,
        max_value=200.0,
        description="Building footprint width"
    ))

    model.add_variable(ParametricVariable(
        name="floor_count",
        var_type=VariableType.INTEGER,
        min_value=2,
        max_value=8,
        description="Number of floors"
    ))

    model.add_variable(ParametricVariable(
        name="has_courtyard",
        var_type=VariableType.BOOLEAN,
        description="Whether buildings are arranged around a courtyard"
    ))

    model.add_variable(ParametricVariable(
        name="courtyard_width",
        var_type=VariableType.FLOAT,
        min_value=50.0,
        max_value=150.0,
        description="Courtyard width (if applicable)"
    ))

    model.add_variable(ParametricVariable(
        name="building_spacing",
        var_type=VariableType.FLOAT,
        min_value=30.0,
        max_value=80.0,
        description="Spacing between buildings"
    ))

    # Add relationships
    model.add_relationship(VariableRelationship(
        name="floor_area",
        target_variable="floor_area",
        expression="footprint_length * footprint_width * floor_count",
        description="Total floor area per building"
    ))

    return model


def create_multifamily_model(
    unit_mix: str = "mix"
) -> ParametricModel:
    """
    Create a parametric model for multifamily housing.

    Variables:
    - unit_count: Total number of units
    - unit_depth: Depth of typical unit
    - corridor_width: Corridor width
    - floor_count: Number of floors
    - units_per_floor: Units per floor

    Usage:
        model = create_multifamily_model(unit_mix="mix")
    """
    model = ParametricModel(
        name="Multifamily Housing",
        description="Apartment building with variable unit count, depth, and corridor"
    )

    model.add_variable(ParametricVariable(
        name="unit_count",
        var_type=VariableType.INTEGER,
        min_value=20,
        max_value=300,
        description="Total number of dwelling units"
    ))

    model.add_variable(ParametricVariable(
        name="unit_depth",
        var_type=VariableType.FLOAT,
        min_value=30.0,
        max_value=50.0,
        description="Depth of typical unit in feet"
    ))

    model.add_variable(ParametricVariable(
        name="unit_width",
        var_type=VariableType.FLOAT,
        min_value=18.0,
        max_value=30.0,
        description="Width of typical unit in feet"
    ))

    model.add_variable(ParametricVariable(
        name="corridor_width",
        var_type=VariableType.FLOAT,
        min_value=6.0,
        max_value=12.0,
        description="Interior corridor width"
    ))

    model.add_variable(ParametricVariable(
        name="floor_count",
        var_type=VariableType.INTEGER,
        min_value=3,
        max_value=30,
        description="Number of floors"
    ))

    model.add_variable(ParametricVariable(
        name="units_per_floor",
        var_type=VariableType.INTEGER,
        min_value=4,
        max_value=16,
        description="Units per floor"
    ))

    model.add_variable(ParametricVariable(
        name="building_height",
        var_type=VariableType.FLOAT,
        min_value=40.0,
        max_value=150.0,
        description="Building height"
    ))

    model.add_variable(ParametricVariable(
        name="core_ratio",
        var_type=VariableType.FLOAT,
        min_value=0.15,
        max_value=0.25,
        description="Core and circulation area ratio"
    ))

    # Add relationships
    model.add_relationship(VariableRelationship(
        name="floor_area",
        target_variable="floor_area",
        expression="unit_width * units_per_floor * (unit_depth + corridor_width)",
        description="Approximate floor area"
    ))

    model.add_relationship(VariableRelationship(
        name="total_floor_area",
        target_variable="total_floor_area",
        expression="floor_area * floor_count",
        description="Total gross floor area"
    ))

    return model


def create_townhouse_model(
    unit_count: int = 10
) -> ParametricModel:
    """
    Create a parametric model for townhouse row housing.

    Variables:
    - unit_count: Number of townhouse units
    - unit_width: Width of each unit
    - unit_depth: Depth of each unit
    - floor_count: Floors per unit
    - set_back: Setback from street

    Usage:
        model = create_townhouse_model(unit_count=12)
    """
    model = ParametricModel(
        name="Townhouse Row Housing",
        description="Row housing with variable unit dimensions and count"
    )

    model.add_variable(ParametricVariable(
        name="unit_count",
        var_type=VariableType.INTEGER,
        min_value=3,
        max_value=30,
        description="Number of townhouse units"
    ))

    model.add_variable(ParametricVariable(
        name="unit_width",
        var_type=VariableType.FLOAT,
        min_value=16.0,
        max_value=28.0,
        description="Width of each unit"
    ))

    model.add_variable(ParametricVariable(
        name="unit_depth",
        var_type=VariableType.FLOAT,
        min_value=35.0,
        max_value=60.0,
        description="Depth of each unit"
    ))

    model.add_variable(ParametricVariable(
        name="floor_count",
        var_type=VariableType.INTEGER,
        min_value=2,
        max_value=4,
        description="Floors per unit"
    ))

    model.add_variable(ParametricVariable(
        name="floor_height",
        var_type=VariableType.FLOAT,
        min_value=10.0,
        max_value=12.0,
        description="Floor-to-floor height"
    ))

    model.add_variable(ParametricVariable(
        name="set_back",
        var_type=VariableType.FLOAT,
        min_value=10.0,
        max_value=30.0,
        description="Front setback from street"
    ))

    model.add_variable(ParametricVariable(
        name="side_yard",
        var_type=VariableType.FLOAT,
        min_value=0.0,
        max_value=10.0,
        description="Side yard between units"
    ))

    # Add relationships
    model.add_relationship(VariableRelationship(
        name="total_width",
        target_variable="total_width",
        expression="unit_count * unit_width + (unit_count - 1) * side_yard",
        description="Total width of row"
    ))

    model.add_relationship(VariableRelationship(
        name="building_height",
        target_variable="building_height",
        expression="floor_count * floor_height",
        description="Building height"
    ))

    model.add_relationship(VariableRelationship(
        name="unit_area",
        target_variable="unit_area",
        expression="unit_width * unit_depth * floor_count",
        description="Gross area per unit"
    ))

    return model


def create_mixed_use_model() -> ParametricModel:
    """
    Create a parametric model for mixed-use development (podium + tower).

    Variables:
    - podium_height: Height of retail/base podium
    - podium_floors: Number of podium floors
    - tower_height: Height of residential tower above podium
    - tower_floors: Number of tower floors
    - footprint_area: Building footprint area
    - podium_ratio: Ratio of podium to total height

    Usage:
        model = create_mixed_use_model()
    """
    model = ParametricModel(
        name="Mixed-Use Development",
        description="Podium + tower configuration with separate residential and retail components"
    )

    model.add_variable(ParametricVariable(
        name="podium_height",
        var_type=VariableType.FLOAT,
        min_value=40.0,
        max_value=80.0,
        description="Height of retail podium"
    ))

    model.add_variable(ParametricVariable(
        name="podium_floors",
        var_type=VariableType.INTEGER,
        min_value=2,
        max_value=6,
        description="Number of podium floors"
    ))

    model.add_variable(ParametricVariable(
        name="tower_height",
        var_type=VariableType.FLOAT,
        min_value=100.0,
        max_value=400.0,
        description="Height of residential tower"
    ))

    model.add_variable(ParametricVariable(
        name="tower_floors",
        var_type=VariableType.INTEGER,
        min_value=15,
        max_value=60,
        description="Number of tower floors"
    ))

    model.add_variable(ParametricVariable(
        name="footprint_length",
        var_type=VariableType.FLOAT,
        min_value=150.0,
        max_value=300.0,
        description="Building footprint length"
    ))

    model.add_variable(ParametricVariable(
        name="footprint_width",
        var_type=VariableType.FLOAT,
        min_value=100.0,
        max_value=200.0,
        description="Building footprint width"
    ))

    model.add_variable(ParametricVariable(
        name="setback_above_podium",
        var_type=VariableType.FLOAT,
        min_value=10.0,
        max_value=30.0,
        description="Setback of tower from podium edge"
    ))

    # Add relationships
    model.add_relationship(VariableRelationship(
        name="total_height",
        target_variable="total_height",
        expression="podium_height + tower_height",
        description="Total building height"
    ))

    model.add_relationship(VariableRelationship(
        name="podium_area",
        target_variable="podium_area",
        expression="footprint_length * footprint_width * podium_floors",
        description="Total podium floor area"
    ))

    model.add_relationship(VariableRelationship(
        name="tower_footprint_length",
        target_variable="tower_footprint_length",
        expression="footprint_length - 2 * setback_above_podium",
        description="Tower footprint length (with setback)"
    ))

    model.add_relationship(VariableRelationship(
        name="tower_footprint_width",
        target_variable="tower_footprint_width",
        expression="footprint_width - 2 * setback_above_podium",
        description="Tower footprint width (with setback)"
    ))

    model.add_relationship(VariableRelationship(
        name="tower_floor_area",
        target_variable="tower_floor_area",
        expression="tower_footprint_length * tower_footprint_width * tower_floors",
        description="Total tower floor area"
    ))

    model.add_relationship(VariableRelationship(
        name="total_floor_area",
        target_variable="total_floor_area",
        expression="podium_area + tower_floor_area",
        description="Total gross floor area"
    ))

    return model


def create_lab_research_model() -> ParametricModel:
    """
    Create a parametric model for lab/research building.

    Variables:
    - lab_ratio: Percentage of space that is lab (vs office)
    - floor_plate_size: Floor plate area
    - floor_count: Number of floors
    - height: Building height
    - module_width: Lab module width (typically 11' for research)

    Usage:
        model = create_lab_research_model()
    """
    model = ParametricModel(
        name="Lab/Research Building",
        description="Research facility with variable lab/office mix"
    )

    model.add_variable(ParametricVariable(
        name="lab_ratio",
        var_type=VariableType.FLOAT,
        min_value=0.4,
        max_value=0.8,
        description="Percentage of space that is lab (vs office/support)"
    ))

    model.add_variable(ParametricVariable(
        name="floor_plate_area",
        var_type=VariableType.FLOAT,
        min_value=15000.0,
        max_value=60000.0,
        description="Floor plate area"
    ))

    model.add_variable(ParametricVariable(
        name="floor_count",
        var_type=VariableType.INTEGER,
        min_value=3,
        max_value=12,
        description="Number of floors"
    ))

    model.add_variable(ParametricVariable(
        name="height",
        var_type=VariableType.FLOAT,
        min_value=50.0,
        max_value=180.0,
        description="Building height"
    ))

    model.add_variable(ParametricVariable(
        name="module_width",
        var_type=VariableType.FLOAT,
        min_value=10.0,
        max_value=12.0,
        description="Lab module width (typically 11')"
    ))

    model.add_variable(ParametricVariable(
        name="core_ratio",
        var_type=VariableType.FLOAT,
        min_value=0.20,
        max_value=0.30,
        description="Core area ratio"
    ))

    # Add relationships
    model.add_relationship(VariableRelationship(
        name="total_floor_area",
        target_variable="total_floor_area",
        expression="floor_plate_area * floor_count",
        description="Total gross floor area"
    ))

    model.add_relationship(VariableRelationship(
        name="lab_area",
        target_variable="lab_area",
        expression="total_floor_area * lab_ratio * (1 - core_ratio)",
        description="Total lab area"
    ))

    return model


# Quick access function to get all templates
def get_all_templates() -> Dict[str, ParametricModel]:
    """
    Get all available parametric model templates.

    Returns:
        Dictionary mapping template names to ParametricModel instances
    """
    return {
        "office_tower": create_office_tower_model(),
        "campus_office": create_campus_office_model(),
        "multifamily": create_multifamily_model(),
        "townhouse": create_townhouse_model(),
        "mixed_use": create_mixed_use_model(),
        "lab_research": create_lab_research_model(),
    }


# Template metadata for discovery
TEMPLATE_METADATA = {
    "office_tower": {
        "name": "Office Tower",
        "description": "High-rise office building with variable height and floor plate",
        "typical_height_range": (100, 300),
        "typical_area_range": (100000, 1500000),
        "variables": ["height", "floor_plate_area", "floor_count", "core_ratio"]
    },
    "campus_office": {
        "name": "Campus Office",
        "description": "Low-rise office campus with courtyard options",
        "typical_height_range": (40, 80),
        "typical_area_range": (30000, 150000),
        "variables": ["height", "footprint_length", "footprint_width", "has_courtyard"]
    },
    "multifamily": {
        "name": "Multifamily Housing",
        "description": "Apartment building with variable unit mix",
        "typical_height_range": (40, 150),
        "typical_area_range": (50000, 400000),
        "variables": ["unit_count", "unit_depth", "unit_width", "floor_count"]
    },
    "townhouse": {
        "name": "Townhouse Row Housing",
        "description": "Row housing with variable unit dimensions",
        "typical_height_range": (25, 50),
        "typical_area_range": (10000, 80000),
        "variables": ["unit_count", "unit_width", "unit_depth", "floor_count"]
    },
    "mixed_use": {
        "name": "Mixed-Use Development",
        "description": "Podium + tower with retail and residential",
        "typical_height_range": (150, 450),
        "typical_area_range": (200000, 800000),
        "variables": ["podium_height", "tower_height", "footprint_length", "footprint_width"]
    },
    "lab_research": {
        "name": "Lab/Research Building",
        "description": "Research facility with variable lab/office mix",
        "typical_height_range": (50, 180),
        "typical_area_range": (80000, 500000),
        "variables": ["lab_ratio", "floor_plate_area", "floor_count", "module_width"]
    }
}


def list_templates() -> str:
    """
    List all available templates with descriptions.

    Returns:
        JSON string of template metadata
    """
    import json
    return json.dumps(TEMPLATE_METADATA, indent=2)
