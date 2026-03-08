"""
Constraint System for Generative Massing

Defines design constraints and solvers to filter and optimize designs.

Usage:
    solver = ConstraintSolver()

    # Add constraints
    solver.add_constraint(Constraint(
        "volume_min", ConstraintType.VOLUME_MIN, 50000
    ))

    # Filter designs
    valid_designs = solver.filter_designs(designs)

    # Optimize a design
    optimized = solver.optimize_design(
        design, constraints, objective="minimize_floor_area"
    )
"""

from typing import List, Dict, Any, Callable, Optional, Tuple
from enum import Enum
import random
import math
import copy

from .parametric import ParametricModel


class ConstraintType(Enum):
    """Types of design constraints"""
    VOLUME_MIN = "volume_min"
    VOLUME_MAX = "volume_max"
    HEIGHT_MIN = "height_min"
    HEIGHT_MAX = "height_max"
    FLOOR_AREA_MIN = "floor_area_min"
    FLOOR_AREA_MAX = "floor_area_max"
    FOOTPRINT_AREA_MIN = "footprint_area_min"
    FOOTPRINT_AREA_MAX = "footprint_area_max"
    ASPECT_RATIO_MIN = "aspect_ratio_min"
    ASPECT_RATIO_MAX = "aspect_ratio_max"
    SETBACK_FRONT = "setback_front"
    SETBACK_BACK = "setback_back"
    SETBACK_LEFT = "setback_left"
    SETBACK_RIGHT = "setback_right"
    SOLAR_ACCESS = "solar_access"
    CUSTOM = "custom"


class Constraint:
    """
    A single design constraint.

    Attributes:
        name: Constraint name
        type: Constraint type
        value: Constraint value (threshold)
        weight: Importance for optimization (0-1, default 1)
        description: Human-readable description
    """

    def __init__(
        self,
        name: str,
        constraint_type: ConstraintType,
        value: float,
        weight: float = 1.0,
        description: str = ""
    ):
        self.name = name
        self.type = constraint_type
        self.value = value
        self.weight = weight
        self.description = description

    def evaluate(self, design: Dict[str, Any], context: Dict = None) -> Tuple[bool, float]:
        """
        Evaluate if a design satisfies this constraint.

        Args:
            design: Design dictionary with variable values
            context: Optional context with calculated metrics (volume, area, etc.)

        Returns:
            (is_satisfied, violation_amount)
        """
        context = context or {}

        # Calculate metrics from design if not provided
        if self.type in [ConstraintType.VOLUME_MIN, ConstraintType.VOLUME_MAX]:
            metric = context.get('volume', self._calculate_volume(design))
            if self.type == ConstraintType.VOLUME_MIN:
                return (metric >= self.value, max(0, self.value - metric))
            else:
                return (metric <= self.value, max(0, metric - self.value))

        elif self.type in [ConstraintType.HEIGHT_MIN, ConstraintType.HEIGHT_MAX]:
            metric = design.get('height', 0)
            if self.type == ConstraintType.HEIGHT_MIN:
                return (metric >= self.value, max(0, self.value - metric))
            else:
                return (metric <= self.value, max(0, metric - self.value))

        elif self.type in [ConstraintType.FLOOR_AREA_MIN, ConstraintType.FLOOR_AREA_MAX]:
            metric = context.get('floor_area', self._calculate_floor_area(design))
            if self.type == ConstraintType.FLOOR_AREA_MIN:
                return (metric >= self.value, max(0, self.value - metric))
            else:
                return (metric <= self.value, max(0, metric - self.value))

        elif self.type in [ConstraintType.FOOTPRINT_AREA_MIN, ConstraintType.FOOTPRINT_AREA_MAX]:
            metric = context.get('footprint_area', self._calculate_footprint_area(design))
            if self.type == ConstraintType.FOOTPRINT_AREA_MIN:
                return (metric >= self.value, max(0, self.value - metric))
            else:
                return (metric <= self.value, max(0, metric - self.value))

        elif self.type in [ConstraintType.ASPECT_RATIO_MIN, ConstraintType.ASPECT_RATIO_MAX]:
            metric = self._calculate_aspect_ratio(design)
            if self.type == ConstraintType.ASPECT_RATIO_MIN:
                return (metric >= self.value, max(0, self.value - metric))
            else:
                return (metric <= self.value, max(0, metric - self.value))

        elif self.type in [ConstraintType.SETBACK_FRONT, ConstraintType.SETBACK_BACK,
                           ConstraintType.SETBACK_LEFT, ConstraintType.SETBACK_RIGHT]:
            # Check setback from property boundary
            boundary = context.get('property_boundary', {})
            position = design.get('position', [0, 0, 0])
            # Simplified check - in reality would check against actual boundary
            return (True, 0.0)  # Placeholder

        elif self.type == ConstraintType.SOLAR_ACCESS:
            # Solar access constraint (e.g., minimum solar envelope)
            metric = context.get('solar_access', 1.0)
            return (metric >= self.value, max(0, self.value - metric))

        elif self.type == ConstraintType.CUSTOM:
            # Custom constraint - should override in subclass
            return (True, 0.0)

        return (True, 0.0)

    def _calculate_volume(self, design: Dict[str, Any]) -> float:
        """Calculate volume from design parameters"""
        length = design.get('length', 0)
        width = design.get('width', 0)
        height = design.get('height', 0)
        return length * width * height

    def _calculate_floor_area(self, design: Dict[str, Any]) -> float:
        """Calculate total floor area"""
        footprint = self._calculate_footprint_area(design)
        floor_count = design.get('floor_count', 1)
        return footprint * floor_count

    def _calculate_footprint_area(self, design: Dict[str, Any]) -> float:
        """Calculate footprint area"""
        length = design.get('length', 0)
        width = design.get('width', 0)
        return length * width

    def _calculate_aspect_ratio(self, design: Dict[str, Any]) -> float:
        """Calculate aspect ratio (length/width)"""
        length = design.get('length', 1)
        width = design.get('width', 1)
        if width == 0:
            return float('inf')
        return length / width

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization"""
        return {
            "name": self.name,
            "type": self.type.value,
            "value": self.value,
            "weight": self.weight,
            "description": self.description
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Constraint':
        """Create from dictionary"""
        return cls(
            name=data["name"],
            constraint_type=ConstraintType(data["type"]),
            value=data["value"],
            weight=data.get("weight", 1.0),
            description=data.get("description", "")
        )


class OptimizationMethod(Enum):
    """Optimization algorithms"""
    HILL_CLIMBING = "hill_climbing"
    SIMULATED_ANNEALING = "simulated_annealing"
    GENETIC_ALGORITHM = "genetic_algorithm"
    RANDOM_SEARCH = "random_search"


class ConstraintSolver:
    """
    Solves and optimizes designs subject to constraints.

    Usage:
        solver = ConstraintSolver()

        # Add constraints
        solver.add_constraint(Constraint("max_height", ConstraintType.HEIGHT_MAX, 200))

        # Filter invalid designs
        valid = solver.filter_designs(designs)

        # Optimize a design
        best = solver.optimize_design(design, objective_function)
    """

    def __init__(self):
        self.constraints: List[Constraint] = []

    def add_constraint(self, constraint: Constraint) -> None:
        """Add a constraint"""
        self.constraints.append(constraint)

    def add_constraints(self, constraints: List[Constraint]) -> None:
        """Add multiple constraints"""
        self.constraints.extend(constraints)

    def clear_constraints(self) -> None:
        """Remove all constraints"""
        self.constraints.clear()

    def evaluate_design(
        self,
        design: Dict[str, Any],
        context: Dict = None
    ) -> Tuple[bool, List[Tuple[Constraint, float]], float]:
        """
        Evaluate a design against all constraints.

        Args:
            design: Design to evaluate
            context: Optional context with metrics

        Returns:
            (is_satisfied, violations, penalty_score)
        """
        context = context or {}
        violations = []
        penalty_score = 0.0

        for constraint in self.constraints:
            satisfied, violation = constraint.evaluate(design, context)
            if not satisfied:
                violations.append((constraint, violation))
                penalty_score += violation * constraint.weight

        return (len(violations) == 0, violations, penalty_score)

    def filter_designs(
        self,
        designs: List[Dict[str, Any]],
        return_violations: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Filter designs to only those that satisfy all constraints.

        Args:
            designs: List of designs to filter
            return_violations: If True, return violations for each design

        Returns:
            Filtered list of valid designs
        """
        valid_designs = []

        for design in designs:
            satisfied, violations, _ = self.evaluate_design(design)

            if satisfied:
                result = design
                if return_violations:
                    result = {"design": design, "violations": []}
                valid_designs.append(result)
            elif return_violations:
                valid_designs.append({
                    "design": design,
                    "violations": [(c.name, v) for c, v in violations]
                })

        return valid_designs

    def rank_designs(
        self,
        designs: List[Dict[str, Any]],
        objective: Callable[[Dict[str, Any]], float] = None
    ) -> List[Tuple[Dict[str, Any], float]]:
        """
        Rank designs by constraint satisfaction and objective function.

        Args:
            designs: List of designs to rank
            objective: Optional objective function (higher is better)

        Returns:
            List of (design, score) tuples, sorted by score (best first)
        """
        scored_designs = []

        for design in designs:
            satisfied, violations, penalty = self.evaluate_design(design)

            # Calculate score
            if satisfied:
                # Valid design - higher objective is better
                obj_value = objective(design) if objective else 0.0
                score = 1000.0 + obj_value  # Base score for being valid
            else:
                # Invalid design - score is negative penalty
                score = -penalty

            scored_designs.append((design, score))

        # Sort by score (descending)
        scored_designs.sort(key=lambda x: x[1], reverse=True)
        return scored_designs

    def optimize_design(
        self,
        initial_design: Dict[str, Any],
        model: ParametricModel,
        objective: Callable[[Dict[str, Any]], float] = None,
        method: OptimizationMethod = OptimizationMethod.HILL_CLIMBING,
        max_iterations: int = 100,
        tolerance: float = 1e-6
    ) -> Dict[str, Any]:
        """
        Optimize a design using the specified method.

        Args:
            initial_design: Starting design
            model: Parametric model defining variables
            objective: Objective function to maximize
            method: Optimization algorithm
            max_iterations: Maximum iterations
            tolerance: Convergence tolerance

        Returns:
            Optimized design
        """
        if method == OptimizationMethod.HILL_CLIMBING:
            return self._hill_climbing(initial_design, model, objective, max_iterations, tolerance)
        elif method == OptimizationMethod.SIMULATED_ANNEALING:
            return self._simulated_annealing(initial_design, model, objective, max_iterations)
        elif method == OptimizationMethod.RANDOM_SEARCH:
            return self._random_search(initial_design, model, objective, max_iterations)
        else:
            return initial_design

    def _hill_climbing(
        self,
        initial_design: Dict[str, Any],
        model: ParametricModel,
        objective: Callable[[Dict[str, Any]], float],
        max_iterations: int,
        tolerance: float
    ) -> Dict[str, Any]:
        """Hill climbing optimization"""
        current = copy.deepcopy(initial_design)
        current_score = objective(current) if objective else 0.0

        for _ in range(max_iterations):
            # Generate neighbor by perturbing one variable
            neighbor = copy.deepcopy(current)
            var_name = random.choice(list(model.variables.keys()))
            var = model.get_variable(var_name)

            # Perturb variable
            if var.type in [var.type.FLOAT, var.type.INTEGER]:
                if var.type == var.type.FLOAT:
                    delta = random.uniform(-0.1, 0.1) * (var.max_value - var.min_value)
                else:
                    delta = random.randint(-1, 1)

                new_value = neighbor.get(var_name, var.default_value) + delta
                # Clamp to range
                new_value = max(var.min_value, min(var.max_value, new_value))
                neighbor[var_name] = new_value

            # Evaluate neighbor
            satisfied, violations, penalty = self.evaluate_design(neighbor)

            if satisfied:
                neighbor_score = objective(neighbor) if objective else 0.0
                if neighbor_score > current_score:
                    improvement = neighbor_score - current_score
                    current = neighbor
                    current_score = neighbor_score

                    if improvement < tolerance:
                        break

        return current

    def _simulated_annealing(
        self,
        initial_design: Dict[str, Any],
        model: ParametricModel,
        objective: Callable[[Dict[str, Any]], float],
        max_iterations: int
    ) -> Dict[str, Any]:
        """Simulated annealing optimization"""
        current = copy.deepcopy(initial_design)
        current_score = objective(current) if objective else 0.0

        best = copy.deepcopy(current)
        best_score = current_score

        # Annealing schedule
        initial_temp = 100.0
        final_temp = 0.01

        for i in range(max_iterations):
            # Calculate temperature
            temp = initial_temp * ((final_temp / initial_temp) ** (i / max_iterations))

            # Generate neighbor
            neighbor = copy.deepcopy(current)
            var_name = random.choice(list(model.variables.keys()))
            var = model.get_variable(var_name)

            # Larger perturbations at high temperature
            if var.type == var.type.FLOAT:
                scale = temp / initial_temp
                delta = random.uniform(-scale, scale) * (var.max_value - var.min_value)
                new_value = neighbor.get(var_name, var.default_value) + delta
                new_value = max(var.min_value, min(var.max_value, new_value))
                neighbor[var_name] = new_value
            elif var.type == var.type.INTEGER:
                delta = random.randint(-2, 2)
                new_value = neighbor.get(var_name, var.default_value) + delta
                new_value = max(var.min_value, min(var.max_value, new_value))
                neighbor[var_name] = int(new_value)

            # Evaluate neighbor
            satisfied, violations, penalty = self.evaluate_design(neighbor)

            if satisfied:
                neighbor_score = objective(neighbor) if objective else 0.0
                delta_score = neighbor_score - current_score

                # Accept if better or with probability
                if delta_score > 0 or random.random() < math.exp(delta_score / (temp + 1e-10)):
                    current = neighbor
                    current_score = neighbor_score

                    if current_score > best_score:
                        best = copy.deepcopy(current)
                        best_score = current_score

        return best

    def _random_search(
        self,
        initial_design: Dict[str, Any],
        model: ParametricModel,
        objective: Callable[[Dict[str, Any]], float],
        max_iterations: int
    ) -> Dict[str, Any]:
        """Random search optimization"""
        best = copy.deepcopy(initial_design)
        best_score = objective(best) if objective else 0.0

        for _ in range(max_iterations):
            # Generate random design
            candidate = model.generate_design()

            # Evaluate
            satisfied, violations, penalty = self.evaluate_design(candidate)

            if satisfied:
                candidate_score = objective(candidate) if objective else 0.0
                if candidate_score > best_score:
                    best = candidate
                    best_score = candidate_score

        return best
