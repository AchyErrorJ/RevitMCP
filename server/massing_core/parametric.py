"""
Parametric Variable System

Defines the parametric model foundation for generative massing.
Manages design variables and their relationships.

Usage:
    model = ParametricModel("Office Tower")
    model.add_variable(ParametricVariable("height", VariableType.FLOAT, 100, 50, 200))
    model.add_variable(ParametricVariable("floor_count", VariableType.INTEGER, 20, 5, 50))

    # Generate a design instance
    design = model.generate_design()
    print(design["height"])  # e.g., 127.5
"""

from typing import Any, List, Dict, Optional, Callable
from enum import Enum
import random
import copy


class VariableType(Enum):
    """Types of parametric variables"""
    FLOAT = "float"
    INTEGER = "integer"
    CHOICE = "choice"
    POINT = "point"  # [x, y, z]
    BOOLEAN = "boolean"


class ParametricVariable:
    """
    A single parametric design variable.

    Attributes:
        name: Variable name (e.g., "height", "floor_count")
        type: Variable type (FLOAT, INTEGER, CHOICE, POINT, BOOLEAN)
        default_value: Default value for this variable
        min_value: Minimum value (for FLOAT/INTEGER)
        max_value: Maximum value (for FLOAT/INTEGER)
        choices: List of choices (for CHOICE type)
        description: Human-readable description
    """

    def __init__(
        self,
        name: str,
        var_type: VariableType,
        default_value: Any = None,
        min_value: float = None,
        max_value: float = None,
        choices: List[Any] = None,
        description: str = ""
    ):
        self.name = name
        self.type = var_type
        self.default_value = default_value
        self.min_value = min_value
        self.max_value = max_value
        self.choices = choices or []
        self.description = description

        # Set default value if not provided
        if default_value is None:
            self.default_value = self._get_default_value()

    def _get_default_value(self) -> Any:
        """Get a sensible default value based on variable type"""
        if self.type == VariableType.FLOAT:
            return (self.min_value + self.max_value) / 2 if self.min_value is not None else 0.0
        elif self.type == VariableType.INTEGER:
            return int((self.min_value + self.max_value) / 2) if self.min_value is not None else 1
        elif self.type == VariableType.CHOICE:
            return self.choices[0] if self.choices else None
        elif self.type == VariableType.BOOLEAN:
            return True
        elif self.type == VariableType.POINT:
            return [0.0, 0.0, 0.0]
        return None

    def validate(self, value: Any) -> bool:
        """Validate a value against this variable's constraints"""
        if self.type == VariableType.FLOAT:
            if not isinstance(value, (int, float)):
                return False
            if self.min_value is not None and value < self.min_value:
                return False
            if self.max_value is not None and value > self.max_value:
                return False
            return True

        elif self.type == VariableType.INTEGER:
            if not isinstance(value, int):
                return False
            if self.min_value is not None and value < self.min_value:
                return False
            if self.max_value is not None and value > self.max_value:
                return False
            return True

        elif self.type == VariableType.CHOICE:
            return value in self.choices

        elif self.type == VariableType.BOOLEAN:
            return isinstance(value, bool)

        elif self.type == VariableType.POINT:
            if not isinstance(value, (list, tuple)) or len(value) != 3:
                return False
            return all(isinstance(v, (int, float)) for v in value)

        return False

    def sample(self) -> Any:
        """Sample a random valid value for this variable"""
        if self.type == VariableType.FLOAT:
            if self.min_value is not None and self.max_value is not None:
                return random.uniform(self.min_value, self.max_value)
            return self.default_value

        elif self.type == VariableType.INTEGER:
            if self.min_value is not None and self.max_value is not None:
                return random.randint(int(self.min_value), int(self.max_value))
            return self.default_value

        elif self.type == VariableType.CHOICE:
            return random.choice(self.choices) if self.choices else self.default_value

        elif self.type == VariableType.BOOLEAN:
            return random.choice([True, False])

        elif self.type == VariableType.POINT:
            return self.default_value

        return self.default_value

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization"""
        return {
            "name": self.name,
            "type": self.type.value,
            "default_value": self.default_value,
            "min_value": self.min_value,
            "max_value": self.max_value,
            "choices": self.choices,
            "description": self.description
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'ParametricVariable':
        """Create from dictionary"""
        var_type = VariableType(data["type"])
        return cls(
            name=data["name"],
            var_type=var_type,
            default_value=data.get("default_value"),
            min_value=data.get("min_value"),
            max_value=data.get("max_value"),
            choices=data.get("choices", []),
            description=data.get("description", "")
        )


class VariableRelationship:
    """
    Defines a relationship between variables.

    For example:
    - floor_area = length * width
    - volume = floor_area * height
    - total_height = floor_height * floor_count
    """

    def __init__(
        self,
        name: str,
        target_variable: str,
        expression: str,
        description: str = ""
    ):
        """
        Args:
            name: Relationship name
            target_variable: The variable this relationship calculates
            expression: Python expression (e.g., "length * width")
            description: Human-readable description
        """
        self.name = name
        self.target_variable = target_variable
        self.expression = expression
        self.description = description

    def evaluate(self, variables: Dict[str, Any]) -> Any:
        """
        Evaluate the relationship given current variable values.

        Args:
            variables: Dictionary of variable name -> value

        Returns:
            Calculated value for target variable
        """
        try:
            # Create a safe evaluation context
            context = {
                'abs': abs,
                'min': min,
                'max': max,
                'round': round,
                'pow': pow,
                **variables
            }
            return eval(self.expression, {"__builtins__": {}}, context)
        except Exception as e:
            raise ValueError(f"Failed to evaluate relationship '{self.name}': {e}")

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization"""
        return {
            "name": self.name,
            "target_variable": self.target_variable,
            "expression": self.expression,
            "description": self.description
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'VariableRelationship':
        """Create from dictionary"""
        return cls(
            name=data["name"],
            target_variable=data["target_variable"],
            expression=data["expression"],
            description=data.get("description", "")
        )


class ParametricModel:
    """
    Manages a collection of parametric variables and relationships.

    This defines the "design space" - all possible combinations of
    variable values that define valid designs.

    Usage:
        model = ParametricModel("Office Tower")

        # Add variables
        model.add_variable(ParametricVariable(
            "height", VariableType.FLOAT, 100, 50, 200,
            description="Building height in feet"
        ))

        # Add relationships
        model.add_relationship(VariableRelationship(
            "floor_area_calc",
            "floor_area",
            "length * width"
        ))

        # Generate design instances
        design1 = model.generate_design()  # Random
        design2 = model.generate_design({"height": 150})  # With fixed values
    """

    def __init__(self, name: str, description: str = ""):
        """
        Args:
            name: Model name
            description: Model description
        """
        self.name = name
        self.description = description
        self.variables: Dict[str, ParametricVariable] = {}
        self.relationships: List[VariableRelationship] = []

    def add_variable(self, variable: ParametricVariable) -> None:
        """Add a variable to the model"""
        self.variables[variable.name] = variable

    def add_variables(self, variables: List[ParametricVariable]) -> None:
        """Add multiple variables at once"""
        for var in variables:
            self.add_variable(var)

    def add_relationship(self, relationship: VariableRelationship) -> None:
        """Add a relationship between variables"""
        self.relationships.append(relationship)

    def get_variable(self, name: str) -> Optional[ParametricVariable]:
        """Get a variable by name"""
        return self.variables.get(name)

    def has_variable(self, name: str) -> bool:
        """Check if model has a variable"""
        return name in self.variables

    def generate_design(
        self,
        fixed_values: Dict[str, Any] = None,
        random_seed: int = None
    ) -> Dict[str, Any]:
        """
        Generate a single design instance.

        Args:
            fixed_values: Variables to fix to specific values
            random_seed: Optional seed for reproducibility

        Returns:
            Dictionary of variable name -> value
        """
        if random_seed is not None:
            random.seed(random_seed)

        fixed_values = fixed_values or {}

        # Start with defaults or fixed values
        design = {}
        for var_name, var in self.variables.items():
            if var_name in fixed_values:
                design[var_name] = fixed_values[var_name]
            else:
                design[var_name] = var.sample()

        # Apply relationships
        for rel in self.relationships:
            if rel.target_variable in self.variables:
                try:
                    design[rel.target_variable] = rel.evaluate(design)
                except Exception:
                    pass  # Skip failed relationships

        return design

    def generate_designs(
        self,
        count: int,
        fixed_values: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate multiple design instances.

        Args:
            count: Number of designs to generate
            fixed_values: Variables to fix for all designs

        Returns:
            List of design dictionaries
        """
        return [self.generate_design(fixed_values) for _ in range(count)]

    def validate_design(self, design: Dict[str, Any]) -> tuple[bool, List[str]]:
        """
        Validate a design against variable constraints.

        Args:
            design: Design dictionary to validate

        Returns:
            (is_valid, list_of_errors)
        """
        errors = []

        for var_name, var in self.variables.items():
            if var_name not in design:
                errors.append(f"Missing variable: {var_name}")
                continue

            value = design[var_name]
            if not var.validate(value):
                errors.append(f"Invalid value for {var_name}: {value}")

        return (len(errors) == 0, errors)

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization"""
        return {
            "name": self.name,
            "description": self.description,
            "variables": {k: v.to_dict() for k, v in self.variables.items()},
            "relationships": [r.to_dict() for r in self.relationships]
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'ParametricModel':
        """Create from dictionary"""
        model = cls(data["name"], data.get("description", ""))

        # Load variables
        for var_data in data.get("variables", {}).values():
            model.add_variable(ParametricVariable.from_dict(var_data))

        # Load relationships
        for rel_data in data.get("relationships", []):
            model.add_relationship(VariableRelationship.from_dict(rel_data))

        return model

    def __repr__(self) -> str:
        return f"ParametricModel(name='{self.name}', variables={len(self.variables)}, relationships={len(self.relationships)})"
