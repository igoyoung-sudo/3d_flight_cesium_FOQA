#!/usr/bin/env python3
"""Parse DFDR specification filtering by MOD numbers from mod.txt"""
import xlrd
import json

# Read MOD numbers
with open("ref_document/mod.txt", 'r') as f:
    mod_line = f.read().strip()
    mod_numbers = [int(m.strip()) for m in mod_line.replace("mod :", "").split(",")]

print(f"Aircraft MOD numbers: {mod_numbers}\n")

excel_file = "ref_document/SIL_31-6010_frame_V4_issue00.xls"

print("="*80)
print("Parsing DFDR Specification with MOD Filtering")
print("="*80 + "\n")

workbook = xlrd.open_workbook(excel_file)
sheet = workbook.sheet_by_index(0)

# Find header row
header_row = None
for row_idx in range(20):
    cell = str(sheet.cell_value(row_idx, 0))
    if "PARAMETERS NAME" in cell.upper():
        header_row = row_idx
        break

print(f"Header row: {header_row}\n")

# Get all headers
headers = {}
for col_idx in range(sheet.ncols):
    header = str(sheet.cell_value(header_row, col_idx)).strip()
    if header:
        headers[header] = col_idx

print(f"Total columns: {sheet.ncols}")
print("\nKey columns:")
for key in ['PARAMETERS NAME', 'TYPE', 'RANGE', 'Wpos', 'WMSB', 'WLSB', 'EMBODIED', 'NOT EMBODIED']:
    if key in headers:
        print(f"  {key}: Col {headers[key]}")

print("\n" + "="*80)
print("Extracting MOD-specific parameters...")
print("="*80 + "\n")

parameters = {}
embodied_count = 0
not_embodied_count = 0

# Parse each parameter row
for row_idx in range(header_row + 1, sheet.nrows):
    try:
        param_name = str(sheet.cell_value(row_idx, headers.get("PARAMETERS NAME", 0))).strip()

        if not param_name or param_name == "":
            continue

        # Check EMBODIED status
        embodied_str = str(sheet.cell_value(row_idx, headers.get("EMBODIED", 15))).strip()
        not_embodied_str = str(sheet.cell_value(row_idx, headers.get("NOT EMBODIED", 16))).strip()

        # Check if any of our MOD numbers are in the embodied list
        is_embodied = False

        if embodied_str and embodied_str != "":
            # Parse MOD numbers from embodied column (format: "MOD 6521, 7975" etc.)
            embodied_mods = []
            for part in embodied_str.replace("MOD", "").replace(",", " ").split():
                try:
                    embodied_mods.append(int(part))
                except:
                    continue

            # Check if any of our aircraft MODs are in the embodied list
            if any(mod in embodied_mods for mod in mod_numbers):
                is_embodied = True

        # Skip if not embodied for our aircraft
        if not is_embodied:
            not_embodied_count += 1
            continue

        embodied_count += 1

        # Extract parameter details
        data_type = str(sheet.cell_value(row_idx, headers.get("TYPE", 2))).strip()
        range_str = str(sheet.cell_value(row_idx, headers.get("RANGE", 3))).strip()

        # Word position
        wpos_raw = str(sheet.cell_value(row_idx, headers.get("Wpos", 7))).strip()
        word_positions = []

        if wpos_raw and wpos_raw != "":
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
            wmsb = int(float(sheet.cell_value(row_idx, headers.get("WMSB", 8)))) if sheet.cell_value(row_idx, headers.get("WMSB", 8)) else 12
            wlsb = int(float(sheet.cell_value(row_idx, headers.get("WLSB", 9)))) if sheet.cell_value(row_idx, headers.get("WLSB", 9)) else 1
        except:
            wmsb, wlsb = 12, 1

        # Store parameter
        if word_positions:
            parameters[param_name] = {
                "type": data_type,
                "word": word_positions[0] if len(word_positions) == 1 else word_positions,
                "msb": wmsb,
                "lsb": wlsb,
                "range": range_str,
                "embodied": embodied_str,
                "row": row_idx
            }

    except Exception as e:
        continue

print(f"Embodied for this aircraft: {embodied_count} parameters")
print(f"Not embodied (skipped): {not_embodied_count} parameters")
print(f"\nTotal extracted: {len(parameters)} parameters\n")

# Save to JSON
output_file = "dfdr_spec_mod_filtered.json"
with open(output_file, 'w') as f:
    json.dump(parameters, f, indent=2)

print(f"✓ Saved to {output_file}\n")

# Print GPS-related parameters
print("="*80)
print("GPS Parameters (MOD-filtered):")
print("="*80 + "\n")

gps_params = {k: v for k, v in parameters.items() if any(kw in k.upper() for kw in ['LATIT', 'LONGIT'])}

for param_name, param_def in sorted(gps_params.items()):
    print(f"{param_name}:")
    print(f"  Word: {param_def['word']}, Bits: {param_def['lsb']}-{param_def['msb']}")
    print(f"  Type: {param_def['type']}, Range: {param_def['range']}")
    print(f"  Embodied: {param_def['embodied']}")
    print()

# Print key flight parameters
print("="*80)
print("Key Flight Parameters (MOD-filtered):")
print("="*80 + "\n")

key_params_names = [
    "Pressure Altitude 1",
    "Pitch Attitude 1",
    "Roll Attitude 1",
    "Magnetic Heading 1",
    "Computed Airspeed 1",
    "Ground Speed 1",
    "Ground Speed 2"
]

for param_name in key_params_names:
    if param_name in parameters:
        p = parameters[param_name]
        print(f"{param_name}:")
        print(f"  Word: {p['word']}, Bits: {p['lsb']}-{p['msb']}")
        print(f"  Type: {p['type']}, Range: {p['range']}")
        print()
