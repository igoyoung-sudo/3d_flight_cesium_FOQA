#!/usr/bin/env python3
"""Analyze DFDR specification Excel file to find correct GPS word positions"""
import pandas as pd
import sys

excel_file = "ref_document/SIL_31-6010_frame_V4_issue00.xls"

print("=== ATR 72-600 DFDR Parameter Frame Analysis ===\n")

try:
    # Read Excel file (old .xls format)
    df = pd.read_excel(excel_file, sheet_name=0, engine='xlrd')

    # Display column names
    print("Available columns:")
    print(df.columns.tolist())
    print("\n" + "="*80 + "\n")

    # Search for GPS/Latitude/Longitude parameters
    keywords = ['LAT', 'LON', 'GPS', 'POSITION']

    print("Searching for GPS-related parameters...\n")

    for keyword in keywords:
        # Search in all columns
        mask = df.astype(str).apply(lambda x: x.str.contains(keyword, case=False, na=False)).any(axis=1)
        matches = df[mask]

        if not matches.empty:
            print(f"\n{'='*80}")
            print(f"Keyword: '{keyword}' - Found {len(matches)} matches")
            print(f"{'='*80}\n")
            print(matches.to_string(index=False))
            print()

    # Also try to display first 20 rows to understand structure
    print("\n" + "="*80)
    print("First 20 parameters in the frame:")
    print("="*80 + "\n")
    print(df.head(20).to_string(index=False))

except Exception as e:
    print(f"Error reading Excel file: {e}")
    sys.exit(1)
