"""
Hybrid Template Matcher Demo
==============================
Demonstrates semantic similarity + keyword boosting for template matching.

Run this to see how the hybrid matcher compares to keyword-only matching.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from templates import (
    match_all_templates, 
    get_best_match,
    get_matcher_stats,
    HYBRID_MATCHER_AVAILABLE
)


def demo_basic_matching():
    """Demonstrate basic template matching."""
    print("=" * 70)
    print("HYBRID TEMPLATE MATCHING DEMO")
    print("=" * 70)
    
    print(f"\nHybrid matcher available: {HYBRID_MATCHER_AVAILABLE}")
    
    stats = get_matcher_stats()
    print(f"Total templates: {stats['total_templates']}")
    print(f"Categories: {', '.join(stats['categories'])}")
    
    # Test queries
    test_queries = [
        "build a 40x30 house",
        "design me an office space",
        "create a 3 bed 2 bath layout",
        "add dimensions to everything",
        "make a foundation for my building",
        "generate a floor plan with rooms",
        "I want to create walls for my house",
        "help me design a residential building",
        "put measurements on all my elements",
        "create a commercial office layout",
    ]
    
    print("\n" + "=" * 70)
    print("TESTING QUERIES")
    print("=" * 70)
    
    for query in test_queries:
        print(f"\n{'─' * 70}")
        print(f"Query: \"{query}\"")
        print('─' * 70)
        
        # Try with hybrid matching
        try:
            matches = match_all_templates(query, use_hybrid=True)
            
            if matches:
                best = matches[0]
                print(f"✓ Best Match: {best.template_id}")
                print(f"  Confidence: {best.confidence.value}")
                print(f"  Overall Score: {best.score:.3f}")
                
                # Show component scores if available
                if best.semantic_score > 0:
                    print(f"  ├── Semantic: {best.semantic_score:.3f} (60%)")
                    print(f"  ├── Keyword:  {best.keyword_score:.3f} (25%)")
                    print(f"  └── Param:    {best.param_score:.3f} (15%)")
                
                print(f"  Triggers: {', '.join(best.matched_triggers[:5])}")
                print(f"  Params: {best.inferred_params}")
                
                if len(matches) > 1:
                    print(f"\n  Alternatives:")
                    for alt in matches[1:3]:
                        print(f"    • {alt.template_id} ({alt.score:.3f})")
            else:
                print("✗ No matching template found")
                
        except Exception as e:
            print(f"✗ Error: {e}")


def demo_semantic_vs_keyword():
    """Compare semantic vs keyword matching."""
    print("\n\n" + "=" * 70)
    print("SEMANTIC vs KEYWORD MATCHING COMPARISON")
    print("=" * 70)
    
    # These queries use different words but same meaning
    semantic_queries = [
        ("build a house", "create a residence", "make a home"),
        ("add dimensions", "put measurements", "annotate with sizes"),
        ("office layout", "workspace design", "commercial floor plan"),
        ("foundation", "footing", "base structure"),
    ]
    
    for group in semantic_queries:
        print(f"\n{'─' * 70}")
        print(f"Concept group: {group[0]}")
        print('─' * 70)
        
        for query in group:
            match = get_best_match(query)
            if match:
                print(f"  \"{query}\" → {match.template_id}")
                print(f"    score: {match.score:.3f}, semantic: {match.semantic_score:.3f}")
            else:
                print(f"  \"{query}\" → No match")


def demo_threshold_tuning():
    """Demonstrate how threshold affects matching."""
    print("\n\n" + "=" * 70)
    print("THRESHOLD TUNING")
    print("=" * 70)
    
    query = "I want to make something in Revit"
    print(f"\nQuery: \"{query}\"")
    print("(Vague query - should have lower confidence)")
    
    matches = match_all_templates(query)
    
    if matches:
        print(f"\nTop 5 matches:")
        for i, m in enumerate(matches[:5], 1):
            confidence_icon = "✓" if m.confidence.value == "high" else ("~" if m.confidence.value == "medium" else "✗")
            print(f"  {confidence_icon} {i}. {m.template_id}: {m.score:.3f} ({m.confidence.value})")
    else:
        print("  No matches found")


def demo_keyword_boosting():
    """Show how keywords boost semantic scores."""
    print("\n\n" + "=" * 70)
    print("KEYWORD BOOSTING DEMONSTRATION")
    print("=" * 70)
    
    # Same semantic meaning, different keywords
    queries = [
        "create a 40x30 building",  # Strong keywords
        "make a structure that's 40 by 30",  # Weaker keywords
        "I need a forty by thirty foot house",  # Natural language, spelled out
    ]
    
    for query in queries:
        print(f"\nQuery: \"{query}\"")
        match = get_best_match(query)
        
        if match:
            print(f"  Match: {match.template_id}")
            print(f"  Overall: {match.score:.3f}")
            if match.semantic_score > 0:
                print(f"  Semantic: {match.semantic_score:.3f}")
                print(f"  Keyword:  {match.keyword_score:.3f} (boost from triggers)")
            print(f"  Extracted: {match.inferred_params}")


def main():
    """Run all demos."""
    try:
        demo_basic_matching()
        demo_semantic_vs_keyword()
        demo_threshold_tuning()
        demo_keyword_boosting()
        
        print("\n\n" + "=" * 70)
        print("DEMO COMPLETE")
        print("=" * 70)
        
        if not HYBRID_MATCHER_AVAILABLE:
            print("\nNote: Hybrid matcher not available. Install sentence-transformers:")
            print("  pip install sentence-transformers")
            print("\nRunning in keyword-only mode.")
        
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
