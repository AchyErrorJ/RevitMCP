# ArchViz AI Training Pipeline

Train custom LoRA models to generate architectural visualization environments.

## Quick Start

### 1. Collect Training Data

```bash
# Show current dataset stats
python scripts/collect_data.py --stats

# Process images from an inbox folder
python scripts/collect_data.py --inbox "C:\Users\YourName\Downloads\archviz_images"

# Auto-categorize (skip prompts)
python scripts/collect_data.py --inbox "C:\path\to\skies" --category skies
```

**Data folder structure:**
```
training/data/raw/
├── skies/           # Sky images from archviz renders
├── vegetation/      # Trees, grass, plants (stylized, not photos)
├── people/          # Architectural scale figures
├── ground/          # Ground planes, paving, lawns
└── complete_scenes/ # Full archviz renders for style reference
```

### 2. Prepare Dataset

```bash
# Process all categories
python scripts/prepare_dataset.py

# Process specific categories
python scripts/prepare_dataset.py --categories skies vegetation

# Use BLIP for auto-captioning (slower but better)
python scripts/prepare_dataset.py --blip
```

This creates:
- `data/processed/` - Resized images + caption .txt files
- `data/metadata/dataset.json` - Full dataset metadata

### 3. Train LoRA

```bash
# Show training info and instructions
python scripts/train_lora.py

# Train with kohya_ss (recommended)
python scripts/train_lora.py --method kohya --config archviz_sdxl_lora.yaml
```

**For full training, use kohya_ss GUI:**
1. Clone: `git clone https://github.com/kohya-ss/sd-scripts.git`
2. Install: `pip install -r requirements.txt`
3. Run: `python kohya_gui.py`
4. Load config: `configs/archviz_sdxl_lora.yaml`

### 4. Use Trained Model

Copy the trained `.safetensors` file to `models/loras/` and it will be available in the rendering UI.

## Recommended Dataset Sizes

| Category | Minimum | Recommended | Notes |
|----------|---------|-------------|-------|
| Skies | 50 | 150+ | Various times of day, cloud types |
| Vegetation | 100 | 300+ | Trees, grass, bushes, landscaping |
| People | 50 | 150+ | Various poses, scales |
| Ground | 50 | 100+ | Grass, paving, shadows |
| Complete | 100 | 200+ | Full scenes for overall style |

**Total: 350-900+ images for good results**

## Data Sources

**Good sources:**
- Your own renders (best - clear rights)
- Lumion/Enscape/D5/V-Ray gallery renders
- ArchDaily, Dezeen (check usage rights)
- Stock archviz images (Adobe Stock, etc.)

**What to look for:**
- Clear archviz style (not photos)
- High resolution (1024+ preferred)
- Consistent lighting style
- Stylized vegetation (not photorealistic)

## Training Tips

1. **Start small** - Train on 100-200 images first to validate
2. **Quality > quantity** - Curate aggressively
3. **Consistent style** - Don't mix photorealistic with stylized
4. **Caption well** - Good captions = better results
5. **Monitor training** - Watch for overfitting

## Troubleshooting

**Out of memory:**
- Reduce batch_size to 1
- Enable gradient_checkpointing
- Use cache_latents_to_disk

**Results too generic:**
- Increase network_dim (64 or 128)
- Train more epochs
- Better captions

**Results too specific (overfitting):**
- Reduce epochs
- Increase caption_dropout_rate
- More diverse training data

## Files

```
training/
├── configs/
│   └── archviz_sdxl_lora.yaml  # Training configuration
├── scripts/
│   ├── collect_data.py         # Data collection helper
│   ├── prepare_dataset.py      # Dataset preparation
│   └── train_lora.py           # Training wrapper
├── data/
│   ├── raw/                    # Original collected images
│   ├── processed/              # Ready for training
│   └── metadata/               # JSON metadata
└── README.md                   # This file
```
