#!/usr/bin/env python3
"""
CSV Flight Data Parser
Parses HL5264 CSV flight data files and converts to JSON format for Cesium viewer
Also generates full parameter data for charting
"""

import csv
import json
import sys
import os
from datetime import datetime, timedelta

def is_valid_value(value, min_val=-10000, max_val=10000):
    """Check if value is valid (not NCD/invalid marker like 5759)"""
    try:
        v = float(value)
        # Check for known invalid patterns
        if 5600 <= v <= 5800 and abs(v - 5760) < 200:
            return False
        return min_val <= v <= max_val
    except:
        return False

def parse_csv_flight_data(csv_file):
    """
    Parse CSV flight data file
    Returns: tuple of (cesium_data, chart_data, metadata)
    """

    print(f"Parsing {csv_file}...")

    with open(csv_file, 'r') as f:
        reader = csv.reader(f)
        headers = list(next(reader))

        # Key parameter indices
        # Time
        UTC_HOUR_1 = 2
        UTC_MIN_1 = 4
        UTC_SEC_1 = 5

        # Position
        LAT_LSB_1 = 571
        LAT_MSB_1 = 572
        LON_LSB_1 = 566
        LON_MSB_1 = 567

        # Altitude
        ALT_FINE_1 = 9
        ALT_GROSS_1 = 617

        # Attitude (trying IRS data)
        ROLL_1 = 828  # IRS_ROLL_ANGLE1
        PITCH_1 = 532  # IRS_PITCH_ANGLE1
        HEADING_1 = 889  # Magnetic Heading 1

        # Alternative attitude
        PITCH_ATT_1 = 784  # Pitch Attitude 1
        ROLL_ATT_1 = 605  # Roll Attitude 1

        cesium_data = []
        chart_data = []

        start_time = None
        frame_count = 0

        for row_idx, row in enumerate(reader):
            if len(row) < max(LAT_MSB_1, LON_MSB_1, ALT_GROSS_1, HEADING_1):
                continue

            try:
                # Parse time
                utc_h = float(row[UTC_HOUR_1]) if row[UTC_HOUR_1] else 0
                utc_m = float(row[UTC_MIN_1]) if row[UTC_MIN_1] else 0
                utc_s = float(row[UTC_SEC_1]) if row[UTC_SEC_1] else 0

                if start_time is None:
                    start_time = utc_h * 3600 + utc_m * 60 + utc_s

                # Time offset in seconds
                current_time = utc_h * 3600 + utc_m * 60 + utc_s
                time_offset = current_time - start_time

                # Parse GPS position
                lat_msb = float(row[LAT_MSB_1]) if row[LAT_MSB_1] else 0
                lat_lsb = float(row[LAT_LSB_1]) if row[LAT_LSB_1] else 0
                lat = lat_msb + lat_lsb

                lon_msb = float(row[LON_MSB_1]) if row[LON_MSB_1] else 0
                lon_lsb = float(row[LON_LSB_1]) if row[LON_LSB_1] else 0
                lon = lon_msb + lon_lsb

                # Parse altitude (feet)
                alt_gross = float(row[ALT_GROSS_1]) if row[ALT_GROSS_1] else 0
                alt_fine = float(row[ALT_FINE_1]) if row[ALT_FINE_1] else 0
                alt = alt_gross + alt_fine

                # Skip invalid GPS data
                if abs(lat) < 0.001 or abs(lon) < 0.001:
                    continue
                if alt < -500:  # Invalid altitude
                    continue

                # Parse attitude - try IRS first, then fallback
                roll = 0.0
                pitch = 0.0
                heading = 0.0

                # Try IRS roll
                if row[ROLL_1] and is_valid_value(row[ROLL_1], -180, 180):
                    roll = float(row[ROLL_1])
                elif row[ROLL_ATT_1] and is_valid_value(row[ROLL_ATT_1], -180, 180):
                    roll = float(row[ROLL_ATT_1])

                # Try IRS pitch
                if row[PITCH_1] and is_valid_value(row[PITCH_1], -90, 90):
                    pitch = float(row[PITCH_1])
                elif row[PITCH_ATT_1] and is_valid_value(row[PITCH_ATT_1], -90, 90):
                    pitch = float(row[PITCH_ATT_1])

                # Heading
                if row[HEADING_1] and is_valid_value(row[HEADING_1], 0, 360):
                    heading = float(row[HEADING_1])

                # Create Cesium record (compatible with existing viewer)
                cesium_record = {
                    "t": frame_count,
                    "time": time_offset,  # seconds from start
                    "lat": lat,
                    "lon": lon,
                    "alt": alt,  # feet
                    "p": pitch,
                    "r": roll,
                    "h": heading
                }
                cesium_data.append(cesium_record)

                # Create full chart record with all parameters
                chart_record = {
                    "frame": frame_count,
                    "time": time_offset,
                    "timestamp": f"{int(utc_h):02d}:{int(utc_m):02d}:{int(utc_s):02d}"
                }

                # Add all parameters from CSV
                for i, value in enumerate(row):
                    if i < len(headers):
                        param_name = headers[i].strip()
                        try:
                            # Try to convert to number
                            chart_record[param_name] = float(value) if value else None
                        except:
                            # Keep as string if not a number
                            chart_record[param_name] = value if value else None

                chart_data.append(chart_record)
                frame_count += 1

            except Exception as e:
                print(f"Warning: Error parsing row {row_idx + 2}: {e}")
                continue

        metadata = {
            "source_file": os.path.basename(csv_file),
            "total_frames": frame_count,
            "parameters": headers,
            "parameter_count": len(headers),
            "duration_seconds": time_offset if frame_count > 0 else 0,
            "parsed_at": datetime.now().isoformat()
        }

        print(f"  Parsed {frame_count} frames")
        print(f"  Duration: {time_offset:.1f} seconds")

        return cesium_data, chart_data, metadata


def main():
    """Main entry point"""

    if len(sys.argv) > 1:
        csv_files = sys.argv[1:]
    else:
        # Find all HL5264 CSV files
        csv_files = [f for f in os.listdir('.') if f.startswith('HL5264_Flight_Data_REC') and f.endswith('.csv')]

    if not csv_files:
        print("No CSV files found!")
        print("Usage: python parse_csv_flight.py [csv_file1] [csv_file2] ...")
        sys.exit(1)

    all_cesium_data = []
    all_chart_data = []
    all_metadata = []

    for csv_file in sorted(csv_files):
        if not os.path.exists(csv_file):
            print(f"File not found: {csv_file}")
            continue

        cesium_data, chart_data, metadata = parse_csv_flight_data(csv_file)

        # Save individual outputs
        base_name = os.path.splitext(csv_file)[0]

        # Cesium JSON (for 3D viewer)
        cesium_file = f"{base_name}_cesium.json"
        with open(cesium_file, 'w') as f:
            json.dump(cesium_data, f, indent=2)
        print(f"  Saved: {cesium_file}")

        # Chart JSON (full parameters for analysis)
        chart_file = f"{base_name}_chart.json"
        with open(chart_file, 'w') as f:
            json.dump(chart_data, f, indent=2)
        print(f"  Saved: {chart_file}")

        # Metadata
        meta_file = f"{base_name}_meta.json"
        with open(meta_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        print(f"  Saved: {meta_file}")

        all_cesium_data.extend(cesium_data)
        all_chart_data.extend(chart_data)
        all_metadata.append(metadata)

    # Save combined output
    if len(csv_files) > 1:
        print("\nCreating combined files...")

        with open('HL5264_combined_cesium.json', 'w') as f:
            json.dump(all_cesium_data, f, indent=2)
        print("  Saved: HL5264_combined_cesium.json")

        with open('HL5264_combined_chart.json', 'w') as f:
            json.dump(all_chart_data, f, indent=2)
        print("  Saved: HL5264_combined_chart.json")

        with open('HL5264_combined_meta.json', 'w') as f:
            json.dump({
                "files": all_metadata,
                "total_frames": sum(m["total_frames"] for m in all_metadata),
                "total_duration": sum(m["duration_seconds"] for m in all_metadata)
            }, f, indent=2)
        print("  Saved: HL5264_combined_meta.json")

    print("\n✓ Parsing complete!")
    print(f"Total frames: {len(all_cesium_data)}")


if __name__ == "__main__":
    main()
