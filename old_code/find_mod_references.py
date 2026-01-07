#!/usr/bin/env python3
"""Find how MOD numbers are referenced in the Excel file"""
import xlrd

excel_file = "ref_document/SIL_31-6010_frame_V4_issue00.xls"
workbook = xlrd.open_workbook(excel_file)
sheet = workbook.sheet_by_index(0)

mod_numbers = [6521, 6748, 6977, 7123, 7137, 7181, 7182, 7204, 7205, 7474, 7586, 7736, 7783, 7975, 10470]

print("Searching for MOD number references in Excel...\n")
print("="*100)

matches = {}

for row_idx in range(sheet.nrows):
    row_text = ' '.join([str(sheet.cell_value(row_idx, col)) for col in range(min(20, sheet.ncols))])

    for mod_num in mod_numbers:
        mod_str = str(mod_num)

        if mod_str in row_text:
            if row_idx not in matches:
                matches[row_idx] = []
            matches[row_idx].append(mod_num)

print(f"Found {len(matches)} rows mentioning MOD numbers\n")

# Print first 20 matches
for i, (row_idx, mods) in enumerate(list(matches.items())[:20]):
    print(f"\nRow {row_idx}: MOD {mods}")
    print(f"  Parameter: {sheet.cell_value(row_idx, 0)}")
    print(f"  Full row text (first 200 chars):")

    row_text = ' | '.join([str(sheet.cell_value(row_idx, col))[:30] for col in range(min(15, sheet.ncols))])
    print(f"  {row_text[:200]}")

# Check specific known parameters
print("\n" + "="*100)
print("Checking known parameters that use MOD numbers:")
print("="*100 + "\n")

known_params = [
    ("Pressure Altitude 1", "MOD 7975"),
    ("Pitch Attitude 1", "MOD 10470"),
    ("Roll Attitude 1", "MOD 10470"),
    ("Magnetic Heading 1", "MOD 10470")
]

for param_name, expected_mod in known_params:
    print(f"\nSearching for: {param_name} ({expected_mod})")

    for row_idx in range(sheet.nrows):
        cell_val = str(sheet.cell_value(row_idx, 0))

        if param_name.upper() in cell_val.upper():
            print(f"  Found at row {row_idx}")
            print(f"  Parameter name: {cell_val}")

            # Print all columns for this row
            for col_idx in range(min(20, sheet.ncols)):
                col_val = str(sheet.cell_value(row_idx, col_idx))
                if col_val and col_val.strip() != "":
                    print(f"    Col {col_idx}: {col_val[:50]}")
            break
