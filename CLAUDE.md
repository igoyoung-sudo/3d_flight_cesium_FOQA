# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a flight data analysis tool for the ATR 72-600 aircraft. It parses binary Flight Data Recorder (FDR) files and visualizes flight paths in 3D using Cesium.js.

**Purpose**: Parse RE.DAT binary files from aircraft sensors and create interactive 3D visualizations of flight paths, attitudes, and telemetry.

**Tech Stack**: Python 3 (NumPy) for parsing, JavaScript (Cesium.js v1.105) for visualization

## Common Commands

### Running the Parser
```bash
python parsing.py
```
This will open a GUI file picker. Select a RE.DAT file to parse. Output is saved as `<filename>_sim.json`.

### Viewing the Visualization
Open `cesium_view.html` in a web browser. It expects:
- `RE_sim.json` in the same directory
- `scene.gltf` (3D aircraft model) in the same directory
- Internet connection for Cesium.js CDN

### Installing Dependencies
```bash
pip install numpy
```
Tkinter is required for the file picker GUI (comes with most Python installations).

## Architecture

### Data Pipeline
```
RE.DAT (11MB binary FDR data)
    ↓
parsing.py (Binary parser with endian detection)
    ↓
RE_sim.json (Structured flight telemetry)
    ↓
cesium_view.html (3D web visualization)
```

### Binary Data Format (parsing.py)

**Frame Structure**:
- 12-bit data words organized in 1024-word frames
- Synchronization word: 0x247 (marks frame boundaries)
- Endianness auto-detected by searching for sync word pattern

**Critical Word Positions** (verified against actual data testing):
- Word 469: **Latitude 2 MSB (GPS2)** (scale: 0.087890625°) **[FINAL CORRECTION]**
- Word 472: **Longitude 2 MSB (GPS2)** (scale: 0.087890625°)
- Word 547: Pressure Altitude 1 gross (MOD 7975) (scale: 64 feet)
- Word 42: Pitch Attitude 1 (MOD 10470) (scale: 0.0878906°)
- Word 34: Roll Attitude 1 (MOD 10470) (scale: 0.0878906°)
- Word 24: Magnetic Heading 1 (MOD 10470) (scale: 0.0878906°)

**IMPORTANT GPS Source Consistency:**
- **GPS1**: Latitude (Word 450) + Longitude (Word 405) - DO NOT MIX with GPS2!
- **GPS2**: Latitude (Word 469) + Longitude (Word 472) - **RECOMMENDED** (tested and verified)
- Never mix GPS1 latitude with GPS2 longitude or vice versa - this causes incorrect positioning

**BNR Conversion**: `get_bnr_value()` handles 12-bit signed conversion (2's complement at bit 12) and applies parameter-specific scaling factors.

### JSON Output Format
```json
{
  "t": <frame_index>,        // Temporal sequence number
  "lat": <latitude_deg>,     // Decimal degrees
  "lon": <longitude_deg>,    // Decimal degrees
  "alt": <altitude_ft>,      // Feet (converted to meters in visualization)
  "p": <pitch_deg>,          // Degrees
  "r": <roll_deg>,           // Degrees
  "h": <heading_deg>         // Magnetic heading, degrees
}
```

### 3D Visualization (cesium_view.html)

**Cesium Configuration**:
- World terrain enabled for realistic ground elevation
- Timeline controls with loop playback
- Camera tracks aircraft entity automatically

**Data Processing**:
- Filters invalid records (lat=0 or alt<-500)
- Converts altitude from feet to meters (× 0.3048)
- Converts Euler angles (degrees) to quaternions for orientation
- Uses Hermite polynomial interpolation for smooth flight path

**Coordinate Systems**:
- Input: Geodetic (lat/lon/alt), Euler angles (heading/pitch/roll)
- Output: Cesium Cartesian3 positions, Quaternion orientations

## Key Technical Details

### Endianness Detection
The parser tests both big-endian ('>u2') and little-endian ('<u2') by searching for multiple sync word occurrences. This handles data from different FDR systems automatically.

### Missing 3D Model
`cesium_view.html` references `scene.gltf` which is not included in the repository. The visualization will display an error alert if this file is missing. The model should represent the ATR 72-600 aircraft.

### Data Validation
- Parser: No explicit validation (assumes well-formed DAT files)
- Viewer: Filters zero-latitude and invalid altitude records before rendering

### Coordinate Reference
The data uses standard aviation conventions:
- **Heading**: 0° = North, clockwise positive
- **Pitch**: Nose up = positive
- **Roll**: Right wing down = positive (following aeronautical sign convention)

## File Locations

- `parsing.py:11-19` - BNR value conversion function
- `parsing.py:39-47` - Endian detection logic
- `parsing.py:104-114` - Word position mapping (critical for changing aircraft/modification)
- `cesium_view.html:46-53` - Position/orientation property setup
- `cesium_view.html:55-75` - Flight data sampling loop
- `cesium_view.html:78-98` - Aircraft entity configuration

## Reference Documentation

- `ref_document/SIL_31-6010_frame_V4_issue00.xls` - Official ATR72-600 DFDR parameter frame definition (Version 4)
- `ref_document/mod.txt` - List of applicable avionics modifications
