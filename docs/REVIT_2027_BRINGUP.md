# Revit 2027 Bring-Up — verification runbook (P15)

Branch: `revit-2027-bringup` · Target tag: `v2.0.0-rc1`
Machine: ThinkPad P15 Gen 2 (Revit 2027 installed)

## What changed on this branch

1. **`RevitMCP_core.csproj`**
   - Revit version is now a build property: `-p:RevitVersion=2024|2025|2026|2027`, **default 2027**.
   - `RevitAPI` / `RevitAPIUI` HintPaths follow `C:\Program Files\Autodesk\Revit $(RevitVersion)\`.
   - **TargetFramework is conditional:** `net8.0-windows` for Revit 2024–2026, `net10.0-windows` for 2027+.
     Found on first P15 build: RevitAPI 27.2.0.0 is built on **.NET 10** (`CS1705 ... System.Runtime 10.0.0.0`)
     — .NET 10 SDK required for 2027 builds (`winget install Microsoft.DotNet.SDK.10`).
   - **Latent bug fixed:** `R2024_OR_GREATER` was used in 14 `#if` blocks but was **never defined anywhere** — the
     obsolete int-based `ElementId` paths compiled in instead. Defines are now wired cumulatively to
     `$(RevitVersion)` (`R2024_OR_GREATER` … `R2027_OR_GREATER`).

2. **Installer / scripts**
   - `installer/RevitMCP_Setup.iss` — adds the `Addins\2027` destination, 2027 registry check, "2024–2027" text.
   - `scripts/install.ps1` — writes the `.addin` manifest for 2024–2027.
   - `README.md` / `TROUBLESHOOTING.md` — version matrix now 2024–2027; manual build documents the switch.

## Verification on the P15 (do in order)

```powershell
# 1. Pull
cd <your RevitMCP clone>
git fetch --tags
git checkout revit-2027-bringup     # or: git checkout v2.0.0-rc1

# 2. Build against the installed Revit 2027
dotnet build RevitMCP_core\RevitMCP_core.csproj -c Release
#    (add -p:RevitVersion=2026 only if building on a 2026 box)

# 3. Read the build output
#    PASS = zero errors.
#    Watch for CS0618 (obsolete) warnings mentioning ElementId — expected during migration;
#    if any appear, note them in an issue. ZERO warnings that mention missing members.
```

4. **Install the manifest + DLL**
   - Easiest: `powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -SkipEnhancer` (writes the
     `.addin` for 2024–2027; skips the heavy AI enhancer).
   - Manual: copy `RevitMCP_core.dll` + manifest per README Option B.

5. **Smoke test in Revit 2027**
   - Launch Revit 2027 → add-in should load (no error dialog on startup).
   - `http://localhost:48884/health` (or the route the core exposes) responds.
   - Start the Python server, then one MCP tool call that reads the model (e.g. get current view / element
     counts) — **read-only first** (SemOS doctrine applies here too).

## If the build fails on 2027

- Missing member / API errors → Revit 2027 API drift. Paste the exact error lines into the chat; the fix is
  usually another `#if R2027_OR_GREATER` fork beside the existing ones.
- `RevitAPI.dll not found` → HintPath assumption wrong (non-default install dir). Override:
  `dotnet build -p:RevitVersion=2027 -p:RevitPath="D:\Autodesk\Revit 2027"` — add the property if needed.

## Known follow-ups (NOT on this branch)

- AriA sub-project has its own `.csproj` — not touched; bring it up separately if it ships.
- Ecosystem deltas worth stealing later: read-only-until-allowed posture, PDF/IFC/glTF export, Blender
  render pipeline (see constructelligence-lab/revit-mcp, bimwright/rvt-mcp).
