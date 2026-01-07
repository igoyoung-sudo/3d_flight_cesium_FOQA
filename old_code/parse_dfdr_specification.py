#!/usr/bin/env python3
"""Parse DFDR specification to extract all parameter definitions"""
import xlrd
import json
import re

excel_file = "ref_document/SIL_31-6010_frame_V4_issue00.xls"

print("=== Parsing ATR 72-600 DFDR Specification ===\n")

try:
    workbook = xlrd.open_workbook(excel_file)
    sheet = workbook.sheet_by_index(0)

    # Find header row (contains "PARAMETERS NAME")
    header_row = None
    for row_idx in range(20):  # Search first 20 rows
        cell = str(sheet.cell_value(row_idx, 0))
        if "PARAMETERS NAME" in cell.upper():
            header_row = row_idx
            break

    if header_row is None:
        print("Error: Could not find header row")
        exit(1)

    print(f"Found header at row {header_row}\n")

    # Extract column indices
    headers = {}
    for col_idx in range(sheet.ncols):
        header = str(sheet.cell_value(header_row, col_idx)).strip()
        if header:
            headers[header] = col_idx
            print(f"Col {col_idx}: {header}")

    print(f"\n{len(headers)} columns found\n")
    print("="*80)

    # Parse parameters
    parameters = {}
    param_count = 0

    for row_idx in range(header_row + 1, sheet.nrows):
        try:
            # Get parameter name
            param_name = str(sheet.cell_value(row_idx, headers.get("PARAMETERS NAME", 0))).strip()
            if not param_name or param_name == "":
                continue

            # Get data type
            data_type = str(sheet.cell_value(row_idx, headers.get("TYPE", 4))).strip()

            # Get word position
            wpos_raw = str(sheet.cell_value(row_idx, headers.get("Wpos", 8))).strip()

            # Get bit positions
            wmsb_raw = sheet.cell_value(row_idx, headers.get("WMSB", 9))
            wlsb_raw = sheet.cell_value(row_idx, headers.get("WLSB", 10))

            # Get range
            range_str = str(sheet.cell_value(row_idx, headers.get("RANGE", 5))).strip()

            # Get recording rate
            rate_raw = sheet.cell_value(row_idx, headers.get("RECORDING \nRATE", 6))

            # Get subframe info
            subframe = str(sheet.cell_value(row_idx, headers.get("SubFrame", 7))).strip()

            # Parse word position (can be single or multiple)
            word_positions = []
            if wpos_raw and wpos_raw != "":
                try:
                    wpos_float = float(wpos_raw)
                    word_positions = [int(wpos_float)]
                except:
                    # Multiple words separated by dash (e.g., "15-271-527-783")
                    if '-' in wpos_raw:
                        word_positions = [int(w.strip()) for w in wpos_raw.split('-')]
                    else:
                        word_positions = [int(float(wpos_raw))]

            # Parse bit positions
            try:
                wmsb = int(float(wmsb_raw)) if wmsb_raw else 12
                wlsb = int(float(wlsb_raw)) if wlsb_raw else 1
            except:
                wmsb = 12
                wlsb = 1

            # Parse rate
            try:
                rate = float(rate_raw) if rate_raw else 1.0
            except:
                rate = 1.0

            # Store parameter definition
            if word_positions:
                parameters[param_name] = {
                    "type": data_type,
                    "word": word_positions[0] if len(word_positions) == 1 else word_positions,
                    "msb": wmsb,
                    "lsb": wlsb,
                    "range": range_str,
                    "rate": rate,
                    "subframe": subframe,
                    "row": row_idx
                }
                param_count += 1

                # Print GPS-related parameters for verification
                if any(kw in param_name.upper() for kw in ['LATIT', 'LONGIT', 'GPS']):
                    print(f"{param_name}:")
                    print(f"  Word: {word_positions}, Bits: {wlsb}-{wmsb}, Type: {data_type}, Range: {range_str}")

        except Exception as e:
            # Skip problematic rows
            continue

    print(f"\n{'='*80}")
    print(f"Parsed {param_count} parameters from specification")
    print(f"{'='*80}\n")

    # Save to JSON
    output_file = "dfdr_spec_parameters.json"
    with open(output_file, 'w') as f:
        json.dump(parameters, f, indent=2)

    print(f"Saved parameter definitions to {output_file}")

    # Print some key parameters
    print("\n=== Key Flight Parameters ===")
    key_params = [
        "LATitude 2 MSB", "LATitude 2 LSB",
        "LONGitude 2 MSB", "LONGitude 2 LSB",
        "Pitch Attitude 1", "Roll Attitude 1",
        "Magnetic Heading 1", "Pressure Altitude 1"
    ]

    for param in key_params:
        if param in parameters:
            p = parameters[param]
            print(f"\n{param}:")
            print(f"  Word: {p['word']}, Bits: {p['lsb']}-{p['msb']}")
            print(f"  Type: {p['type']}, Range: {p['range']}")

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
