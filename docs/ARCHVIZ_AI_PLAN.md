# ArchViz AI Environment Generator - Project Plan

## Vision Statement

**Goal:** Generate high-quality architectural visualization environments (sky, landscape, vegetation, people) that seamlessly match the style of 3D rendered buildings - eliminating the need for landscape design in Revit while producing client-presentation-ready images.

**Problem We're Solving:**
- Landscape design in Revit is tedious and produces poor results
- Generic AI models generate photorealistic environments that clash with rendered buildings
- Current workflow requires Lumion/Twinmotion/Photoshop just for context

**Target User:** Architects who want quick, professional renders without the landscape modeling overhead.

---

## Technical Approach

### Core Concept
Train specialized LoRA models on actual archviz renders to learn the "architectural visualization" aesthetic, then use ControlNet for structural guidance and style harmonization for seamless blending.

### Pipeline Overview
```
┌─────────────────────────────────────────────────────────────────┐
│                        INPUT                                     │
├─────────────────────────────────────────────────────────────────┤
│  Revit/3D Render (building only)                                │
│  + Depth Map                                                     │
│  + Segmentation Mask (sky/ground/building zones)                │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    GENERATION STAGE                              │
├─────────────────────────────────────────────────────────────────┤
│  ControlNet (Depth + Segmentation)                              │
│  + ArchViz Environment LoRA                                     │
│  + Style Preset (sunny/overcast/dusk/minimal)                   │
│  + Optional: Reference Image Conditioning (IP-Adapter)          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   POST-PROCESSING                                │
├─────────────────────────────────────────────────────────────────┤
│  Style Harmonization (color match, render style, edge blend)    │
│  + Building Composite (original building preserved 100%)        │
│  + Optional: Upscaling                                          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                        OUTPUT                                    │
├─────────────────────────────────────────────────────────────────┤
│  Client-ready architectural visualization                        │
└─────────────────────────────────────────────────────────────────┘
```

---

## Development Phases

### Phase 0: Foundation (Current State) ✓
- [x] Basic inpainting pipeline
- [x] AI segmentation (sky, building, ground, vegetation)
- [x] Style harmonization post-processing
- [x] Architectural rendering prompts
- [x] UI for environment generation

### Phase 1: Data Collection & Curation
**Timeline: 2-4 weeks (depending on effort)**

#### 1.1 Dataset Categories
| Category | Target Count | Sources |
|----------|-------------|---------|
| ArchViz Skies | 200+ | Lumion, Enscape, V-Ray renders, ArchDaily |
| Stylized Vegetation | 300+ | Same + landscape archviz |
| Ground/Paving | 150+ | Plaza renders, landscape architecture |
| ArchViz People | 200+ | Cutout libraries, archviz renders |
| Complete Scenes | 200+ | Reference for style consistency |

#### 1.2 Data Collection Tools
- [ ] Web scraper for ArchDaily, Dezeen, archviz portfolios
- [ ] Image filtering/quality checker
- [ ] Auto-tagging utility (sky/vegetation/people detection)
- [ ] Manual curation UI
- [ ] Dataset organization structure

#### 1.3 Data Preparation
- [ ] Crop/mask environment regions (remove buildings)
- [ ] Generate captions (BLIP-2 + manual refinement)
- [ ] Create segmentation pairs for training
- [ ] Quality filtering (resolution, style consistency)

### Phase 2: LoRA Training
**Timeline: 1-2 weeks**

#### 2.1 Training Infrastructure
- [ ] Kohya_ss or similar training setup
- [ ] SDXL base model configuration
- [ ] Training scripts with good defaults
- [ ] Evaluation/comparison tools

#### 2.2 LoRA Models to Train
| Model | Purpose | Training Focus |
|-------|---------|----------------|
| `archviz-sky` | Sky generation | Gradients, clouds, sun position |
| `archviz-vegetation` | Trees, grass, bushes | Stylized, not photorealistic |
| `archviz-people` | Human figures | Semi-transparent, architectural style |
| `archviz-ground` | Ground planes | Grass, paving, shadows |
| `archviz-complete` | Combined style | Overall archviz aesthetic |

#### 2.3 Training Parameters (Starting Point)
```yaml
base_model: stabilityai/stable-diffusion-xl-base-1.0
lora_rank: 32-64
learning_rate: 1e-4
epochs: 10-20
batch_size: 1-2 (VRAM dependent)
resolution: 1024x1024
```

### Phase 3: Integration & Control
**Timeline: 1-2 weeks**

#### 3.1 ControlNet Integration
- [ ] Multi-ControlNet setup (depth + segmentation)
- [ ] Weighted control per region (strict on edges, loose on sky)
- [ ] Edge-aware generation (respect building silhouette)

#### 3.2 IP-Adapter (Reference Image Conditioning)
- [ ] Allow user to provide "style reference" image
- [ ] Extract style from building region, apply to environment
- [ ] Reference library of archviz styles

#### 3.3 Segmentation-Guided Generation
- [ ] Zone-based prompting (different prompt per region)
- [ ] Vegetation placement along edges
- [ ] Sky gradient direction control

### Phase 4: Refinement & Production
**Timeline: 2-4 weeks**

#### 4.1 Quality Improvements
- [ ] Fine-tune harmonization based on real results
- [ ] Edge artifact reduction
- [ ] Consistency across multiple views of same project
- [ ] Higher resolution support (2K, 4K)

#### 4.2 User Experience
- [ ] Style library (save/load presets)
- [ ] Batch processing (multiple views)
- [ ] A/B comparison tools
- [ ] Quick iteration workflow

#### 4.3 Advanced Features
- [ ] Time-of-day variations (same scene, different lighting)
- [ ] Seasonal variations
- [ ] Context matching (urban vs suburban vs rural)
- [ ] View-dependent vegetation density

---

## Data Collection Strategy

### Sources (Legal/Ethical Considerations)
1. **Personal renders** - Best source, clear rights
2. **Open archviz datasets** - Check licenses
3. **ArchDaily/Dezeen** - For reference/style only, not direct training
4. **Stock sites** - Adobe Stock, Shutterstock archviz categories
5. **Archviz artists** - Commission or license datasets
6. **Render engine galleries** - Lumion, Enscape, D5 showcase

### Image Requirements
- Minimum resolution: 1024x1024 (prefer higher)
- Clear archviz style (not photos, not cartoons)
- Variety of lighting conditions
- Various vegetation types
- Different architectural styles (modern, traditional, etc.)

### Tagging Schema
```
{
  "filename": "render_001.jpg",
  "category": "complete_scene",
  "elements": ["sky", "trees", "grass", "people"],
  "lighting": "golden_hour",
  "style": "modern_minimal",
  "vegetation_density": "medium",
  "quality_score": 8,
  "caption": "modern architectural visualization with gradient blue sky, stylized deciduous trees, manicured lawn, soft shadows"
}
```

---

## Technical Requirements

### Hardware
- GPU: RTX 3070 8GB (current) - Can train LoRAs, may need optimization
- Recommended: RTX 3090/4080+ 24GB for faster training
- Storage: ~50GB for datasets, ~20GB for models

### Software Stack
```
Training:
- kohya_ss (LoRA training)
- SDXL base model
- xformers (memory optimization)
- wandb (training monitoring)

Inference:
- diffusers (current)
- ControlNet (depth, segmentation)
- IP-Adapter (style reference)
- Our custom harmonization

Data Prep:
- BLIP-2 (auto-captioning)
- Segment Anything (auto-masking)
- Custom curation UI
```

---

## Success Metrics

### Quality Metrics
- [ ] Style consistency score (human evaluation)
- [ ] Edge blending quality (no visible seams)
- [ ] Vegetation realism within archviz style
- [ ] Color harmony with building

### Practical Metrics
- [ ] Time from Revit export to final image: < 5 minutes
- [ ] Iteration speed: < 2 minutes per variation
- [ ] Client acceptance rate
- [ ] Comparison to Lumion/Enscape output

---

## Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Insufficient training data | Model doesn't learn style | Start with curated small set, expand |
| LoRA doesn't generalize | Only works on similar buildings | Train on diverse architecture |
| Hardware limitations | Slow training, small batches | Cloud training option (RunPod, etc.) |
| Style inconsistency | Multiple views don't match | View-consistent generation research |
| Photorealistic drift | Environment looks too real | Strong archviz prompt enforcement |

---

## File Structure

```
RevitMCP-rendering/
├── server/
│   ├── render/enhance/
│   │   ├── inpainting.py          # Current
│   │   ├── style_harmonizer.py    # Current
│   │   └── lora_inference.py      # NEW: LoRA loading/inference
│   └── render_server.py
├── training/
│   ├── configs/
│   │   ├── archviz_sky.yaml
│   │   ├── archviz_vegetation.yaml
│   │   └── archviz_complete.yaml
│   ├── scripts/
│   │   ├── prepare_dataset.py
│   │   ├── train_lora.py
│   │   ├── evaluate_lora.py
│   │   └── export_lora.py
│   └── data/
│       ├── raw/                   # Original collected images
│       ├── processed/             # Cropped, captioned, ready
│       └── metadata/              # JSON tags, captions
├── models/
│   └── loras/
│       ├── archviz-sky-v1.safetensors
│       ├── archviz-vegetation-v1.safetensors
│       └── archviz-complete-v1.safetensors
└── docs/
    ├── ARCHVIZ_AI_PLAN.md         # This file
    └── TRAINING_LOG.md            # Training experiments log
```

---

## Next Steps (Immediate)

1. **Set up training folder structure** ← NOW
2. **Create data collection utilities**
3. **Start collecting personal renders** (your own work)
4. **Test LoRA training pipeline with small dataset**
5. **Iterate based on results**

---

## Notes & Ideas

*Add notes here as the project evolves*

- Consider partnering with archviz artists for training data
- Lumion/Enscape plugin that exports directly to this tool?
- Could this become a standalone product for architects?
- Integration with other BIM tools (Rhino, SketchUp)?

---

*Last Updated: December 2024*
*Status: Phase 0 Complete, Starting Phase 1*
