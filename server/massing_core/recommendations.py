"""
Design Recommendation System for Generative Massing

Provides intelligent slot filling and design recommendations based on:
- Building type best practices
- Zoning constraints
- Design efficiency metrics
- Industry standards

Usage:
    from massing_core.recommendations import (
        SlotFiller, DesignContext, auto_complete_design
    )

    filler = SlotFiller()
    context = DesignContext(
        building_type="office",
        site_area=50000,
        zoning_far=10.0
    )

    recommendations = filler.recommend_values(model, partial_design, context)
"""

from typing import Dict, Any, List, Optional, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
import math
import copy


class BuildingType(Enum):
    """Standard building types with typical parameters"""
    OFFICE = "office"
    RESIDENTIAL = "residential"
    HOTEL = "hotel"
    RETAIL = "retail"
    LAB_RESEARCH = "lab_research"
    EDUCATIONAL = "educational"
    HEALTHCARE = "healthcare"
    MIXED_USE = "mixed_use"


@dataclass
class DesignContext:
    """
    Contextual information for design recommendations.

    Attributes:
        building_type: Type of building
        site_area: Site area in square feet
        zoning_far: Maximum Floor Area Ratio from zoning
        height_limit: Maximum building height in feet
        setback_front: Front setback requirement
        setback_side: Side setback requirement
        setback_back: Rear setback requirement
        climate_zone: ASHRAE climate zone
        target_occupancy: Target number of occupants
        target_parking: Required parking spaces
        sustainability_target: Sustainability goal (LEED, Passive House, etc.)
        budget_level: Budget constraint (low/medium/high)
        design_aspirations: Qualitative design goals
    """
    building_type: BuildingType = BuildingType.OFFICE
    site_area: float = 0.0
    zoning_far: float = 0.0
    height_limit: float = 0.0
    setback_front: float = 0.0
    setback_side: float = 0.0
    setback_back: float = 0.0
    climate_zone: str = "5A"
    target_occupancy: int = 0
    target_parking: int = 0
    sustainability_target: str = ""
    budget_level: str = "medium"
    design_aspirations: List[str] = field(default_factory=list)

    def get_max_buildable_area(self) -> float:
        """Calculate maximum buildable floor area from zoning"""
        return self.site_area * self.zoning_far

    def get_max_footprint(self) -> float:
        """Calculate maximum building footprint (simplified)"""
        if self.site_area > 0 and all([self.setback_front, self.setback_side, self.setback_back]):
            width = math.sqrt(self.site_area) - self.setback_side * 2
            depth = math.sqrt(self.site_area) - (self.setback_front + self.setback_back)
            return max(0, width * depth)
        return 0.0


class SlotFillerRule:
    """
    A rule for recommending design values.

    Rules consist of:
    - Condition: When to apply this rule
    - Recommendation: What value to recommend
    - Confidence: How confident in this recommendation (0-1)
    """

    def __init__(
        self,
        name: str,
        condition: Callable[[Dict[str, Any], DesignContext], bool],
        recommendation: Callable[[Dict[str, Any], DesignContext], Any],
        confidence: float = 1.0,
        description: str = ""
    ):
        self.name = name
        self.condition = condition
        self.recommendation = recommendation
        self.confidence = confidence
        self.description = description


class SlotFiller:
    """
    Intelligent design slot filler.

    Recommends values for undefined design parameters based on
    context, constraints, and best practices.
    """

    # Typical floor-to-floor heights by building type (feet)
    TYPICAL_FLOOR_HEIGHTS = {
        BuildingType.OFFICE: 14.0,
        BuildingType.RESIDENTIAL: 10.0,
        BuildingType.HOTEL: 11.0,
        BuildingType.RETAIL: 18.0,
        BuildingType.LAB_RESEARCH: 15.0,
        BuildingType.EDUCATIONAL: 14.0,
        BuildingType.HEALTHCARE: 16.0,
    }

    # Typical core ratios by building type
    TYPICAL_CORE_RATIOS = {
        BuildingType.OFFICE: 0.25,
        BuildingType.RESIDENTIAL: 0.15,
        BuildingType.HOTEL: 0.20,
        BuildingType.RETAIL: 0.05,
        BuildingType.LAB_RESEARCH: 0.25,
        BuildingType.EDUCATIONAL: 0.20,
        BuildingType.HEALTHCARE: 0.30,
    }

    # Typical area per person (sq ft)
    AREA_PER_PERSON = {
        BuildingType.OFFICE: 150,
        BuildingType.RESIDENTIAL: 900,  # per unit
        BuildingType.HOTEL: 350,  # per room
        BuildingType.RETAIL: 50,
        BuildingType.EDUCATIONAL: 100,
        BuildingType.LAB_RESEARCH: 200,
    }

    def __init__(self):
        """Initialize the slot filler with default rules"""
        self.rules: List[SlotFillerRule] = []
        self._register_default_rules()

    def _register_default_rules(self) -> None:
        """Register default slot filling rules"""

        # FLOOR HEIGHT RULES
        self.rules.append(SlotFillerRule(
            name="office_floor_height",
            condition=lambda vals, ctx: ctx.building_type == BuildingType.OFFICE,
            recommendation=lambda vals, ctx: self.TYPICAL_FLOOR_HEIGHTS[BuildingType.OFFICE],
            confidence=0.9,
            description="Typical office floor-to-floor height"
        ))

        self.rules.append(SlotFillerRule(
            name="residential_floor_height",
            condition=lambda vals, ctx: ctx.building_type == BuildingType.RESIDENTIAL,
            recommendation=lambda vals, ctx: self.TYPICAL_FLOOR_HEIGHTS[BuildingType.RESIDENTIAL],
            confidence=0.9,
            description="Typical residential floor-to-floor height"
        ))

        self.rules.append(SlotFillerRule(
            name="lab_floor_height",
            condition=lambda vals, ctx: ctx.building_type == BuildingType.LAB_RESEARCH,
            recommendation=lambda vals, ctx: self.TYPICAL_FLOOR_HEIGHTS[BuildingType.LAB_RESEARCH],
            confidence=0.9,
            description="Typical lab floor-to-floor height"
        ))

        # HEIGHT FROM FLOOR COUNT
        self.rules.append(SlotFillerRule(
            name="height_from_floor_count",
            condition=lambda vals, ctx: "floor_count" in vals and "floor_height" not in vals,
            recommendation=lambda vals, ctx: self._calc_height_from_floors(vals, ctx),
            confidence=0.8,
            description="Calculate height from floor count and building type"
        ))

        # FLOOR COUNT FROM HEIGHT
        self.rules.append(SlotFillerRule(
            name="floor_count_from_height",
            condition=lambda vals, ctx: "height" in vals and "floor_count" not in vals,
            recommendation=lambda vals, ctx: self._calc_floors_from_height(vals, ctx),
            confidence=0.8,
            description="Calculate floor count from height and building type"
        ))

        # CORE RATIO RULES
        self.rules.append(SlotFillerRule(
            name="office_core_ratio",
            condition=lambda vals, ctx: ctx.building_type == BuildingType.OFFICE,
            recommendation=lambda vals, ctx: self._get_core_ratio(ctx, BuildingType.OFFICE),
            confidence=0.85,
            description="Office core ratio based on best practices"
        ))

        self.rules.append(SlotFillerRule(
            name="residential_core_ratio",
            condition=lambda vals, ctx: ctx.building_type == BuildingType.RESIDENTIAL,
            recommendation=lambda vals, ctx: self._get_core_ratio(ctx, BuildingType.RESIDENTIAL),
            confidence=0.9,
            description="Typical residential core ratio"
        ))

        # FOOTPRINT FROM SITE AREA
        self.rules.append(SlotFillerRule(
            name="footprint_from_site",
            condition=lambda vals, ctx: ctx.site_area > 0 and ctx.get_max_footprint() > 0,
            recommendation=lambda vals, ctx: ctx.get_max_footprint() * 0.7,
            confidence=0.7,
            description="Conservative footprint based on setbacks"
        ))

        # MAXIMIZE FAR
        self.rules.append(SlotFillerRule(
            name="maximize_far",
            condition=lambda vals, ctx: ctx.zoning_far > 0 and ctx.site_area > 0,
            recommendation=lambda vals, ctx: ctx.site_area * ctx.zoning_far * 0.95,
            confidence=0.75,
            description="Target 95% of maximum FAR"
        ))

        # ASPECT RATIO RULES
        self.rules.append(SlotFillerRule(
            name="efficient_aspect_ratio",
            condition=lambda vals, ctx: "length" in vals and "width" not in vals,
            recommendation=lambda vals, ctx: vals["length"] / 1.5,
            confidence=0.6,
            description="Efficient 1.5:1 aspect ratio"
        ))

        # AREA FROM OCCUPANCY
        for btype in [BuildingType.OFFICE, BuildingType.RESIDENTIAL, BuildingType.RETAIL]:
            description_str = "Calculate area from occupancy for " + btype.value
            self.rules.append(SlotFillerRule(
                name=f"{btype.value}_area_from_occupancy",
                condition=lambda vals, ctx, bt=btype: ctx.building_type == bt and ctx.target_occupancy > 0,
                recommendation=lambda vals, ctx, bt=btype: ctx.target_occupancy * self.AREA_PER_PERSON[bt],
                confidence=0.8,
                description=description_str
            ))

    def _calc_height_from_floors(self, values: Dict[str, Any], context: DesignContext) -> float:
        """Calculate height from floor count"""
        floor_count = values["floor_count"]
        floor_height = self.TYPICAL_FLOOR_HEIGHTS.get(context.building_type, 12.0)
        return floor_count * floor_height

    def _calc_floors_from_height(self, values: Dict[str, Any], context: DesignContext) -> int:
        """Calculate floor count from height"""
        height = values["height"]
        floor_height = self.TYPICAL_FLOOR_HEIGHTS.get(context.building_type, 12.0)
        return max(1, int(round(height / floor_height)))

    def _get_core_ratio(self, context: DesignContext, building_type: BuildingType) -> float:
        """Get appropriate core ratio for building type"""
        return self.TYPICAL_CORE_RATIOS.get(building_type, 0.20)

    def recommend_values(
        self,
        model,
        known_values: Dict[str, Any],
        context: DesignContext
    ) -> Dict[str, Tuple[Any, float]]:
        """
        Generate recommendations for undefined variable values.

        Args:
            model: ParametricModel defining variables
            known_values: Variables already defined
            context: Design context

        Returns:
            Dictionary of variable_name -> (recommended_value, confidence)
        """
        recommendations = {}

        # Find undefined variables
        undefined_vars = [
            name for name in model.variables.keys()
            if name not in known_values
        ]

        # Apply rules
        for var_name in undefined_vars:
            for rule in self.rules:
                if rule.condition(known_values, context):
                    try:
                        value = rule.recommendation(known_values, context)
                        # Only add if we don't have a recommendation yet
                        # or this rule is more confident
                        if var_name not in recommendations or rule.confidence > recommendations[var_name][1]:
                            recommendations[var_name] = (value, rule.confidence)
                    except Exception:
                        pass  # Rule didn't apply

        # Fill remaining with defaults from model
        for var_name in undefined_vars:
            if var_name not in recommendations:
                var = model.get_variable(var_name)
                if var:
                    recommendations[var_name] = (var.default_value, 0.5)

        return recommendations

    def complete_design(
        self,
        model,
        partial_values: Dict[str, Any],
        context: DesignContext,
        auto_accept_threshold: float = 0.8
    ) -> Dict[str, Any]:
        """
        Complete a partial design by filling missing slots.

        Args:
            model: ParametricModel
            partial_values: Partially-specified design
            context: Design context
            auto_accept_threshold: Minimum confidence to auto-accept recommendation

        Returns:
            Complete design dictionary
        """
        recommendations = self.recommend_values(model, partial_values, context)

        complete = copy.deepcopy(partial_values)

        for var_name, (value, confidence) in recommendations.items():
            if var_name not in complete:
                complete[var_name] = value

        return complete

    def suggest_improvements(
        self,
        design: Dict[str, Any],
        context: DesignContext
    ) -> List[Dict[str, Any]]:
        """
        Suggest improvements to an existing design.

        Args:
            design: Current design
            context: Design context

        Returns:
            List of suggested improvements with reasoning
        """
        suggestions = []

        # Check against constraints
        if context.height_limit > 0:
            height = design.get("height", 0)
            if height > context.height_limit:
                suggestions.append({
                    "issue": "height_exceeds_limit",
                    "current": height,
                    "recommended": context.height_limit * 0.95,
                    "reasoning": f"Height exceeds zoning limit of {context.height_limit}'",
                    "confidence": 1.0
                })

        # Check FAR utilization
        if context.zoning_far > 0 and context.site_area > 0:
            floor_area = design.get("floor_area",
                design.get("length", 0) * design.get("width", 0) * design.get("floor_count", 1))
            current_far = floor_area / context.site_area

            if current_far < context.zoning_far * 0.7:
                target_far = context.zoning_far * 0.95
                target_area = target_far * context.site_area

                suggestions.append({
                    "issue": "underutilized_far",
                    "current_far": current_far,
                    "target_far": target_far,
                    "additional_area": target_area - floor_area,
                    "reasoning": f"Design uses only {current_far:.2f} FAR, could utilize up to {target_far:.2f}",
                    "confidence": 0.8
                })

        # Check efficiency
        if "core_ratio" in design:
            core_ratio = design["core_ratio"]
            if context.building_type == BuildingType.OFFICE and core_ratio > 0.30:
                suggestions.append({
                    "issue": "inefficient_core",
                    "current": core_ratio,
                    "recommended": 0.25,
                    "reasoning": "Core ratio is high (>30%), reducing rentable area",
                    "confidence": 0.7
                })

        return suggestions


# Convenience functions for common workflows

def auto_complete_design(
    model,
    partial_design: Dict[str, Any],
    building_type: str = "office",
    site_area: float = 0,
    zoning_far: float = 0,
    height_limit: float = 0
) -> Dict[str, Any]:
    """
    Quick auto-complete for a design.

    Usage:
        complete = auto_complete_design(
            model=office_model,
            partial_design={"floor_count": 30},
            building_type="office",
            site_area=50000,
            zoning_far=10.0
        )
    """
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

    filler = SlotFiller()
    return filler.complete_design(model, partial_design, context)


def analyze_design_feasibility(
    design: Dict[str, Any],
    building_type: str = "office",
    site_area: float = 0,
    zoning_far: float = 0,
    height_limit: float = 0
) -> Dict[str, Any]:
    """
    Analyze a design's feasibility against constraints.

    Returns feasibility score and issues.
    """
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

    filler = SlotFiller()
    suggestions = filler.suggest_improvements(design, context)

    # Calculate feasibility score
    critical_issues = [s for s in suggestions if s.get("confidence", 0) >= 0.9]
    minor_issues = [s for s in suggestions if s.get("confidence", 0) < 0.9]

    score = 1.0 - (len(critical_issues) * 0.3 + len(minor_issues) * 0.1)
    score = max(0, score)

    return {
        "feasibility_score": score,
        "is_feasible": score >= 0.7,
        "critical_issues": critical_issues,
        "minor_issues": minor_issues,
        "all_suggestions": suggestions
    }


def get_building_recommendations(building_type: str) -> Dict[str, Any]:
    """
    Get typical design parameters for a building type.

    Returns typical ranges and values for key parameters.
    """
    try:
        btype = BuildingType(building_type)
    except ValueError:
        btype = BuildingType.OFFICE

    return {
        "floor_height": {
            "typical": SlotFiller.TYPICAL_FLOOR_HEIGHTS.get(btype, 12.0),
            "range": (SlotFiller.TYPICAL_FLOOR_HEIGHTS.get(btype, 12.0) - 2,
                      SlotFiller.TYPICAL_FLOOR_HEIGHTS.get(btype, 12.0) + 2)
        },
        "core_ratio": {
            "typical": SlotFiller.TYPICAL_CORE_RATIOS.get(btype, 0.20),
            "range": (SlotFiller.TYPICAL_CORE_RATIOS.get(btype, 0.20) - 0.05,
                      SlotFiller.TYPICAL_CORE_RATIOS.get(btype, 0.20) + 0.05)
        },
        "area_per_person": SlotFiller.AREA_PER_PERSON.get(btype, 150),
    }
