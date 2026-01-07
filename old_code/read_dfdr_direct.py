#!/usr/bin/env python3
"""Read DFDR spec using xlrd directly"""
import xlrd
import sys

excel_file = "ref_document/SIL_31-6010_frame_V4_issue00.xls"

print("=== ATR 72-600 DFDR Parameter Frame Analysis ===\n")

try:
    # Open workbook
    workbook = xlrd.open_workbook(excel_file)
    sheet = workbook.sheet_by_index(0)

    print(f"Sheet name: {sheet.name}")
    print(f"Rows: {sheet.nrows}, Columns: {sheet.ncols}\n")

    # Print header row
    print("Header row:")
    headers = [str(sheet.cell_value(0, col)) for col in range(sheet.ncols)]
    for i, header in enumerate(headers):
        print(f"  Col {i}: {header}")

    print("\n" + "="*100)
    print("Searching for GPS/LAT/LON parameters...")
    print("="*100 + "\n")

    # Search for GPS-related parameters
    keywords = ['LAT', 'LON', 'GPS', 'POSITION', 'LATITUDE', 'LONGITUDE']

    matches = []
    for row_idx in range(sheet.nrows):
        row_text = ' '.join([str(sheet.cell_value(row_idx, col)) for col in range(sheet.ncols)])

        for keyword in keywords:
            if keyword.upper() in row_text.upper():
                matches.append(row_idx)
                break

    print(f"Found {len(matches)} matching rows:\n")

    for row_idx in matches:
        print(f"Row {row_idx}:")
        for col_idx in range(min(10, sheet.ncols)):  # First 10 columns
            value = sheet.cell_value(row_idx, col_idx)
            if value:
                print(f"  {headers[col_idx] if col_idx < len(headers) else f'Col{col_idx}'}: {value}")
        print()

    # Also print first 30 rows to understand structure
    print("\n" + "="*100)
    print("First 30 parameters:")
    print("="*100 + "\n")

    for row_idx in range(1, min(31, sheet.nrows)):
        row_data = [str(sheet.cell_value(row_idx, col)) for col in range(min(8, sheet.ncols))]
        print(f"Row {row_idx}: " + " | ".join(row_data[:5]))

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
