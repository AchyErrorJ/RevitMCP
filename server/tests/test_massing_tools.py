"""
Test Suite for Generative Massing System

Tests the massing_core algorithms and massing_tools MCP integration.
Run with: pytest server/tests/test_massing_tools.py -v
"""

import pytest
import sys
import os

# Add server directory to path
server_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, server_dir)

from massing_core.parametric import (
    ParametricModel, ParametricVariable, VariableType, VariableRelationship
)
from massing_core.generators import (
    PermutationGenerator, MorphGenerator, ArrayGenerator, GenerationStrategy
)
from massing_core.constraints import (
    Constraint, ConstraintType, ConstraintSolver, OptimizationMethod
)
from massing_core.analysis import (
    MassGeometry, MassAnalyzer, FloorAreaAnalyzer, SolarAnalyzer, FacadeAnalyzer, FacadeOrientation
)
from massing_templates import (
    create_office_tower_model,
    create_campus_office_model,
    create_multifamily_model,
    get_all_templates
)


# =============================================================================
# PARAMETRIC MODEL TESTS
# =============================================================================

class TestParametricModel:
    """Test parametric model functionality"""

    def test_create_model(self):
        """Test creating a basic parametric model"""
        model = ParametricModel("Test Model")

        assert model.name == "Test Model"
        assert len(model.variables) == 0
        assert len(model.relationships) == 0

    def test_add_variable(self):
        """Test adding variables to model"""
        model = ParametricModel("Test Model")

        var = ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=200.0
        )

        model.add_variable(var)

        assert len(model.variables) == 1
        assert "height" in model.variables
        assert model.has_variable("height")

    def test_generate_design(self):
        """Test generating a single design"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=200.0
        ))

        model.add_variable(ParametricVariable(
            name="length",
            var_type=VariableType.FLOAT,
            min_value=80.0,
            max_value=150.0
        ))

        design = model.generate_design()

        assert "height" in design
        assert "length" in design
        assert 50.0 <= design["height"] <= 200.0
        assert 80.0 <= design["length"] <= 150.0

    def test_generate_designs(self):
        """Test generating multiple designs"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=200.0
        ))

        designs = model.generate_designs(10)

        assert len(designs) == 10

        for design in designs:
            assert "height" in design
            assert 50.0 <= design["height"] <= 200.0

    def test_validate_design(self):
        """Test design validation"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=200.0
        ))

        # Valid design
        valid_design = {"height": 100.0}
        is_valid, errors = model.validate_design(valid_design)
        assert is_valid
        assert len(errors) == 0

        # Invalid design
        invalid_design = {"height": 300.0}
        is_valid, errors = model.validate_design(invalid_design)
        assert not is_valid
        assert len(errors) > 0

    def test_variable_relationship(self):
        """Test variable relationships"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="length",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=150.0
        ))

        model.add_variable(ParametricVariable(
            name="width",
            var_type=VariableType.FLOAT,
            min_value=40.0,
            max_value=100.0
        ))

        model.add_variable(ParametricVariable(
            name="area",
            var_type=VariableType.FLOAT,
            min_value=2000.0,
            max_value=15000.0
        ))

        # Add relationship
        model.add_relationship(VariableRelationship(
            name="area_calc",
            target_variable="area",
            expression="length * width"
        ))

        # Generate design - area should be calculated
        design = model.generate_design()

        assert "length" in design
        assert "width" in design
        assert "area" in design

        expected_area = design["length"] * design["width"]
        assert abs(design["area"] - expected_area) < 0.01


# =============================================================================
# GENERATOR TESTS
# =============================================================================

class TestPermutationGenerator:
    """Test permutation generation"""

    def test_random_generation(self):
        """Test random generation strategy"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=200.0
        ))

        generator = PermutationGenerator(model)
        designs = generator.generate(20, GenerationStrategy.RANDOM)

        assert len(designs) == 20

        for design in designs:
            assert 50.0 <= design["height"] <= 200.0

    def test_latin_hypercube(self):
        """Test Latin Hypercube Sampling"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=200.0
        ))

        model.add_variable(ParametricVariable(
            name="length",
            var_type=VariableType.FLOAT,
            min_value=80.0,
            max_value=150.0
        ))

        generator = PermutationGenerator(model)
        designs = generator.generate(50, GenerationStrategy.LATIN_HYPERCUBE)

        assert len(designs) == 50

        # Check diversity (should have good coverage)
        heights = [d["height"] for d in designs]
        assert max(heights) > 180  # Should explore high values
        assert min(heights) < 70   # Should explore low values

    def test_permutation_strategy(self):
        """Test systematic permutation strategy"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=100.0
        ))

        model.add_variable(ParametricVariable(
            name="length",
            var_type=VariableType.FLOAT,
            min_value=80.0,
            max_value=120.0
        ))

        generator = PermutationGenerator(model)
        designs = generator.generate(9, GenerationStrategy.PERMUTATION)

        # Permutation should create regular grid
        assert len(designs) == 9


class TestMorphGenerator:
    """Test morphing between designs"""

    def test_morph_between(self):
        """Test morphing between two designs"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=200.0
        ))

        model.add_variable(ParametricVariable(
            name="length",
            var_type=VariableType.FLOAT,
            min_value=80.0,
            max_value=150.0
        ))

        design_a = {"height": 50.0, "length": 80.0}
        design_b = {"height": 200.0, "length": 150.0}

        morph_gen = MorphGenerator(model)
        designs = morph_gen.morph_between(design_a, design_b, steps=5)

        assert len(designs) == 7  # 5 intermediate + 2 endpoints

        # Check interpolation
        assert designs[0]["height"] == 50.0
        assert designs[-1]["height"] == 200.0
        assert designs[3]["height"] > designs[2]["height"]  # Increasing

    def test_blend_designs(self):
        """Test blending multiple designs"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            min_value=50.0,
            max_value=200.0
        ))

        morph_gen = MorphGenerator(model)

        design_a = {"height": 50.0}
        design_b = {"height": 150.0}
        design_c = {"height": 100.0}

        blended = morph_gen.blend([design_a, design_b, design_c])

        # Should average to 100
        assert abs(blended["height"] - 100.0) < 0.01


class TestArrayGenerator:
    """Test array generation"""

    def test_linear_array(self):
        """Test creating linear array"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="position",
            var_type=VariableType.POINT
        ))

        model.add_variable(ParametricVariable(
            name="height",
            var_type=VariableType.FLOAT,
            default_value=100.0
        ))

        base_design = {"position": [0, 0, 0], "height": 100.0}

        array_gen = ArrayGenerator(model)
        designs = array_gen.create_linear_array(base_design, count=5, spacing=50.0)

        assert len(designs) == 5

        # Check spacing
        positions = [d["position"] for d in designs]
        assert positions[0][0] == 0
        assert positions[1][0] == 50.0
        assert positions[2][0] == 100.0

    def test_radial_array(self):
        """Test creating radial array"""
        model = ParametricModel("Test Model")

        model.add_variable(ParametricVariable(
            name="position",
            var_type=VariableType.POINT
        ))

        base_design = {"position": [0, 0, 0]}

        array_gen = ArrayGenerator(model)
        designs = array_gen.create_radial_array(base_design, count=4, radius=100.0)

        assert len(designs) == 4

        # Check circular arrangement
        positions = [d["position"] for d in designs]

        # All should be at radius 100 from origin
        for pos in positions:
            distance = (pos[0]**2 + pos[1]**2) ** 0.5
            assert abs(distance - 100.0) < 1.0


# =============================================================================
# CONSTRAINT TESTS
# =============================================================================

class TestConstraint:
    """Test constraint evaluation"""

    def test_volume_constraint(self):
        """Test volume constraint evaluation"""
        design = {"length": 100.0, "width": 80.0, "height": 150.0}

        constraint = Constraint(
            name="min_volume",
            constraint_type=ConstraintType.VOLUME_MIN,
            value=500000.0
        )

        satisfied, violation = constraint.evaluate(design)

        # Volume = 100 * 80 * 150 = 1,200,000
        assert satisfied
        assert violation == 0.0

    def test_height_constraint(self):
        """Test height constraint evaluation"""
        design = {"height": 150.0}

        constraint = Constraint(
            name="max_height",
            constraint_type=ConstraintType.HEIGHT_MAX,
            value=200.0
        )

        satisfied, violation = constraint.evaluate(design)

        assert satisfied
        assert violation == 0.0

        # Test violation
        constraint_max = Constraint(
            name="max_height_100",
            constraint_type=ConstraintType.HEIGHT_MAX,
            value=100.0
        )

        satisfied, violation = constraint_max.evaluate(design)

        assert not satisfied
        assert violation > 0


class TestConstraintSolver:
    """Test constraint solving"""

    def test_filter_designs(self):
        """Test filtering designs by constraints"""
        # Create test designs
        designs = [
            {"height": 100.0, "length": 80.0, "width": 60.0},
            {"height": 250.0, "length": 100.0, "width": 80.0},  # Too tall
            {"height": 120.0, "length": 90.0, "width": 70.0},
            {"height": 180.0, "length": 110.0, "width": 90.0},
        ]

        # Add constraint
        constraint = Constraint(
            name="max_height",
            constraint_type=ConstraintType.HEIGHT_MAX,
            value=200.0
        )

        solver = ConstraintSolver()
        solver.add_constraint(constraint)

        filtered = solver.filter_designs(designs)

        # Should filter out the 250' tall design
        assert len(filtered) == 3

    def test_rank_designs(self):
        """Test ranking designs by constraints and objective"""
        designs = [
            {"height": 100.0, "length": 80.0, "width": 60.0},
            {"height": 150.0, "length": 100.0, "width": 80.0},
            {"height": 120.0, "length": 90.0, "width": 70.0},
        ]

        constraint = Constraint(
            name="max_height",
            constraint_type=ConstraintType.HEIGHT_MAX,
            value=200.0
        )

        solver = ConstraintSolver()
        solver.add_constraint(constraint)

        # Objective: maximize floor area
        def objective(design):
            return design["length"] * design["width"]

        ranked = solver.rank_designs(designs, objective)

        assert len(ranked) == 3

        # Highest area should be first
        best_design = ranked[0][0]
        assert best_design["length"] == 100.0
        assert best_design["width"] == 80.0


# =============================================================================
# ANALYSIS TESTS
# =============================================================================

class TestMassGeometry:
    """Test mass geometry calculations"""

    def test_calculate_volume(self):
        """Test volume calculation"""
        design = {"length": 100.0, "width": 80.0, "height": 150.0}

        geometry = MassGeometry(design)

        assert geometry.volume == 100.0 * 80.0 * 150.0
        assert geometry.volume == 1200000.0

    def test_calculate_areas(self):
        """Test area calculations"""
        design = {
            "length": 100.0,
            "width": 80.0,
            "height": 150.0,
            "floor_count": 30
        }

        geometry = MassGeometry(design)

        assert geometry.footprint_area == 100.0 * 80.0
        assert geometry.floor_area == geometry.footprint_area * 30

    def test_facade_breakdown(self):
        """Test facade area breakdown"""
        design = {"length": 100.0, "width": 80.0, "height": 150.0}

        geometry = MassGeometry(design)

        # North/South facades: length * height
        assert geometry.facades[FacadeOrientation.NORTH] == 100.0 * 150.0

        # East/West facades: width * height
        assert geometry.facades[FacadeOrientation.EAST] == 80.0 * 150.0


class TestMassAnalyzer:
    """Test mass analysis"""

    def test_analyze_design(self):
        """Test complete design analysis"""
        design = {
            "length": 120.0,
            "width": 80.0,
            "height": 150.0,
            "floor_count": 30
        }

        analyzer = MassAnalyzer()
        metrics = analyzer.analyze(design)

        assert "volume" in metrics
        assert "floor_area" in metrics
        assert "aspect_ratio" in metrics
        assert "slenderness_ratio" in metrics

        assert metrics["volume"] == 120.0 * 80.0 * 150.0
        assert metrics["aspect_ratio"] == 120.0 / 80.0

    def test_compare_designs(self):
        """Test comparing multiple designs"""
        designs = [
            {"length": 100.0, "width": 80.0, "height": 100.0, "floor_count": 20},
            {"length": 120.0, "width": 90.0, "height": 150.0, "floor_count": 30},
            {"length": 80.0, "width": 60.0, "height": 80.0, "floor_count": 15},
        ]

        analyzer = MassAnalyzer()
        results = analyzer.compare_designs(designs)

        assert len(results) == 3

        # Check percentiles are calculated
        assert "volume_percentile" in results[0]


class TestFloorAreaAnalyzer:
    """Test floor area analysis"""

    def test_breakdown(self):
        """Test floor area breakdown"""
        design = {
            "length": 100.0,
            "width": 80.0,
            "floor_count": 20,
            "core_ratio": 0.25
        }

        analyzer = FloorAreaAnalyzer()
        breakdown = analyzer.breakdown(design)

        assert "gross_floor_area" in breakdown
        assert "net_floor_area" in breakdown
        assert "core_area" in breakdown
        assert "efficiency" in breakdown

        # Gross = 100 * 80 * 20 = 160,000
        assert breakdown["gross_floor_area"] == 160000.0

    def test_far_calculation(self):
        """Test FAR calculation"""
        design = {
            "length": 100.0,
            "width": 80.0,
            "floor_count": 10
        }

        analyzer = FloorAreaAnalyzer()
        far_metrics = analyzer.calculate_far(design, site_area=50000.0)

        assert far_metrics["far"] == (100.0 * 80.0 * 10) / 50000.0


# =============================================================================
# TEMPLATE TESTS
# =============================================================================

class TestTemplates:
    """Test parametric model templates"""

    def test_office_tower_template(self):
        """Test office tower template"""
        model = create_office_tower_model()

        assert model.name == "Office Tower"
        assert len(model.variables) > 0
        assert model.has_variable("height")
        assert model.has_variable("floor_plate_area")

    def test_campus_office_template(self):
        """Test campus office template"""
        model = create_campus_office_model()

        assert model.name == "Campus Office"
        assert model.has_variable("has_courtyard")

    def test_multifamily_template(self):
        """Test multifamily template"""
        model = create_multifamily_model()

        assert model.name == "Multifamily Housing"
        assert model.has_variable("unit_count")
        assert model.has_variable("unit_depth")

    def test_get_all_templates(self):
        """Test getting all templates"""
        templates = get_all_templates()

        assert isinstance(templates, dict)
        assert len(templates) > 0
        assert "office_tower" in templates
        assert "campus_office" in templates
        assert "multifamily" in templates


# =============================================================================
# INTEGRATION TESTS
# =============================================================================

class TestIntegration:
    """Integration tests for complete workflows"""

    def test_complete_workflow(self):
        """Test end-to-end generative massing workflow"""
        # Step 1: Create model
        model = create_office_tower_model()

        # Step 2: Generate variations
        generator = PermutationGenerator(model)
        designs = generator.generate(100, GenerationStrategy.LATIN_HYPERCUBE)

        assert len(designs) == 100

        # Step 3: Apply constraints
        constraint = Constraint(
            name="max_height",
            constraint_type=ConstraintType.HEIGHT_MAX,
            value=250.0
        )

        solver = ConstraintSolver()
        solver.add_constraint(constraint)

        filtered = solver.filter_designs(designs)

        assert len(filtered) < len(designs)  # Some should be filtered

        # Step 4: Analyze top designs
        analyzer = MassAnalyzer()
        top_designs = filtered[:10]
        analyzed = [analyzer.analyze(d) for d in top_designs]

        assert len(analyzed) == 10

        # All should have volume and floor area
        for metrics in analyzed:
            assert "volume" in metrics
            assert "floor_area" in metrics

    def test_performance_large_generation(self):
        """Test performance with large design generation"""
        import time

        model = create_office_tower_model()

        generator = PermutationGenerator(model)

        start = time.time()
        designs = generator.generate(500, GenerationStrategy.LATIN_HYPERCUBE)
        elapsed = time.time() - start

        assert len(designs) == 500

        # Should be reasonably fast (< 10 seconds for 500 designs)
        assert elapsed < 10.0

        print(f"\nGenerated 500 designs in {elapsed:.2f} seconds")

    def test_performance_constraint_filtering(self):
        """Test performance of constraint filtering"""
        import time

        model = create_office_tower_model()
        generator = PermutationGenerator(model)
        designs = generator.generate(1000, GenerationStrategy.RANDOM)

        constraints = [
            Constraint("max_height", ConstraintType.HEIGHT_MAX, 250.0),
            Constraint("min_floor_area", ConstraintType.FLOOR_AREA_MIN, 100000.0),
        ]

        solver = ConstraintSolver()
        solver.add_constraints(constraints)

        start = time.time()
        filtered = solver.filter_designs(designs)
        elapsed = time.time() - start

        # Should be fast (< 2 seconds for 1000 designs with 2 constraints)
        assert elapsed < 2.0

        print(f"\nFiltered 1000 designs with 2 constraints in {elapsed:.2f} seconds")


# =============================================================================
# RUN TESTS
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
