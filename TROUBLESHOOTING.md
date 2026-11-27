# RevitMCP Troubleshooting Guide

## Quick Diagnostics

Run this first to check system status:
```bash
# Check if server is running
curl http://localhost:48884/status

# Run smoke tests
cd server
python run_all_tests.py --quick
```

---

## Common Issues

### 1. "Cannot connect to Revit"

**Symptoms:**
- Server starts but reports "Revit not connected"
- Tools return CONNECTION errors
- Timeout errors on all operations

**Causes & Solutions:**

| Cause | Solution |
|-------|----------|
| Revit not running | Start Revit first, then the server |
| Plugin not loaded | Go to Revit > Add-ins > check RevitMCP is enabled |
| Wrong Revit version | RevitMCP requires Revit 2024 or later |
| Firewall blocking | Allow localhost:48884 through firewall |
| Port in use | Check if another app uses port 48884 |

**To verify plugin is loaded:**
1. Open Revit
2. Go to Add-Ins tab
3. Look for "RevitMCP" or "AriA" panel
4. If missing, manually load from: `%APPDATA%\Autodesk\Revit\Addins\2027\RevitMCP.addin` (or the folder matching your Revit version: 2024–2027)

---

### 2. "Tool not found" Errors

**Symptoms:**
- `Tool 'xyz' not registered`
- `Unknown tool: xyz`

**Solutions:**
1. Check exact tool name (case-sensitive):
   ```bash
   python run_all_tests.py --list
   ```

2. Verify tool module is imported in `server.py`

3. Check for import errors on server startup

---

### 3. "Element not found" Errors

**Symptoms:**
- `Element with ID 12345 not found`
- `Level 'XYZ' does not exist`

**Solutions:**

| Error | Fix |
|-------|-----|
| Level not found | Use `list_levels` to see available levels |
| Wall type not found | Use `list_wall_types` to see available types |
| Element ID invalid | IDs change between sessions - re-query elements |
| Family not loaded | Use `load_family` to load required family |

**Example - Find correct level name:**
```python
# Wrong
create_wall(level_name="Level 1")  # May not exist

# Right - check first
levels = list_levels()
print(levels)  # See what's actually in model
create_wall(level_name="Ground Floor")  # Use actual name
```

---

### 4. Timeout Errors

**Symptoms:**
- `Operation timed out after 60 seconds`
- Long operations fail

**Causes & Solutions:**

| Cause | Solution |
|-------|----------|
| Large model | Increase timeout in server config |
| Complex operation | Break into smaller batches |
| Revit busy | Wait for Revit to finish current operation |
| Network issues | Check localhost connection |

**To increase timeout:**
```python
# In server.py or config
TIMEOUT_SECONDS = 120  # Increase from 60
```

---

### 5. "Permission denied" Errors

**Symptoms:**
- Cannot modify elements
- Read-only errors

**Solutions:**
- Close other Revit files that might lock elements
- Check if model is opened as read-only
- Verify worksharing checkout status
- Close linked Revit instances

---

### 6. Template Not Triggering

**Symptoms:**
- Typing "create house" doesn't activate house template
- Templates seem broken

**Debug steps:**
```python
from templates import detect_template

# Test detection
result = detect_template("create a 40x30 house")
print(result)  # Should show template details

# If None, try exact trigger words
result = detect_template("house 40x30")
print(result)
```

**Common trigger issues:**
- Wrong keywords (use exact triggers from `get_template_names()`)
- Typos in query
- Missing spaces around dimensions

---

### 7. Physics Tools Return Wrong Values

**Symptoms:**
- Beam analysis says everything fails
- Unrealistic thermal values

**Checklist:**
1. Units correct? (feet, PSF, Fahrenheit)
2. Material name valid? Use: `wood_spf`, `wood_df`, `steel_a36`
3. Dimensions reasonable?

**Valid material codes:**
- `wood_spf` - Spruce-Pine-Fir
- `wood_df` - Douglas Fir
- `steel_a36` - A36 Steel
- `steel_a992` - A992 Steel

---

### 8. Server Won't Start

**Symptoms:**
- `ModuleNotFoundError`
- `Address already in use`
- Server crashes immediately

**Solutions:**

```bash
# Missing dependencies
pip install -r requirements.txt

# Port in use
netstat -ano | findstr :48884
# Kill the process using that port

# Wrong directory
cd X:\ARCH\Software\RevitMCP\server
python server.py
```

---

### 9. AI Enhancement Not Working

**Symptoms:**
- Enhancer panel blank
- "GPU not available" warnings
- Very slow enhancement

**Solutions:**

| Issue | Fix |
|-------|-----|
| No GPU | Enhancement falls back to CPU (100x slower) |
| CUDA error | Update NVIDIA drivers |
| Out of memory | Reduce resolution or close other apps |
| Model not loaded | Wait for model download on first run |

**Check GPU status:**
```python
import torch
print(torch.cuda.is_available())  # Should be True
print(torch.cuda.get_device_name(0))  # Should show your GPU
```

---

### 10. Batch Operations Partially Fail

**Symptoms:**
- `Created 3 of 5 walls`
- Some elements created, others fail

**Solutions:**
1. Check individual element parameters
2. Look for geometry conflicts (overlapping walls)
3. Verify all referenced elements exist
4. Try smaller batches

**Debug approach:**
```python
# Instead of batch
for wall in walls:
    try:
        result = create_wall(**wall)
        print(f"Created: {result}")
    except Exception as e:
        print(f"Failed: {wall} - {e}")
```

---

## Log Files

**Server logs:**
```
X:\ARCH\Software\RevitMCP\server\logs\server.log
```

**Revit plugin logs:**
```
%APPDATA%\RevitMCP\logs\
```

**Windows Event Viewer:**
- Check Application logs for Revit crashes

---

## Getting Help

1. **Check logs first** - Most errors are logged with details
2. **Run diagnostics:**
   ```bash
   python run_all_tests.py --quick
   ```
3. **Minimal reproduction** - Create smallest failing case
4. **Report issues:** https://github.com/anthropics/claude-code/issues

---

## Error Code Reference

| Code | Meaning | Common Fix |
|------|---------|------------|
| `CONNECTION` | Can't reach Revit | Start Revit, load plugin |
| `NOT_FOUND` | Element/type missing | Query available items first |
| `INVALID_INPUT` | Bad parameter | Check types and ranges |
| `REVIT_ERROR` | Revit API error | Check Revit error dialog |
| `TIMEOUT` | Operation too slow | Increase timeout, smaller batches |
| `PERMISSION` | Access denied | Check file permissions |

---

## Performance Tips

1. **Use batch operations** - `create_walls_batch` vs multiple `create_wall`
2. **Query once, reuse** - Cache level IDs, type names
3. **Close unused views** - Revit is faster with fewer open views
4. **Smaller models for testing** - Use minimal test files
5. **SSD storage** - Revit performs better on SSD
