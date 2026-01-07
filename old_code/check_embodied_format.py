#!/usr/bin/env python3
"""Check format of EMBODIED column in spec"""
import xlrd

excel_file = "ref_document/SIL_31-6010_frame_V4_issue00.xls"
workbook = xlrd.open_workbook(excel_file)
sheet = workbook.sheet_by_index(0)

# Find header
header_row = 2

headers = {}
for col_idx in range(sheet.ncols):
    header = str(sheet.cell_value(header_row, col_idx)).strip()
    if header:
        headers[header] = col_idx

print(f"EMBODIED column index: {headers.get('EMBODIED')}")
print(f"NOT EMBODIED column index: {headers.get('NOT EMBODIED')}\n")

print("Sample rows with their EMBODIED status:\n")
print("="*100)

# Print first 50 parameters with their embodied status
for row_idx in range(header_row + 1, min(header_row + 51, sheet.nrows)):
    param_name = str(sheet.cell_value(row_idx, 0)).strip()
    embodied = str(sheet.cell_value(row_idx, headers.get('EMBODIED', 17)))
    not_embodied = str(sheet.cell_value(row_idx, headers.get('NOT EMBODIED', 18)))

    if param_name:
        print(f"Row {row_idx}: {param_name[:40]:<40}")
        print(f"  EMBODIED: '{embodied}'")
        print(f"  NOT EMBODIED: '{not_embodied}'")
        print()
