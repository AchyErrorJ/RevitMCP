"""
Generative Massing Core Module

Provides the foundational algorithms for parametric design exploration,
constraint-based generation, and intelligent variation of building masses.

This module is separate from the MCP tools layer - it contains pure
Python algorithms that can be tested and used independently.

Main Components:
- parametric: Variable and model management
- generators: Design space exploration algorithms
- constraints: Constraint definition and solving
- analysis: Mass geometry and performance analysis
"""

from .parametric import (
    VariableType,
    ParametricVariable,
    ParametricModel,
    VariableRelationship
)

from .generators import (
    PermutationGenerator,
    MorphGenerator,
    ArrayGenerator,
    GenerationStrategy
)

from .constraints import (
    Constraint,
    ConstraintType,
    ConstraintSolver,
    OptimizationMethod
)

from .analysis import (
    MassGeometry,
    MassAnalyzer,
    FloorAreaAnalyzer,
    SolarAnalyzer,
    FacadeAnalyzer
)

from .recommendations import (
    SlotFiller,
    DesignContext,
    BuildingType,
    auto_complete_design,
    analyze_design_feasibility,
    get_building_recommendations
)

__all__ = [
    # Parametric
    'VariableType',
    'ParametricVariable',
    'ParametricModel',
    'VariableRelationship',

    # Generators
    'PermutationGenerator',
    'MorphGenerator',
    'ArrayGenerator',
    'GenerationStrategy',

    # Constraints
    'Constraint',
    'ConstraintType',
    'ConstraintSolver',
    'OptimizationMethod',

    # Analysis
    'MassGeometry',
    'MassAnalyzer',
    'FloorAreaAnalyzer',
    'SolarAnalyzer',
    'FacadeAnalyzer',

    # Recommendations
    'SlotFiller',
    'DesignContext',
    'BuildingType',
    'auto_complete_design',
    'analyze_design_feasibility',
    'get_building_recommendations',
]
