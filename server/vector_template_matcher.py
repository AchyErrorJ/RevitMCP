"""
Vector-based Template Matcher
=============================
Uses semantic similarity (cosine similarity) to match user queries to templates.

This replaces the brittle keyword trigger system with robust semantic matching.

Example:
    "design me a office" -> office_create (0.87 similarity)
    "make a 40x30 house" -> house_create (0.91 similarity)
    "add dimensions to everything" -> dimension_all (0.82 similarity)
"""

import os
import json
import logging
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class TemplateVector:
    """A template with its pre-computed embedding."""
    id: str
    name: str
    description: str
    category: str
    priority: int
    embedding: np.ndarray
    example_queries: List[str] = field(default_factory=list)

    def get_combined_text(self) -> str:
        """Get text for embedding (description + examples)."""
        parts = [self.description]
        if self.example_queries:
            parts.append(f"Examples: {', '.join(self.example_queries[:5])}")
        return " ".join(parts)


class VectorTemplateMatcher:
    """
    Matches user queries to templates using cosine similarity.

    Uses SentenceTransformer for embeddings and numpy for fast similarity computation.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", threshold: float = None):
        """
        Initialize the matcher.

        Args:
            model_name: HuggingFace model name for embeddings
            threshold: Minimum similarity score (0-1). If None, reads from config.
        """
        self.model_name = model_name
        self.model = None
        self.templates: Dict[str, TemplateVector] = {}
        self._loaded = False
        self._threshold = threshold

    @property
    def threshold(self) -> float:
        """Get the matching threshold, loading from config if not set."""
        if self._threshold is not None:
            return self._threshold

        # Load from config
        try:
            from config import load_config
            config = load_config()
            return config.get("vector_matching", {}).get("threshold", 0.4)
        except:
            return 0.4

    def set_threshold(self, value: float):
        """Set the matching threshold (0.0 to 1.0)."""
        self._threshold = max(0.0, min(1.0, value))

    def _load_model(self):
        """Lazy-load the embedding model."""
        if self.model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self.model = SentenceTransformer(self.model_name)
                logger.info(f"Loaded embedding model: {self.model_name}")
            except ImportError:
                raise RuntimeError(
                    "sentence_transformers not installed. "
                    "Install with: pip install sentence-transformers"
                )

    def register_template(
        self,
        template_id: str,
        name: str,
        description: str,
        category: str,
        priority: int = 50,
        example_queries: List[str] = None
    ):
        """
        Register a template with pre-computed embedding.

        Args:
            template_id: Unique identifier
            name: Display name
            description: What this template does
            category: Category (geometry, export, etc.)
            priority: Default priority (1-100)
            example_queries: Example queries that should match this template
        """
        self._load_model()

        # Create combined text for embedding
        text = f"{name}. {description}"
        if example_queries:
            text += f" Examples: {' '.join(example_queries[:5])}"

        # Compute embedding
        embedding = self.model.encode(text, normalize_embeddings=True)

        self.templates[template_id] = TemplateVector(
            id=template_id,
            name=name,
            description=description,
            category=category,
            priority=priority,
            embedding=embedding,
            example_queries=example_queries or []
        )

        logger.debug(f"Registered template: {template_id}")

    def match(
        self,
        query: str,
        threshold: float = None,
        category_filter: str = None
    ) -> Optional[Dict]:
        """
        Find the best matching template for a query.

        Args:
            query: User's natural language query
            threshold: Minimum similarity score (0-1). If None, uses config/default.
            category_filter: Only match templates in this category

        Returns:
            Dict with template_id, score, and metadata, or None if no match
        """
        if not self.templates:
            return None

        # Use provided threshold, instance threshold, or default
        match_threshold = threshold if threshold is not None else self.threshold

        self._load_model()

        # Encode query
        query_embedding = self.model.encode(query, normalize_embeddings=True)

        # Compute similarities
        best_match = None
        best_score = 0.0

        for template_id, template in self.templates.items():
            # Filter by category if specified
            if category_filter and template.category != category_filter:
                continue

            # Cosine similarity (dot product since normalized)
            score = float(np.dot(query_embedding, template.embedding))

            # Apply priority boost (higher priority = slight boost)
            priority_boost = template.priority / 500.0  # Max 0.2 boost
            adjusted_score = score + priority_boost

            if adjusted_score > best_score:
                best_score = adjusted_score
                best_match = template

        if best_match and best_score >= match_threshold:
            return {
                "template_id": best_match.id,
                "name": best_match.name,
                "description": best_match.description,
                "category": best_match.category,
                "score": best_score,
                "raw_score": best_score - (best_match.priority / 500.0),
                "priority": best_match.priority
            }

        return None

    def match_top_k(
        self,
        query: str,
        k: int = 3,
        threshold: float = None,
        category_filter: str = None
    ) -> List[Dict]:
        """
        Find top-k matching templates.

        Args:
            query: User's natural language query
            k: Number of results to return
            threshold: Minimum similarity score. If None, uses config/default.
            category_filter: Only match templates in this category

        Returns:
            List of match dicts, sorted by score
        """
        if not self.templates:
            return []

        # Use provided threshold or instance default
        match_threshold = threshold if threshold is not None else self.threshold

        self._load_model()

        query_embedding = self.model.encode(query, normalize_embeddings=True)

        results = []
        for template_id, template in self.templates.items():
            if category_filter and template.category != category_filter:
                continue

            score = float(np.dot(query_embedding, template.embedding))
            priority_boost = template.priority / 500.0
            adjusted_score = score + priority_boost

            if adjusted_score >= match_threshold:
                results.append({
                    "template_id": template.id,
                    "name": template.name,
                    "description": template.description,
                    "category": template.category,
                    "score": adjusted_score,
                    "raw_score": score,
                    "priority": template.priority
                })

        # Sort by score and return top k
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:k]

    def save_cache(self, path: str = None):
        """
        Save template embeddings to cache file.

        Args:
            path: Path to cache file (default: data/template_vectors.json)
        """
        if path is None:
            path = "data/template_vectors.json"

        # Create directory if needed
        Path(path).parent.mkdir(parents=True, exist_ok=True)

        data = {}
        for template_id, template in self.templates.items():
            data[template_id] = {
                "id": template.id,
                "name": template.name,
                "description": template.description,
                "category": template.category,
                "priority": template.priority,
                "embedding": template.embedding.tolist(),  # Convert numpy to list
                "example_queries": template.example_queries
            }

        with open(path, 'w') as f:
            json.dump(data, f, indent=2)

        logger.info(f"Saved {len(self.templates)} template vectors to {path}")

    def load_cache(self, path: str = None):
        """
        Load template embeddings from cache file.

        Args:
            path: Path to cache file
        """
        if path is None:
            path = "data/template_vectors.json"

        if not Path(path).exists():
            logger.warning(f"No cache file found at {path}")
            return False

        with open(path) as f:
            data = json.load(f)

        for template_id, template_data in data.items():
            self.templates[template_id] = TemplateVector(
                id=template_data["id"],
                name=template_data["name"],
                description=template_data["description"],
                category=template_data["category"],
                priority=template_data["priority"],
                embedding=np.array(template_data["embedding"]),
                example_queries=template_data.get("example_queries", [])
            )

        logger.info(f"Loaded {len(self.templates)} template vectors from {path}")
        self._loaded = True
        return True


# ============================================================================
# PRE-DEFINED TEMPLATE VECTORS
# ============================================================================

DEFAULT_TEMPLATES = [
    # === GENERATIVE TEMPLATES (Priority: 100) ===
    {
        "id": "house_create",
        "name": "Create House",
        "description": "Generate a complete house with walls, floors, roof, rooms, doors, and windows",
        "category": "geometry",
        "priority": 100,
        "example_queries": [
            "create a house",
            "design me a house",
            "make a 30x40 house",
            "generate a residential building",
            "build a home",
            "new house with 3 bedrooms",
            "create a 2 story house"
        ]
    },
    {
        "id": "office_create",
        "name": "Create Office",
        "description": "Generate a complete office layout with workspace, meeting rooms, and partitions",
        "category": "geometry",
        "priority": 100,
        "example_queries": [
            "create an office",
            "design me a office",
            "make a 50x40 office",
            "generate a commercial space",
            "build an office building",
            "new office layout",
            "create a workspace"
        ]
    },
    {
        "id": "floor_plan_generate",
        "name": "Generate Floor Plan",
        "description": "Generate a complete floor plan with rooms, walls, doors, and dimensions",
        "category": "layout",
        "priority": 100,
        "example_queries": [
            "create a floor plan",
            "generate a layout",
            "design a floor plan",
            "make a 40x30 floor plan",
            "new floor plan with bedrooms",
            "generate room layout"
        ]
    },
    {
        "id": "foundation_create",
        "name": "Create Foundation",
        "description": "Generate a foundation system with footings and stem walls",
        "category": "structural",
        "priority": 80,
        "example_queries": [
            "create a foundation",
            "add footings",
            "build a foundation system",
            "generate foundation walls"
        ]
    },

    # === EXPORT TEMPLATES (Priority: 70) ===
    {
        "id": "export_pdf",
        "name": "Export PDF",
        "description": "Export sheets or views to PDF format",
        "category": "export",
        "priority": 70,
        "example_queries": [
            "export to pdf",
            "save as pdf",
            "pdf export",
            "export sheets as pdf"
        ]
    },
    {
        "id": "export_dwg",
        "name": "Export DWG",
        "description": "Export sheets or views to DWG/DXF format for CAD",
        "category": "export",
        "priority": 70,
        "example_queries": [
            "export to dwg",
            "save as dwg",
            "export to dxf",
            "cad export"
        ]
    },
    {
        "id": "export_ifc",
        "name": "Export IFC",
        "description": "Export model to IFC format for BIM coordination",
        "category": "export",
        "priority": 70,
        "example_queries": [
            "export to ifc",
            "save as ifc",
            "bim export",
            "ifc export"
        ]
    },

    # === DOCUMENTATION TEMPLATES (Priority: 50) ===
    {
        "id": "dimension_all",
        "name": "Add Dimensions",
        "description": "Add dimensions to all elements in the view",
        "category": "annotation",
        "priority": 50,
        "example_queries": [
            "add dimensions",
            "dimension everything",
            "auto dimension",
            "add all dimensions"
        ]
    },
    {
        "id": "tag_all",
        "name": "Tag Elements",
        "description": "Add tags to all elements in the view",
        "category": "annotation",
        "priority": 50,
        "example_queries": [
            "tag all elements",
            "add tags",
            "tag everything"
        ]
    },
    {
        "id": "create_views",
        "name": "Create Views",
        "description": "Create elevations, sections, and 3D views",
        "category": "views",
        "priority": 50,
        "example_queries": [
            "create elevation",
            "make a section",
            "new 3d view",
            "create views"
        ]
    },
    {
        "id": "create_schedule",
        "name": "Create Schedule",
        "description": "Create a schedule for doors, windows, rooms, or materials",
        "category": "documentation",
        "priority": 50,
        "example_queries": [
            "create door schedule",
            "make a window schedule",
            "new room schedule"
        ]
    },
    {
        "id": "create_sheet",
        "name": "Create Sheet",
        "description": "Create a drawing sheet",
        "category": "documentation",
        "priority": 50,
        "example_queries": [
            "create a sheet",
            "new drawing sheet",
            "add a title block"
        ]
    },

    # === DISCOVERY TEMPLATES (Priority: 20) ===
    {
        "id": "status_info",
        "name": "Model Status",
        "description": "Show information about the current Revit model",
        "category": "discovery",
        "priority": 20,
        "example_queries": [
            "what's in the model",
            "model status",
            "list all walls",
            "how many rooms",
            "show model info"
        ]
    },

    # === REFINEMENT TEMPLATES (Priority: 60) ===
    # These are for modifying existing generative designs

    {
        "id": "wall_create",
        "name": "Create Wall",
        "description": "Create a single wall between two points",
        "category": "geometry",
        "priority": 60,
        "example_queries": [
            "create a wall",
            "draw a wall",
            "add a wall",
            "make a wall from 0,0 to 20,0",
            "new wall",
            "place a wall"
        ]
    },
    {
        "id": "door_place",
        "name": "Place Door",
        "description": "Place a door on a wall",
        "category": "geometry",
        "priority": 60,
        "example_queries": [
            "add a door",
            "place a door",
            "insert door",
            "put a door on the wall",
            "new door"
        ]
    },
    {
        "id": "window_place",
        "name": "Place Window",
        "description": "Place a window on a wall",
        "category": "geometry",
        "priority": 60,
        "example_queries": [
            "add a window",
            "place window",
            "insert window",
            "put a window in the wall",
            "new window"
        ]
    },
    {
        "id": "room_create",
        "name": "Create Room",
        "description": "Create a room element at a location",
        "category": "geometry",
        "priority": 60,
        "example_queries": [
            "create a room",
            "add room",
            "place room",
            "new room element",
            "make a room"
        ]
    },
    {
        "id": "floor_create",
        "name": "Create Floor",
        "description": "Create a floor from boundary points",
        "category": "geometry",
        "priority": 60,
        "example_queries": [
            "create a floor",
            "add floor",
            "make a floor",
            "new floor slab",
            "place floor"
        ]
    },
    {
        "id": "roof_create",
        "name": "Create Roof",
        "description": "Create a roof from boundary points",
        "category": "geometry",
        "priority": 60,
        "example_queries": [
            "add a roof",
            "create roof",
            "make a roof",
            "new roof",
            "place roof"
        ]
    },
    {
        "id": "stair_create",
        "name": "Create Stairs",
        "description": "Create stairs between levels",
        "category": "geometry",
        "priority": 60,
        "example_queries": [
            "create stairs",
            "add stairs",
            "make a staircase",
            "new stairs",
            "place stairs"
        ]
    },
    {
        "id": "railing_add",
        "name": "Add Railing",
        "description": "Add a railing to stairs or floors",
        "category": "geometry",
        "priority": 60,
        "example_queries": [
            "add railing",
            "place railing",
            "create railing",
            "new railing",
            "guardrail"
        ]
    },
    {
        "id": "curtain_wall_create",
        "name": "Create Curtain Wall",
        "description": "Create a curtain wall system",
        "category": "geometry",
        "priority": 55,
        "example_queries": [
            "create curtain wall",
            "add curtain wall",
            "curtain wall system",
            "glazed facade",
            "glass wall"
        ]
    },
    {
        "id": "column_place",
        "name": "Place Column",
        "description": "Place a structural column",
        "category": "structural",
        "priority": 60,
        "example_queries": [
            "add a column",
            "place column",
            "create column",
            "new column",
            "structural column"
        ]
    },
    {
        "id": "beam_create",
        "name": "Create Beam",
        "description": "Create a structural beam",
        "category": "structural",
        "priority": 60,
        "example_queries": [
            "create a beam",
            "add beam",
            "structural beam",
            "new beam",
            "place beam"
        ]
    },
    {
        "id": "delete_elements",
        "name": "Delete Elements",
        "description": "Delete selected elements or by category",
        "category": "editing",
        "priority": 65,
        "example_queries": [
            "delete elements",
            "remove elements",
            "clear selection",
            "delete all"
        ]
    },
    {
        "id": "undo_action",
        "name": "Undo",
        "description": "Undo the last action",
        "category": "editing",
        "priority": 75,
        "example_queries": [
            "undo",
            "go back",
            "undo last",
            "revert"
        ]
    },
]


def create_matcher_with_defaults() -> VectorTemplateMatcher:
    """Create a matcher pre-loaded with default templates."""
    matcher = VectorTemplateMatcher()

    for template_def in DEFAULT_TEMPLATES:
        # Convert 'id' to 'template_id' for register_template
        params = template_def.copy()
        params['template_id'] = params.pop('id')
        matcher.register_template(**params)

    return matcher


# ============================================================================
# CLI TESTING
# ============================================================================

if __name__ == "__main__":
    import sys

    # Test queries
    TEST_QUERIES = [
        "design me a office",
        "create a house",
        "make a 40x30 office",
        "generate a floor plan",
        "add dimensions to everything",
        "export to pdf",
        "what's in the model",
        "create a door schedule",
        "build a foundation",
        "tag all elements"
    ]

    print("=" * 60)
    print("Vector Template Matcher Test")
    print("=" * 60)

    # Create matcher
    print("\nInitializing matcher...")
    matcher = create_matcher_with_defaults()
    print(f"Loaded {len(matcher.templates)} templates\n")

    # Test each query
    for query in TEST_QUERIES:
        print(f"Query: \"{query}\"")

        matches = matcher.match_top_k(query, k=3, threshold=0.3)

        if matches:
            for i, match in enumerate(matches, 1):
                print(f"  {i}. {match['template_id']} ({match['score']:.2f})")
                print(f"     {match['description'][:60]}...")
        else:
            print("  No matches found")
        print()

    # Save cache
    print("Saving cache...")
    matcher.save_cache()
    print("Done!")
