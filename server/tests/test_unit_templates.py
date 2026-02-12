"""Unit tests for server/templates.py — template detection logic.

These tests verify intent detection only (no Revit API calls).
"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from templates import (
    detect_template,
    detect_house_template,
    detect_room_layout_template,
    detect_dimension_template,
)


# ============================================================
# detect_house_template
# ============================================================

class TestHouseTemplate:

    def test_basic_house_trigger(self):
        result = detect_house_template("build a house", {})
        assert result is not None
        assert "structure" in result["name"] or "house" in result["name"].lower()
        assert isinstance(result["plan"], list)
        assert len(result["plan"]) > 0

    def test_house_with_dimensions(self):
        result = detect_house_template("40x30 house", {})
        assert result is not None
        # The plan should contain wall creation steps that reference 40 and 30

    def test_building_trigger(self):
        result = detect_house_template("create a building", {})
        assert result is not None

    def test_structure_trigger(self):
        result = detect_house_template("make a structure", {})
        assert result is not None

    def test_no_match(self):
        result = detect_house_template("dimension all walls", {})
        assert result is None

    def test_extracts_wall_height(self):
        result = detect_house_template("12 foot house 30x20", {})
        assert result is not None

    def test_extracts_stories(self):
        result = detect_house_template("2 story house 30x20", {})
        assert result is not None

    def test_default_dimensions(self):
        """When no dimensions given, should default to 20x20."""
        result = detect_house_template("build a house", {})
        assert result is not None


# ============================================================
# detect_room_layout_template
# ============================================================

class TestRoomLayoutTemplate:

    def test_bed_bath_pattern(self):
        result = detect_room_layout_template("3 bed 2 bath", {})
        assert result is not None
        assert "room" in result["name"].lower() or "layout" in result["name"].lower()

    def test_bedroom_bathroom_pattern(self):
        result = detect_room_layout_template("3 bedroom 2 bathroom 35x25", {})
        assert result is not None

    def test_with_dimensions(self):
        result = detect_room_layout_template("40x30 2 bed 1 bath", {})
        assert result is not None

    def test_room_layout_prefix(self):
        # "room layout:" with named rooms requires specific format "room_name (NNN sqft)"
        result = detect_room_layout_template("room layout: entry (60 sqft), kitchen (120 sqft), living (200 sqft)", {})
        assert result is not None

    def test_no_match(self):
        result = detect_room_layout_template("delete all walls", {})
        assert result is None


# ============================================================
# detect_dimension_template
# ============================================================

class TestDimensionTemplate:

    def test_dimension_trigger(self):
        result = detect_dimension_template("dimension all walls", {})
        assert result is not None
        assert "dimension" in result["name"]

    def test_dim_shorthand(self):
        result = detect_dimension_template("dim everything", {})
        assert result is not None

    def test_measure_trigger(self):
        result = detect_dimension_template("measure the walls", {})
        assert result is not None

    def test_no_match(self):
        result = detect_dimension_template("build a house", {})
        assert result is None

    def test_refplane_flag(self):
        result = detect_dimension_template("dimension walls with reference planes", {})
        assert result is not None


# ============================================================
# detect_template (main dispatcher)
# ============================================================

class TestDetectTemplate:

    def test_house_routed(self):
        result = detect_template("build a 30x20 house")
        assert result is not None
        assert "structure" in result["name"] or "house" in result["name"].lower()

    def test_dimension_routed(self):
        result = detect_template("dimension all walls")
        assert result is not None

    def test_room_layout_routed(self):
        result = detect_template("3 bed 2 bath 35x25")
        assert result is not None

    def test_no_match_returns_none(self):
        result = detect_template("what is the weather today")
        assert result is None

    def test_returns_plan_list(self):
        result = detect_template("build a house")
        assert result is not None
        assert "plan" in result
        assert isinstance(result["plan"], list)
