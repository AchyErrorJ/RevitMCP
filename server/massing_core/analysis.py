"""
Mass Geometry Analysis

Provides analysis tools for building mass geometry, including:
- Basic metrics (volume, area, dimensions)
- Floor area breakdown
- Solar access analysis
- Facade analysis by orientation

Usage:
    geometry = MassGeometry(design)
    print(geometry.volume)
    print(geometry.floor_area)

    analyzer = MassAnalyzer()
    metrics = analyzer.analyze(design)
"""

from typing import List, Dict, Any, Tuple, Optional
from enum import Enum
import math


class FacadeOrientation(Enum):
    """Cardinal directions for facade analysis"""
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"
    NORTHEAST = "northeast"
    NORTHWEST = "northwest"
    SOUTHEAST = "southeast"
    SOUTHWEST = "southwest"


class MassGeometry:
    """
    Represents the geometry of a building mass.

    Calculates and stores geometric properties from design parameters.
    """

    def __init__(self, design: Dict[str, Any]):
        """
        Args:
            design: Design dictionary with mass parameters
        """
        self.design = design
        self._calculate_geometry()

    def _calculate_geometry(self) -> None:
        """Calculate geometric properties from design parameters"""
        # Extract basic dimensions
        self.length = self.design.get('length', 0.0)
        self.width = self.design.get('width', 0.0)
        self.height = self.design.get('height', 0.0)
        self.floor_count = self.design.get('floor_count', 1)
        self.floor_height = self.design.get('floor_height', self.height / self.floor_count if self.floor_count > 0 else 0)

        # Calculate areas and volume
        self.footprint_area = self.length * self.width
        self.floor_area = self.footprint_area * self.floor_count
        self.volume = self.footprint_area * self.height

        # Perimeter
        self.perimeter = 2 * (self.length + self.width)

        # Facade areas by orientation (simplified - assumes rectangular mass)
        self.facades = {
            FacadeOrientation.NORTH: self.length * self.height,
            FacadeOrientation.SOUTH: self.length * self.height,
            FacadeOrientation.EAST: self.width * self.height,
            FacadeOrientation.WEST: self.width * self.height,
        }

        # Total facade area
        self.total_facade_area = sum(self.facades.values())

        # Aspect ratio
        self.aspect_ratio = self.length / self.width if self.width > 0 else float('inf')

        # Floor plate efficiency (typical core is 20-30% of floor area)
        core_ratio = self.design.get('core_ratio', 0.25)
        self.net_floor_area = self.floor_area * (1 - core_ratio)
        self.gross_floor_area = self.floor_area

        # Buildable area (for zoning calculations)
        self.buildable_area = self.footprint_area

    def get_dimensions(self) -> Dict[str, float]:
        """Get all dimensions"""
        return {
            "length": self.length,
            "width": self.width,
            "height": self.height,
            "floor_count": self.floor_count,
            "floor_height": self.floor_height
        }

    def get_areas(self) -> Dict[str, float]:
        """Get all area metrics"""
        return {
            "footprint_area": self.footprint_area,
            "floor_area": self.floor_area,
            "net_floor_area": self.net_floor_area,
            "gross_floor_area": self.gross_floor_area,
            "total_facade_area": self.total_facade_area,
            "buildable_area": self.buildable_area
        }

    def get_facade_areas(self) -> Dict[str, float]:
        """Get facade areas by orientation"""
        return {
            orientation.value: area
            for orientation, area in self.facades.items()
        }

    def get_summary(self) -> Dict[str, Any]:
        """Get complete summary of geometry"""
        return {
            "dimensions": self.get_dimensions(),
            "areas": self.get_areas(),
            "facades": self.get_facade_areas(),
            "volume": self.volume,
            "perimeter": self.perimeter,
            "aspect_ratio": self.aspect_ratio
        }


class MassAnalyzer:
    """
    Analyzes mass designs for performance metrics.

    Usage:
        analyzer = MassAnalyzer()
        metrics = analyzer.analyze(design)
        print(metrics["volume"])
        print(metrics["floor_area_ratio"])
    """

    def analyze(self, design: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform comprehensive analysis of a mass design.

        Args:
            design: Design dictionary

        Returns:
            Dictionary with all calculated metrics
        """
        geometry = MassGeometry(design)

        return {
            # Basic metrics
            "volume": geometry.volume,
            "footprint_area": geometry.footprint_area,
            "floor_area": geometry.floor_area,
            "net_floor_area": geometry.net_floor_area,
            "gross_floor_area": geometry.gross_floor_area,
            "total_facade_area": geometry.total_facade_area,

            # Ratios and efficiencies
            "floor_area_ratio": geometry.floor_area / geometry.footprint_area if geometry.footprint_area > 0 else 0,
            "aspect_ratio": geometry.aspect_ratio,
            "slenderness_ratio": geometry.height / max(geometry.length, geometry.width) if max(geometry.length, geometry.width) > 0 else 0,
            "surface_to_volume_ratio": geometry.total_facade_area / geometry.volume if geometry.volume > 0 else 0,

            # Dimensions
            "height": geometry.height,
            "length": geometry.length,
            "width": geometry.width,
            "floor_count": geometry.floor_count,
            "floor_height": geometry.floor_height,

            # Facade breakdown
            "facades": geometry.get_facade_areas(),
        }

    def compare_designs(
        self,
        designs: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Analyze and compare multiple designs.

        Args:
            designs: List of design dictionaries

        Returns:
            List of analysis results with comparison metrics
        """
        results = []

        for i, design in enumerate(designs):
            metrics = self.analyze(design)
            metrics["design_index"] = i
            results.append(metrics)

        # Calculate statistics
        if results:
            # Add percentile rankings
            for metric_name in ["volume", "floor_area", "height"]:
                values = [r.get(metric_name, 0) for r in results]
                for result in results:
                    value = result.get(metric_name, 0)
                    percentile = sum(1 for v in values if v < value) / len(values) * 100 if values else 0
                    result[f"{metric_name}_percentile"] = percentile

        return results

    def find_extremes(
        self,
        designs: List[Dict[str, Any]],
        metric: str
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Find designs with minimum and maximum values for a metric.

        Args:
            designs: List of designs
            metric: Metric name (e.g., "volume", "floor_area")

        Returns:
            (min_design, max_design) tuple
        """
        analyzed = [(d, self.analyze(d)) for d in designs]

        min_design = min(analyzed, key=lambda x: x[1].get(metric, float('inf')))[0]
        max_design = max(analyzed, key=lambda x: x[1].get(metric, -float('inf')))[0]

        return min_design, max_design


class FloorAreaAnalyzer:
    """
    Detailed floor area analysis and breakdown.

    Usage:
        analyzer = FloorAreaAnalyzer()
        breakdown = analyzer.breakdown(design)
        print(breakdown["office_area"])
        print(breakdown["core_area"])
    """

    def breakdown(self, design: Dict[str, Any]) -> Dict[str, float]:
        """
        Calculate floor area breakdown by use.

        Args:
            design: Design dictionary

        Returns:
            Dictionary with area breakdown
        """
        geometry = MassGeometry(design)
        gross_area = geometry.gross_floor_area

        # Get area ratios (or use defaults)
        core_ratio = design.get('core_ratio', 0.25)
        circulation_ratio = design.get('circulation_ratio', 0.15)

        # Calculate areas
        core_area = gross_area * core_ratio
        circulation_area = gross_area * circulation_ratio
        net_area = gross_area - core_area - circulation_area

        return {
            "gross_floor_area": gross_area,
            "net_floor_area": net_area,
            "core_area": core_area,
            "circulation_area": circulation_area,
            "usable_area": net_area,
            "efficiency": net_area / gross_area if gross_area > 0 else 0
        }

    def calculate_far(
        self,
        design: Dict[str, Any],
        site_area: float
    ) -> Dict[str, float]:
        """
        Calculate Floor Area Ratio (FAR).

        Args:
            design: Design dictionary
            site_area: Site area in square feet

        Returns:
            FAR metrics
        """
        geometry = MassGeometry(design)

        far = geometry.floor_area / site_area if site_area > 0 else 0

        return {
            "far": far,
            "floor_area": geometry.floor_area,
            "site_area": site_area,
            "remaining_far_capacity": max(0, design.get('max_far', 10) - far)
        }


class SolarAnalyzer:
    """
    Solar access and solar envelope analysis.

    Simplified solar calculations - for detailed analysis,
    integrate with Revit's solar analysis tools.

    Usage:
        analyzer = SolarAnalyzer()
        solar_access = analyzer.calculate_solar_access(design, latitude=40.7)
    """

    def calculate_solar_access(
        self,
        design: Dict[str, Any],
        latitude: float = 40.7,
        orientation: float = 0.0
    ) -> Dict[str, Any]:
        """
        Calculate basic solar access metrics.

        Args:
            design: Design dictionary
            latitude: Site latitude (degrees)
            orientation: Building orientation (degrees from north)

        Returns:
            Solar access metrics
        """
        geometry = MassGeometry(design)

        # Simplified solar potential calculation
        # In reality, this would use sun path diagrams or radiosity

        # Calculate south-facing facade area (in northern hemisphere, south is best)
        south_facing_area = geometry.facades.get(FacadeOrientation.SOUTH, 0)
        total_facade = geometry.total_facade_area

        # Solar access score (0-1)
        solar_orientation_ratio = south_facing_area / total_facade if total_facade > 0 else 0

        # Aspect ratio affects solar access (taller = more shading potential)
        height_factor = min(1.0, geometry.height / 200.0)

        # Combined solar score
        solar_score = solar_orientation_ratio * (1 - height_factor * 0.3)

        return {
            "solar_access_score": solar_score,
            "south_facing_area": south_facing_area,
            "total_facade_area": total_facade,
            "solar_orientation_ratio": solar_orientation_ratio,
            "estimated_solar_potential": solar_score * total_facade_area  # Approximate
        }

    def calculate_solar_envelope(
        self,
        design: Dict[str, Any],
        site_boundary: List[Tuple[float, float]],
        latitude: float = 40.7
    ) -> Dict[str, Any]:
        """
        Calculate solar envelope constraints.

        The solar envelope defines the maximum buildable volume
        that won't cast shadows on adjacent properties during
        critical hours.

        Args:
            design: Design dictionary
            site_boundary: Site boundary polygon [(x, y), ...]
            latitude: Site latitude

        Returns:
            Solar envelope constraints
        """
        # Simplified solar envelope calculation
        # In reality, this would use solar envelope algorithms

        geometry = MassGeometry(design)

        # Solar envelope height limit (simplified)
        # Based on distance to north property line
        if site_boundary:
            # Calculate approximate north distance
            min_y = min(y for x, y in site_boundary)
            max_y = max(y for x, y in site_boundary)
            north_distance = abs(max_y - min_y)

            # Solar envelope slope (typically 45-60 degrees)
            envelope_slope = 1.0  # 45 degrees
            max_height = north_distance * envelope_slope
        else:
            max_height = 200.0  # Default

        within_envelope = geometry.height <= max_height

        return {
            "max_height": max_height,
            "current_height": geometry.height,
            "within_envelope": within_envelope,
            "height_violation": max(0, geometry.height - max_height)
        }


class FacadeAnalyzer:
    """
    Facade analysis by orientation.

    Usage:
        analyzer = FacadeAnalyzer()
        analysis = analyzer.analyze_facades(design)
        print(analysis["orientation_breakdown"])
    """

    def analyze_facades(
        self,
        design: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Analyze facades by orientation.

        Args:
            design: Design dictionary

        Returns:
            Facade analysis results
        """
        geometry = MassGeometry(design)

        # Facade breakdown
        facade_breakdown = {}
        for orientation, area in geometry.facades.items():
            facade_breakdown[orientation.value] = {
                "area": area,
                "percentage": area / geometry.total_facade_area * 100 if geometry.total_facade_area > 0 else 0
            }

        # Glazing potential (simplified)
        typical_wwr = 0.4  # 40% window-to-wall ratio
        glazing_area = geometry.total_facade_area * typical_wwr

        return {
            "total_facade_area": geometry.total_facade_area,
            "orientation_breakdown": facade_breakdown,
            "glazing_area": glazing_area,
            "estimated_wwr": typical_wwr,
            "predominant_orientation": self._get_predominant_orientation(geometry)
        }

    def _get_predominant_orientation(self, geometry: MassGeometry) -> str:
        """Get the orientation with the largest facade"""
        if geometry.length >= geometry.width:
            return FacadeOrientation.NORTH.value  # Longest facades face north/south
        else:
            return FacadeOrientation.EAST.value  # Longest facades face east/west

    def calculate_glazing_requirements(
        self,
        design: Dict[str, Any],
        target_wwr: float = 0.4
    ) -> Dict[str, float]:
        """
        Calculate glazing area requirements.

        Args:
            design: Design dictionary
            target_wwr: Target window-to-wall ratio

        Returns:
            Glazing requirements
        """
        geometry = MassGeometry(design)

        glazing_area = geometry.total_facade_area * target_wwr

        return {
            "target_wwr": target_wwr,
            "total_facade_area": geometry.total_facade_area,
            "glazing_area": glazing_area,
            "opaque_area": geometry.total_facade_area - glazing_area
        }
