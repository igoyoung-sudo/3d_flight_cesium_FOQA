#!/usr/bin/env python3
"""
Extract parameters with MOD-specific word positions
Based on FOIM 2025/16: MOD 10470 and MOD 07975 induce location changes
"""
import xlrd
import json

excel_file = "ref_document/SIL_31-6010_frame_V4_issue00.xls"
mod_numbers = [6521, 6748, 6977, 7123, 7137, 7181, 7182, 7204, 7205, 7474, 7586, 7736, 7783, 7975, 10470]

print("="*80)
print("ATR 72-600 DFDR Parameter Extraction")
print("Based on SIL_31-6010_frame_V4_issue00.xls")
print("="*80)
print(f"\nAircraft MOD numbers: {mod_numbers}")
print(f"Critical MODs (location changes): 7975, 10470\n")

workbook = xlrd.open_workbook(excel_file)
sheet = workbook.sheet_by_index(0)

# Find header row
header_row = 2
print(f"Using header row: {header_row}\n")

# Build column map
col_map = {}
for col_idx in range(sheet.ncols):
    header = str(sheet.cell_value(header_row, col_idx)).strip()
    if header:
        col_map[header] = col_idx

print("Key columns:")
for key in ['PARAMETERS NAME', 'TYPE', 'RANGE', 'Wpos', 'WMSB', 'WLSB']:
    if key in col_map:
        print(f"  {key}: Col {col_map[key]}")

print("\n" + "="*80)
print("Extracting all parameters...")
print("="*80 + "\n")

all_params = {}

for row_idx in range(header_row + 1, sheet.nrows):
    try:
        # Get parameter name
        param_name = str(sheet.cell_value(row_idx, col_map.get("PARAMETERS NAME", 0))).strip()

        if not param_name:
            continue

        # Get full row text to check for MOD references
        row_text = ' '.join([str(sheet.cell_value(row_idx, col)) for col in range(min(30, sheet.ncols))])

        # Extract MOD number if present
        param_mod = None
        for mod_num in mod_numbers:
            if str(mod_num) in row_text:
                param_mod = mod_num
                break

        # Get parameter details
        data_type = str(sheet.cell_value(row_idx, col_map.get("TYPE", 2))).strip()
        range_str = str(sheet.cell_value(row_idx, col_map.get("RANGE", 3))).strip()

        # Word position
        wpos_raw = str(sheet.cell_value(row_idx, col_map.get("Wpos", 7))).strip()
        word_positions = []

        if wpos_raw:
            try:
                wpos_float = float(wpos_raw)
                word_positions = [int(wpos_float)]
            except:
                if '-' in wpos_raw:
                    try:
                        word_positions = [int(float(w.strip())) for w in wpos_raw.split('-')]
                    except:
                        pass

        # Bit positions
        try:
            wmsb = int(float(sheet.cell_value(row_idx, col_map.get("WMSB", 8)))) if sheet.cell_value(row_idx, col_map.get("WMSB", 8)) else 12
            wlsb = int(float(sheet.cell_value(row_idx, col_map.get("WLSB", 9)))) if sheet.cell_value(row_idx, col_map.get("WLSB", 9)) else 1
        except:
            wmsb, wlsb = 12, 1

        # Store if valid word position
        if word_positions:
            all_params[f"{param_name} (MOD {param_mod})"] = {
                "name": param_name,
                "mod": param_mod,
                "type": data_type,
                "word": word_positions[0] if len(word_positions) == 1 else word_positions,
                "msb": wmsb,
                "lsb": wlsb,
                "range": range_str,
                "row": row_idx
            }

    except Exception as e:
        continue

print(f"Extracted {len(all_params)} parameters\n")

# Save all parameters
with open("dfdr_all_params.json", 'w') as f:
    json.dump(all_params, f, indent=2)

print("✓ Saved to dfdr_all_params.json\n")

# Focus on critical flight parameters
print("="*80)
print("CRITICAL FLIGHT PARAMETERS (by MOD)")
print("="*80 + "\n")

critical_keywords = ['LATIT', 'LONGIT', 'PITCH ATTITUDE', 'ROLL ATTITUDE', 'MAGNETIC HEADING', 'PRESSURE ALT', 'GROUND SPEED']

for keyword in critical_keywords:
    print(f"\n{keyword}:")
    print("-" * 60)

    matches = {k: v for k, v in all_params.items() if keyword in v['name'].upper()}

    # Group by parameter name (ignoring MOD)
    param_groups = {}
    for full_key, param in matches.items():
        base_name = param['name']
        if base_name not in param_groups:
            param_groups[base_name] = []
        param_groups[base_name].append(param)

    for base_name, variants in sorted(param_groups.items()):
        print(f"\n  {base_name}:")
        for param in sorted(variants, key=lambda x: x['mod'] if x['mod'] else 0):
            mod_label = f"MOD {param['mod']}" if param['mod'] else "No MOD"
            print(f"    {mod_label:15} → Word {param['word']}, Bits {param['lsb']}-{param['msb']}, Range: {param['range'][:40]}")

# Summary for GPS specifically
print("\n\n" + "="*80)
print("GPS COORDINATE SUMMARY")
print("="*80 + "\n")

gps_params = {k: v for k, v in all_params.items() if 'LATIT' in v['name'].upper() or 'LONGIT' in v['name'].upper()}

print("GPS1:")
for key, param in sorted(gps_params.items()):
    if '1' in param['name'] and 'GPS' not in param['name']:
        print(f"  {param['name']:30} (MOD {param['mod']:5}) → Word {param['word']}")

print("\nGPS2:")
for key, param in sorted(gps_params.items()):
    if '2' in param['name'] and 'GPS' not in param['name']:
        print(f"  {param['name']:30} (MOD {param['mod']:5}) → Word {param['word']}")

print("\n" + "="*80)
print("RECOMMENDED PARAMETERS FOR THIS AIRCRAFT (has both MOD 7975 and 10470):")
print("="*80)
print("\nUse MOD 10470 parameters where available (newer avionics suite)")
print("Fall back to MOD 7975 if parameter not in MOD 10470")
