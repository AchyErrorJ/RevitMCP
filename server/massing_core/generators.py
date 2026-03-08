"""
Generative Design Algorithms

Provides various strategies for exploring the design space:
- PermutationGenerator: Systematic exploration of variable combinations
- MorphGenerator: Interpolate between base designs
- ArrayGenerator: Create patterned repetitions

Usage:
    model = ParametricModel("My Model")
    # ... add variables ...

    # Permutation generation
    gen = PermutationGenerator(model)
    designs = gen.generate(count=50, strategy=GenerationStrategy.RANDOM)

    # Morph between designs
    morph = MorphGenerator(model)
    designs = morph.morph_between(design_a, design_b, steps=10)
"""

from typing import List, Dict, Any, Optional, Callable
from enum import Enum
import random
import math
import copy

from .parametric import ParametricModel, ParametricVariable, VariableType


class GenerationStrategy(Enum):
    """Strategies for generating designs"""
    RANDOM = "random"  # Pure random sampling
    PERMUTATION = "permutation"  # Systematic grid sampling
    LATIN_HYPERCUBE = "latin_hypercube"  # Space-filling sampling
    ORTHOGONAL = "orthogonal"  # Orthogonal array sampling


class PermutationGenerator:
    """
    Generate design variations by exploring the parameter space.

    Provides different strategies for sampling the design space:
    - RANDOM: Pure random sampling (fast, good coverage for high dimensions)
    - PERMUTATION: Systematic grid sampling (exhaustive for few variables)
    - LATIN_HYPERCUBE: Space-filling Latin Hypercube Sampling (best overall)
    - ORTHOGONAL: Orthogonal array sampling (balanced design of experiments)

    Usage:
        gen = PermutationGenerator(model)
        designs = gen.generate(count=50, strategy=GenerationStrategy.LATIN_HYPERCUBE)
    """

    def __init__(self, model: ParametricModel):
        """
        Args:
            model: Parametric model to generate designs from
        """
        self.model = model

    def generate(
        self,
        count: int,
        strategy: GenerationStrategy = GenerationStrategy.RANDOM,
        fixed_values: Dict[str, Any] = None,
        progress_callback: Callable[[int, int], None] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate design variations.

        Args:
            count: Number of designs to generate
            strategy: Generation strategy to use
            fixed_values: Variables to fix for all designs
            progress_callback: Optional callback(current, total) for progress updates

        Returns:
            List of design dictionaries
        """
        fixed_values = fixed_values or {}

        if strategy == GenerationStrategy.RANDOM:
            return self._generate_random(count, fixed_values)
        elif strategy == GenerationStrategy.PERMUTATION:
            return self._generate_permutation(count, fixed_values)
        elif strategy == GenerationStrategy.LATIN_HYPERCUBE:
            return self._generate_latin_hypercube(count, fixed_values)
        elif strategy == GenerationStrategy.ORTHOGONAL:
            return self._generate_orthogonal(count, fixed_values)
        else:
            raise ValueError(f"Unknown generation strategy: {strategy}")

    def _generate_random(
        self,
        count: int,
        fixed_values: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Pure random sampling"""
        designs = []
        for i in range(count):
            design = self.model.generate_design(fixed_values)
            designs.append(design)
        return designs

    def _generate_permutation(
        self,
        count: int,
        fixed_values: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Systematic grid sampling.

        For each variable, divide range into equal intervals and
        sample each combination.
        """
        # Get variables that aren't fixed
        free_vars = [
            (name, var)
            for name, var in self.model.variables.items()
            if name not in fixed_values
        ]

        if not free_vars:
            return [self.model.generate_design(fixed_values)]

        # Determine number of divisions per variable
        # Use approximately equal divisions to get close to count
        n_vars = len(free_vars)
        divisions_per_var = max(2, int(round(count ** (1 / n_vars))))

        # Generate all combinations
        designs = []
        var_names = [name for name, _ in free_vars]
        var_values = []

        for name, var in free_vars:
            if var.type == VariableType.FLOAT:
                values = [
                    var.min_value + i * (var.max_value - var.min_value) / (divisions_per_var - 1)
                    for i in range(divisions_per_var)
                ]
            elif var.type == VariableType.INTEGER:
                step = max(1, (var.max_value - var.min_value) // (divisions_per_var - 1))
                values = list(range(int(var.min_value), int(var.max_value) + 1, step))[:divisions_per_var]
            elif var.type == VariableType.CHOICE:
                values = var.choices
            elif var.type == VariableType.BOOLEAN:
                values = [True, False]
            else:
                values = [var.default_value]

            var_values.append(values)

        # Generate Cartesian product
        from itertools import product

        for combination in product(*var_values):
            design = copy.deepcopy(fixed_values)
            for i, var_name in enumerate(var_names):
                design[var_name] = combination[i]

            # Apply relationships
            for rel in self.model.relationships:
                if rel.target_variable in self.model.variables:
                    try:
                        design[rel.target_variable] = rel.evaluate(design)
                    except Exception:
                        pass

            designs.append(design)

            if len(designs) >= count:
                break

        return designs[:count]

    def _generate_latin_hypercube(
        self,
        count: int,
        fixed_values: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Latin Hypercube Sampling - space-filling design.

        Divides each variable's range into count equal intervals and
        samples exactly one point from each interval, ensuring good
        coverage of the design space.
        """
        # Get continuous variables that aren't fixed
        continuous_vars = [
            (name, var)
            for name, var in self.model.variables.items()
            if name not in fixed_values and var.type in [VariableType.FLOAT, VariableType.INTEGER]
        ]

        if not continuous_vars:
            return self._generate_random(count, fixed_values)

        var_names = [name for name, _ in continuous_vars]

        # Generate Latin Hypercube samples
        samples = []
        for i in range(count):
            sample = {}
            for j, (name, var) in enumerate(continuous_vars):
                # Generate one random value in each interval
                interval_size = (var.max_value - var.min_value) / count
                interval_mid = var.min_value + (i + 0.5) * interval_size
                # Add random jitter within interval
                jitter = random.uniform(-interval_size / 2, interval_size / 2)
                value = interval_mid + jitter

                # Clamp to valid range
                value = max(var.min_value, min(var.max_value, value))

                if var.type == VariableType.INTEGER:
                    value = int(round(value))

                sample[name] = value

            samples.append(sample)

        # Shuffle each variable independently
        for var_name in var_names:
            values = [s[var_name] for s in samples]
            random.shuffle(values)
            for i, sample in enumerate(samples):
                sample[var_name] = values[i]

        # Combine with fixed values and apply relationships
        designs = []
        for sample in samples:
            design = copy.deepcopy(fixed_values)
            design.update(sample)

            # Apply relationships
            for rel in self.model.relationships:
                if rel.target_variable in self.model.variables:
                    try:
                        design[rel.target_variable] = rel.evaluate(design)
                    except Exception:
                        pass

            designs.append(design)

        return designs

    def _generate_orthogonal(
        self,
        count: int,
        fixed_values: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Orthogonal array sampling - balanced design of experiments.

        Ensures each level of each variable appears equally often.
        Simplified implementation using 2-3 levels per variable.
        """
        # Get variables that aren't fixed
        free_vars = [
            (name, var)
            for name, var in self.model.variables.items()
            if name not in fixed_values
        ]

        if not free_vars:
            return [self.model.generate_design(fixed_values)]

        # Use 3 levels per variable (low, medium, high)
        designs = []
        for i in range(count):
            design = copy.deepcopy(fixed_values)

            for name, var in free_vars:
                if var.type == VariableType.FLOAT:
                    level = i % 3
                    if level == 0:
                        design[name] = var.min_value
                    elif level == 1:
                        design[name] = (var.min_value + var.max_value) / 2
                    else:
                        design[name] = var.max_value

                elif var.type == VariableType.INTEGER:
                    level = i % 3
                    if level == 0:
                        design[name] = int(var.min_value)
                    elif level == 1:
                        design[name] = int((var.min_value + var.max_value) / 2)
                    else:
                        design[name] = int(var.max_value)

                elif var.type == VariableType.CHOICE:
                    idx = i % len(var.choices)
                    design[name] = var.choices[idx]

                elif var.type == VariableType.BOOLEAN:
                    design[name] = (i % 2 == 0)

                else:
                    design[name] = var.default_value

            # Apply relationships
            for rel in self.model.relationships:
                if rel.target_variable in self.model.variables:
                    try:
                        design[rel.target_variable] = rel.evaluate(design)
                    except Exception:
                        pass

            designs.append(design)

        return designs


class MorphGenerator:
    """
    Interpolate between base designs to create smooth transitions.

    Useful for:
    - Creating gradual variations between extremes
    - Blending features from multiple designs
    - Creating animation sequences of design evolution

    Usage:
        morph = MorphGenerator(model)
        designs = morph.morph_between(design_a, design_b, steps=10)
    """

    def __init__(self, model: ParametricModel):
        """
        Args:
            model: Parametric model containing the variables
        """
        self.model = model

    def morph_between(
        self,
        design_a: Dict[str, Any],
        design_b: Dict[str, Any],
        steps: int = 10,
        ease: str = "linear"
    ) -> List[Dict[str, Any]]:
        """
        Generate designs morphing between two base designs.

        Args:
            design_a: Starting design
            design_b: Ending design
            steps: Number of intermediate designs
            ease: Easing function (linear, ease_in, ease_out, ease_in_out)

        Returns:
            List of designs including start and end
        """
        designs = [design_a]  # Start with design_a

        for i in range(1, steps + 1):
            t = i / (steps + 1)  # Normalized interpolation parameter (0 to 1)

            # Apply easing
            if ease == "ease_in":
                t = t * t
            elif ease == "ease_out":
                t = 1 - (1 - t) * (1 - t)
            elif ease == "ease_in_out":
                t = t * t * (3 - 2 * t)

            # Interpolate each variable
            design = {}
            for var_name in self.model.variables:
                val_a = design_a.get(var_name)
                val_b = design_b.get(var_name)

                # Skip if either value is None
                if val_a is None or val_b is None:
                    design[var_name] = val_a or val_b
                    continue

                var = self.model.get_variable(var_name)

                # Interpolate based on type
                if var.type == VariableType.FLOAT:
                    design[var_name] = val_a + t * (val_b - val_a)

                elif var.type == VariableType.INTEGER:
                    design[var_name] = int(round(val_a + t * (val_b - val_a)))

                elif var.type == VariableType.BOOLEAN:
                    design[var_name] = val_a if t < 0.5 else val_b

                elif var.type == VariableType.CHOICE:
                    # Discrete - switch at midpoint
                    design[var_name] = val_a if t < 0.5 else val_b

                elif var.type == VariableType.POINT:
                    if isinstance(val_a, (list, tuple)) and isinstance(val_b, (list, tuple)):
                        design[var_name] = [
                            val_a[0] + t * (val_b[0] - val_a[0]),
                            val_a[1] + t * (val_b[1] - val_a[1]),
                            val_a[2] + t * (val_b[2] - val_a[2])
                        ]
                    else:
                        design[var_name] = val_a

                else:
                    design[var_name] = val_a

            designs.append(design)

        designs.append(design_b)  # End with design_b
        return designs

    def blend(
        self,
        designs: List[Dict[str, Any]],
        weights: List[float] = None
    ) -> Dict[str, Any]:
        """
        Blend multiple designs together.

        Args:
            designs: List of designs to blend
            weights: Optional weights for each design (default: equal)

        Returns:
            Blended design
        """
        if not designs:
            return {}

        if weights is None:
            weights = [1.0 / len(designs)] * len(designs)

        # Normalize weights
        total_weight = sum(weights)
        if total_weight == 0:
            weights = [1.0 / len(designs)] * len(designs)
        else:
            weights = [w / total_weight for w in weights]

        # Blend each variable
        blended = {}
        for var_name in self.model.variables:
            var = self.model.get_variable(var_name)

            if var.type == VariableType.FLOAT:
                value = sum(
                    weights[i] * d.get(var_name, var.default_value)
                    for i, d in enumerate(designs)
                )
                blended[var_name] = value

            elif var.type == VariableType.INTEGER:
                value = sum(
                    weights[i] * d.get(var_name, var.default_value)
                    for i, d in enumerate(designs)
                )
                blended[var_name] = int(round(value))

            elif var.type == VariableType.BOOLEAN:
                # Majority vote
                true_count = sum(
                    weights[i] for i, d in enumerate(designs)
                    if d.get(var_name, False)
                )
                blended[var_name] = true_count > 0.5

            elif var.type == VariableType.CHOICE:
                # Weighted choice - pick highest weighted value
                choice_weights = {}
                for i, d in enumerate(designs):
                    choice = d.get(var_name)
                    if choice in var.choices:
                        choice_weights[choice] = choice_weights.get(choice, 0) + weights[i]

                if choice_weights:
                    blended[var_name] = max(choice_weights, key=choice_weights.get)
                else:
                    blended[var_name] = var.default_value

            elif var.type == VariableType.POINT:
                # Weighted average of points
                x = sum(
                    weights[i] * d.get(var_name, var.default_value)[0]
                    for i, d in enumerate(designs) if isinstance(d.get(var_name), (list, tuple))
                )
                y = sum(
                    weights[i] * d.get(var_name, var.default_value)[1]
                    for i, d in enumerate(designs) if isinstance(d.get(var_name), (list, tuple))
                )
                z = sum(
                    weights[i] * d.get(var_name, var.default_value)[2]
                    for i, d in enumerate(designs) if isinstance(d.get(var_name), (list, tuple))
                )
                blended[var_name] = [x, y, z]

            else:
                blended[var_name] = var.default_value

        return blended


class ArrayGenerator:
    """
    Create patterned repetitions of a base design.

    Useful for creating:
    - Campus layouts (linear arrays)
    - Radial arrangements (circular patterns)
    - Grid layouts (regular spacing)

    Usage:
        array_gen = ArrayGenerator(model)
        designs = array_gen.create_linear_array(
            base_design, count=5, spacing=100, axis='x'
        )
    """

    def __init__(self, model: ParametricModel):
        """
        Args:
            model: Parametric model
        """
        self.model = model

    def create_linear_array(
        self,
        base_design: Dict[str, Any],
        count: int,
        spacing: float = 100.0,
        axis: str = 'x',
        position_var: str = 'position'
    ) -> List[Dict[str, Any]]:
        """
        Create a linear array of designs.

        Args:
            base_design: Base design to replicate
            count: Number of instances
            spacing: Distance between instances
            axis: Axis for array ('x', 'y', or 'z')
            position_var: Variable name to update with position

        Returns:
            List of designs with updated positions
        """
        designs = []

        for i in range(count):
            design = copy.deepcopy(base_design)

            # Update position
            if position_var in self.model.variables:
                var = self.model.get_variable(position_var)
                if var.type == VariableType.POINT:
                    base_pos = base_design.get(position_var, [0, 0, 0])
                    offset = i * spacing

                    if axis == 'x':
                        design[position_var] = [base_pos[0] + offset, base_pos[1], base_pos[2]]
                    elif axis == 'y':
                        design[position_var] = [base_pos[0], base_pos[1] + offset, base_pos[2]]
                    elif axis == 'z':
                        design[position_var] = [base_pos[0], base_pos[1], base_pos[2] + offset]

            designs.append(design)

        return designs

    def create_radial_array(
        self,
        base_design: Dict[str, Any],
        count: int,
        radius: float = 100.0,
        center: List[float] = None,
        position_var: str = 'position',
        rotation_var: str = None
    ) -> List[Dict[str, Any]]:
        """
        Create a radial/circular array of designs.

        Args:
            base_design: Base design to replicate
            count: Number of instances
            radius: Radius of circle
            center: Center point [x, y, z]
            position_var: Variable name for position
            rotation_var: Optional variable name for rotation angle

        Returns:
            List of designs arranged in circle
        """
        designs = []
        center = center or [0, 0, 0]

        for i in range(count):
            design = copy.deepcopy(base_design)

            # Calculate position on circle
            angle = 2 * math.pi * i / count
            x = center[0] + radius * math.cos(angle)
            y = center[1] + radius * math.sin(angle)
            z = center[2] if len(center) > 2 else 0

            # Update position
            if position_var in self.model.variables:
                design[position_var] = [x, y, z]

            # Update rotation if variable exists
            if rotation_var and rotation_var in self.model.variables:
                # Convert to degrees
                design[rotation_var] = math.degrees(angle)

            designs.append(design)

        return designs

    def create_grid_array(
        self,
        base_design: Dict[str, Any],
        rows: int,
        cols: int,
        x_spacing: float = 100.0,
        y_spacing: float = 100.0,
        position_var: str = 'position'
    ) -> List[Dict[str, Any]]:
        """
        Create a grid array of designs.

        Args:
            base_design: Base design to replicate
            rows: Number of rows
            cols: Number of columns
            x_spacing: Horizontal spacing
            y_spacing: Vertical spacing
            position_var: Variable name for position

        Returns:
            List of designs arranged in grid
        """
        designs = []

        for row in range(rows):
            for col in range(cols):
                design = copy.deepcopy(base_design)

                # Update position
                if position_var in self.model.variables:
                    var = self.model.get_variable(position_var)
                    if var.type == VariableType.POINT:
                        base_pos = base_design.get(position_var, [0, 0, 0])
                        x = base_pos[0] + col * x_spacing
                        y = base_pos[1] + row * y_spacing
                        z = base_pos[2]
                        design[position_var] = [x, y, z]

                designs.append(design)

        return designs
