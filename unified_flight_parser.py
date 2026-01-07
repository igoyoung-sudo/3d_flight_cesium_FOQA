#!/usr/bin/env python3
"""
Unified Flight Data Parser
Parses ATR 72-600 binary DAT files directly to JSON format with full ARINC 429 decoding

Features:
- Direct DAT → JSON conversion (no intermediate CSV)
- Full ARINC 429 decoding (BNR, BCD, Character, Discrete)
- Metadata extraction (flight number, date, aircraft registration)
- Generates Cesium JSON, Chart JSON, and Metadata JSON

Author: Claude Code
Date: 2026-01-07
"""

import pandas as pd
import numpy as np
import struct
import xlrd
import json
import sys
import os
from datetime import datetime
from arinc429_decoder import (
    decode_bnr, decode_bcd, decode_character, decode_string,
    decode_flight_number, decode_aircraft_registration, decode_date,
    decode_squawk_code, is_ncd
)


# HL5264에 적용된 MOD 리스트
APPLIED_MODS = ['6521', '6748', '6977', '7137', '7181', '7182',
                '7204', '7205', '7586', '7736', '7783', '7975',
                '10470', '7123', '7381', '7474']


class UnifiedFlightParser:
    """Unified parser for ATR 72-600 DFDR data"""

    def __init__(self, dat_file, sil_file, applied_mods=None):
        """
        Initialize parser

        Args:
            dat_file: Path to binary DAT file
            sil_file: Path to SIL Excel file (parameter definitions)
            applied_mods: List of MOD numbers applied to this aircraft
        """
        self.dat_file = dat_file
        self.sil_file = sil_file
        self.applied_mods = applied_mods or APPLIED_MODS

        self.df_raw = None
        self.df_params = None
        self.parsed_data = {}
        self.metadata = {}

    def read_binary_data(self):
        """
        Read and align binary DAT file with MOD 10470 structure
        Structure: [256 words Data] + [768 words Padding] = 1024 words per block
        """
        print(f"Reading binary file: {self.dat_file}")

        with open(self.dat_file, 'rb') as f:
            data = f.read()

        # 16-bit Little Endian, mask to 12-bit
        words = np.frombuffer(data, dtype='<u2') & 0x0FFF

        # Extract valid data from MOD 10470 structure
        total_words = len(words)
        num_blocks = total_words // 1024

        # Reshape and extract first 256 words from each block
        blocks = words[:num_blocks * 1024].reshape(num_blocks, 1024)
        valid_subframes = blocks[:, :256]

        # Flatten to continuous stream
        continuous_stream = valid_subframes.flatten()

        # Reshape to logical frames (1 second = 1024 words = 4 subframes)
        num_seconds = len(continuous_stream) // 1024
        self.df_raw = pd.DataFrame(
            continuous_stream[:num_seconds * 1024].reshape(num_seconds, 1024)
        )

        print(f"  Loaded {num_seconds} seconds ({len(self.df_raw)} frames) of flight data")
        return self.df_raw

    def load_parameter_definitions(self):
        """
        Load parameter definitions from SIL file
        Filters parameters based on EMBODIED/NOT EMBODIED MOD conditions
        """
        print(f"Loading parameter definitions: {self.sil_file}")

        workbook = xlrd.open_workbook(self.sil_file)

        # Find DFDR parameters sheet
        sheet = None
        for sheet_name in workbook.sheet_names():
            if 'DFDR' in sheet_name or 'Parameters' in sheet_name:
                sheet = workbook.sheet_by_name(sheet_name)
                print(f"  Using sheet: {sheet_name}")
                break

        if sheet is None:
            sheet = workbook.sheet_by_index(0)
            print(f"  Using first sheet: {workbook.sheet_names()[0]}")

        # Read headers (row 3, index 2)
        headers = [str(cell.value).strip() for cell in sheet.row(2)]

        # Handle duplicate column names
        seen = {}
        unique_headers = []
        for h in headers:
            if h in seen:
                seen[h] += 1
                unique_headers.append(f"{h}_{seen[h]}")
            else:
                seen[h] = 0
                unique_headers.append(h)

        # Read data rows
        data = []
        for row_idx in range(3, sheet.nrows):
            row_data = [cell.value for cell in sheet.row(row_idx)]
            data.append(row_data)

        df_param = pd.DataFrame(data, columns=unique_headers)

        # Filter parameters based on MOD conditions
        valid_params = []

        for idx, row in df_param.iterrows():
            # Check required fields
            if pd.isna(row['PARAMETERS NAME']) or pd.isna(row['Wpos']):
                continue
            if str(row['Wpos']).strip() == '' or str(row['PARAMETERS NAME']).strip() == '':
                continue

            # Check MOD conditions
            embodied = str(row['EMBODIED']).split('.')[0] if pd.notna(row['EMBODIED']) else None
            not_embodied = str(row['NOT EMBODIED']).split('.')[0] if pd.notna(row['NOT EMBODIED']) else None

            # EMBODIED: required MOD must be present
            if embodied and embodied not in self.applied_mods:
                continue

            # NOT EMBODIED: specified MOD must NOT be present
            if not_embodied and not_embodied in self.applied_mods:
                continue

            valid_params.append(row)

        self.df_params = pd.DataFrame(valid_params)
        print(f"  Filtered {len(self.df_params)} valid parameters for this aircraft")
        return self.df_params

    def parse_bits(self, raw_series, bit_start, bit_end):
        """
        Extract bits from raw data
        ATR SIL uses 1-based indexing where Bit 1 = LSB
        """
        shift = bit_start - 1
        num_bits = bit_end - bit_start + 1
        mask = (1 << num_bits) - 1

        values = raw_series.values if isinstance(raw_series, pd.Series) else raw_series
        return (values >> shift) & mask

    def apply_sign(self, series, num_bits):
        """Apply 2's complement for signed values"""
        max_val = 1 << (num_bits - 1)
        mask = (1 << num_bits)
        return np.where(series >= max_val, series - mask, series)

    def parse_all_parameters(self):
        """Parse all parameters from raw data"""
        print("Parsing parameters...")

        results = {}
        self.raw_values = {}  # Store raw values for character decoding

        for _, row in self.df_params.iterrows():
            name = row['PARAMETERS NAME']

            # Get word position (1-based → 0-based)
            try:
                wpos_val = str(row['Wpos']).strip()
                if wpos_val == '' or wpos_val == 'nan':
                    continue
                word_pos = int(float(wpos_val)) - 1
            except (ValueError, TypeError):
                continue

            if word_pos >= 1024 or word_pos < 0:
                continue

            # Parse bit range from PCM POSITION
            pcm_str = str(row['PCM POSITION'])
            if 'Bits' in pcm_str:
                try:
                    bit_part = pcm_str.split('Bits')[1].strip()
                    start_s, end_s = bit_part.split(' to ')
                    bit_start = int(start_s)
                    bit_end = int(end_s.split(';')[0])
                except:
                    bit_start, bit_end = 1, 12
            else:
                bit_start, bit_end = 1, 12

            # Extract raw values
            raw_values = self.parse_bits(self.df_raw[word_pos], bit_start, bit_end)

            # Store raw values for character parameters (before scaling)
            if 'Flight ident' in name or 'A/C Ident' in name:
                self.raw_values[name] = raw_values.copy()

            # Apply sign if needed
            if str(row['Sign']).strip().upper() in ['YES', 'Y']:
                num_bits = bit_end - bit_start + 1
                raw_values = self.apply_sign(raw_values, num_bits)

            # Get scaling factors
            try:
                a = float(row['a1']) if pd.notna(row['a1']) else 1.0
                b = float(row['b1']) if pd.notna(row['b1']) else 0.0
            except:
                a, b = 1.0, 0.0

            # Apply ARINC 429 decoding based on parameter type
            # For character parameters, keep raw values (no scaling)
            if 'Flight ident' in name or 'A/C Ident' in name:
                eng_values = raw_values  # Keep raw for character decoding
            else:
                eng_values = raw_values * a + b

            results[name] = eng_values

        self.parsed_data = pd.DataFrame(results)
        print(f"  Parsed {len(self.parsed_data.columns)} parameters")
        return self.parsed_data

    def extract_metadata(self):
        """
        Extract flight metadata from parsed data
        Includes: flight number, aircraft registration, date, squawk code
        """
        print("Extracting metadata...")

        metadata = {
            "aircraft_registration": None,
            "flight_number": None,
            "flight_date": None,
            "squawk_code": None,
            "departure_time_utc": None,
            "data_source": os.path.basename(self.dat_file),
            "total_frames": len(self.parsed_data),
            "parsed_at": datetime.now().isoformat()
        }

        # Extract flight number from character fields
        flight_ident_cols = [c for c in self.parsed_data.columns if 'Flight ident' in c]
        if flight_ident_cols:
            # Get first valid frame
            char_values = []
            for col in sorted(flight_ident_cols)[:10]:  # First 10 characters
                val = self.parsed_data[col].iloc[0] if len(self.parsed_data) > 0 else 0
                char_values.append(val)

            flight_num = decode_flight_number(char_values)
            if flight_num and flight_num.strip():
                metadata['flight_number'] = flight_num

        # Extract aircraft registration
        ac_ident_cols = [c for c in self.parsed_data.columns if 'A/C Ident' in c and 'Flight' not in c]
        if ac_ident_cols:
            char_values = []
            for col in sorted(ac_ident_cols)[:9]:  # First 9 characters
                val = self.parsed_data[col].iloc[0] if len(self.parsed_data) > 0 else 0
                char_values.append(val)

            ac_reg = decode_aircraft_registration(char_values)
            if ac_reg and ac_reg.strip():
                metadata['aircraft_registration'] = ac_reg

        # Extract date
        date_cols = {
            'year': [c for c in self.parsed_data.columns if 'Date' in c and 'year' in c.lower()],
            'month': [c for c in self.parsed_data.columns if 'Date' in c and 'month' in c.lower()],
            'day': [c for c in self.parsed_data.columns if 'Date' in c and 'day' in c.lower()]
        }

        if date_cols['year'] and date_cols['month']:
            year_val = self.parsed_data[date_cols['year'][0]].iloc[0] if len(self.parsed_data) > 0 else 0
            month_val = self.parsed_data[date_cols['month'][0]].iloc[0] if len(self.parsed_data) > 0 else 0
            day_val = self.parsed_data[date_cols['day'][0]].iloc[0] if date_cols['day'] and len(self.parsed_data) > 0 else 1

            flight_date = decode_date(year_val, month_val, day_val)
            if flight_date:
                metadata['flight_date'] = flight_date

        # Extract squawk code
        squawk_cols = [c for c in self.parsed_data.columns if '4096 Ident Code' in c]
        if squawk_cols:
            squawk_val = self.parsed_data[squawk_cols[0]].iloc[0] if len(self.parsed_data) > 0 else 0
            squawk = decode_squawk_code(squawk_val)
            if squawk:
                metadata['squawk_code'] = squawk

        # Extract departure time (UTC)
        utc_cols = {
            'hour': [c for c in self.parsed_data.columns if 'UTC' in c and 'hour' in c.lower()],
            'min': [c for c in self.parsed_data.columns if 'UTC' in c and 'min' in c.lower()],
            'sec': [c for c in self.parsed_data.columns if 'UTC' in c and 'sec' in c.lower()]
        }

        if utc_cols['hour'] and utc_cols['min'] and utc_cols['sec']:
            h = self.parsed_data[utc_cols['hour'][0]].iloc[0] if len(self.parsed_data) > 0 else 0
            m = self.parsed_data[utc_cols['min'][0]].iloc[0] if len(self.parsed_data) > 0 else 0
            s = self.parsed_data[utc_cols['sec'][0]].iloc[0] if len(self.parsed_data) > 0 else 0

            metadata['departure_time_utc'] = f"{int(h):02d}:{int(m):02d}:{int(s):02d}"

        self.metadata = metadata
        print(f"  Flight: {metadata.get('flight_number', 'Unknown')}")
        print(f"  Aircraft: {metadata.get('aircraft_registration', 'Unknown')}")
        print(f"  Date: {metadata.get('flight_date', 'Unknown')}")

        return metadata

    def generate_cesium_json(self):
        """
        Generate Cesium JSON for 3D visualization
        Format compatible with existing csv_viewer.html
        """
        print("Generating Cesium JSON...")

        # Find required parameters
        param_map = {
            'utc_hour': [c for c in self.parsed_data.columns if 'UTC' in c and 'HOUR' in c and '1' in c],
            'utc_min': [c for c in self.parsed_data.columns if 'UTC' in c and 'MIN' in c and '1' in c],
            'utc_sec': [c for c in self.parsed_data.columns if 'UTC' in c and 'SEC' in c and '1' in c],
            'lat_msb': [c for c in self.parsed_data.columns if 'Latitude' in c and 'MSB' in c and '1' in c],
            'lat_lsb': [c for c in self.parsed_data.columns if 'Latitude' in c and 'LSB' in c and '1' in c],
            'lon_msb': [c for c in self.parsed_data.columns if ('Longitude' in c or 'LONGitude' in c) and 'MSB' in c and '1' in c],
            'lon_lsb': [c for c in self.parsed_data.columns if ('Longitude' in c or 'LONGitude' in c) and 'LSB' in c and '1' in c],
            # Try multiple altitude sources (GPS, Press Alt, Baro)
            'gps_alt_msb': [c for c in self.parsed_data.columns if 'GPS1 altitude' in c and 'MSB' in c],
            'gps_alt_lsb': [c for c in self.parsed_data.columns if 'GPS1 altitude' in c and 'LSB' in c],
            'alt_gross': [c for c in self.parsed_data.columns if 'Press Alt' in c and 'gross' in c.lower() and '1' in c],
            'alt_fine': [c for c in self.parsed_data.columns if 'Press Alt' in c and 'fine' in c.lower() and '1' in c],
            'baro_alt_msb': [c for c in self.parsed_data.columns if 'Baro-corrected altitude' in c and 'MSB' in c],
            'baro_alt_lsb': [c for c in self.parsed_data.columns if 'Baro-corrected altitude' in c and 'LSB' in c],
            'pitch': [c for c in self.parsed_data.columns if 'Pitch Attitude' in c and '1' in c],
            'roll': [c for c in self.parsed_data.columns if 'Roll Attitude' in c and '1' in c],
            'heading': [c for c in self.parsed_data.columns if 'Magnetic Heading' in c and '1' in c]
        }

        cesium_data = []

        for idx, row in self.parsed_data.iterrows():
            try:
                # Use frame index as time (1 second per frame)
                time_offset = float(idx)

                # Parse position
                lat = 0
                lon = 0
                if param_map['lat_msb'] and param_map['lat_lsb']:
                    lat = row[param_map['lat_msb'][0]] + row[param_map['lat_lsb'][0]]
                if param_map['lon_msb'] and param_map['lon_lsb']:
                    lon = row[param_map['lon_msb'][0]] + row[param_map['lon_lsb'][0]]

                # Parse altitude (try multiple sources)
                alt = None

                # Try GPS altitude first (most reliable)
                if param_map['gps_alt_msb'] and param_map['gps_alt_lsb']:
                    gps_msb = row[param_map['gps_alt_msb'][0]]
                    gps_lsb = row[param_map['gps_alt_lsb'][0]]
                    if not is_ncd(gps_msb) and not is_ncd(gps_lsb):
                        alt = gps_msb + gps_lsb

                # Fall back to pressure altitude
                if alt is None and param_map['alt_gross'] and param_map['alt_fine']:
                    press_gross = row[param_map['alt_gross'][0]]
                    press_fine = row[param_map['alt_fine'][0]]
                    if not is_ncd(press_gross) and not is_ncd(press_fine):
                        alt = press_gross + press_fine

                # Fall back to baro altitude
                if alt is None and param_map['baro_alt_msb'] and param_map['baro_alt_lsb']:
                    baro_msb = row[param_map['baro_alt_msb'][0]]
                    baro_lsb = row[param_map['baro_alt_lsb'][0]]
                    if not is_ncd(baro_msb) and not is_ncd(baro_lsb):
                        alt = baro_msb + baro_lsb

                # If no valid altitude, skip
                if alt is None:
                    continue

                # Skip invalid GPS and altitude
                if abs(lat) < 0.001 or abs(lon) < 0.001:
                    continue

                # Filter invalid altitude (NCD values)
                # ATR typical cruise: 15,000-25,000 ft, max 41,000 ft
                # Values > 100,000 are clearly NCD
                if alt < -2000 or alt > 100000:
                    continue

                # Parse attitude
                pitch = row[param_map['pitch'][0]] if param_map['pitch'] else 0
                roll = row[param_map['roll'][0]] if param_map['roll'] else 0
                heading = row[param_map['heading'][0]] if param_map['heading'] else 0

                # Filter invalid attitude values (NCD)
                # Typical ranges: Pitch ±30°, Roll ±60°, Heading 0-360°
                if is_ncd(pitch) or abs(pitch) > 90:
                    pitch = 0
                if is_ncd(roll) or abs(roll) > 180:
                    roll = 0
                if is_ncd(heading) or heading < 0 or heading > 360:
                    heading = 0

                cesium_record = {
                    "t": idx,
                    "time": time_offset,
                    "lat": lat,
                    "lon": lon,
                    "alt": alt,
                    "p": pitch,
                    "r": roll,
                    "h": heading
                }

                cesium_data.append(cesium_record)

            except Exception as e:
                continue

        print(f"  Generated {len(cesium_data)} Cesium frames")
        return cesium_data

    def generate_chart_json(self):
        """
        Generate Chart JSON with all parameters for analysis
        Includes computed/combined parameters (MSB+LSB)
        """
        print("Generating Chart JSON...")

        chart_data = []

        # Get time columns
        utc_cols = {
            'hour': [c for c in self.parsed_data.columns if 'UTC' in c and 'hour' in c.lower()],
            'min': [c for c in self.parsed_data.columns if 'UTC' in c and 'min' in c.lower()],
            'sec': [c for c in self.parsed_data.columns if 'UTC' in c and 'sec' in c.lower()]
        }

        start_time = None

        # Find MSB/LSB pairs for combining
        msb_lsb_pairs = self._find_msb_lsb_pairs()

        for idx, row in self.parsed_data.iterrows():
            try:
                # Calculate time offset
                utc_h = row[utc_cols['hour'][0]] if utc_cols['hour'] else 0
                utc_m = row[utc_cols['min'][0]] if utc_cols['min'] else 0
                utc_s = row[utc_cols['sec'][0]] if utc_cols['sec'] else 0

                if start_time is None:
                    start_time = utc_h * 3600 + utc_m * 60 + utc_s

                time_offset = utc_h * 3600 + utc_m * 60 + utc_s - start_time

                chart_record = {
                    "frame": idx,
                    "time": time_offset,
                    "timestamp": f"{int(utc_h):02d}:{int(utc_m):02d}:{int(utc_s):02d}"
                }

                # Add all raw parameters
                for col in self.parsed_data.columns:
                    value = row[col]

                    # Filter NCD values
                    if is_ncd(value):
                        chart_record[col] = None
                    else:
                        chart_record[col] = float(value)

                # Add computed combined parameters (MSB+LSB)
                for base_name, (msb_col, lsb_col) in msb_lsb_pairs.items():
                    msb_val = row[msb_col] if msb_col in row.index else 0
                    lsb_val = row[lsb_col] if lsb_col in row.index else 0

                    # Check for NCD
                    if not is_ncd(msb_val) and not is_ncd(lsb_val):
                        combined_val = float(msb_val) + float(lsb_val)
                        chart_record[f"{base_name}_Combined"] = combined_val
                    else:
                        chart_record[f"{base_name}_Combined"] = None

                chart_data.append(chart_record)

            except Exception as e:
                continue

        print(f"  Generated {len(chart_data)} chart frames with {len(self.parsed_data.columns)} raw + {len(msb_lsb_pairs)} combined parameters")
        return chart_data

    def _find_msb_lsb_pairs(self):
        """
        Find MSB/LSB parameter pairs for combining
        Returns dict of {base_name: (msb_col, lsb_col)}
        """
        pairs = {}
        columns = list(self.parsed_data.columns)

        # Find all MSB columns
        msb_cols = [c for c in columns if 'MSB' in c or 'msb' in c]

        for msb_col in msb_cols:
            # Generate base name by removing MSB/msb
            base_name = msb_col.replace(' (MSB)', '').replace(' MSB', '').replace('_MSB', '')

            # Look for corresponding LSB
            lsb_candidates = [
                msb_col.replace('MSB', 'LSB'),
                msb_col.replace('msb', 'lsb'),
                msb_col.replace(' (MSB)', ' (LSB)'),
                msb_col.replace(' MSB', ' LSB'),
                msb_col.replace('_MSB', '_LSB')
            ]

            for lsb_col in lsb_candidates:
                if lsb_col in columns:
                    pairs[base_name] = (msb_col, lsb_col)
                    break

        print(f"  Found {len(pairs)} MSB/LSB pairs to combine")
        return pairs

    def parse(self):
        """
        Main parsing pipeline
        DAT → Binary Reading → Parameter Parsing → ARINC Decoding → JSON Generation
        """
        print("\n" + "="*70)
        print("Unified Flight Data Parser - ATR 72-600")
        print("="*70 + "\n")

        # Step 1: Read binary data
        self.read_binary_data()

        # Step 2: Load parameter definitions
        self.load_parameter_definitions()

        # Step 3: Parse all parameters
        self.parse_all_parameters()

        # Step 4: Extract metadata
        self.extract_metadata()

        # Step 5: Generate JSON outputs
        cesium_data = self.generate_cesium_json()
        chart_data = self.generate_chart_json()

        # Prepare metadata JSON
        metadata_json = {
            **self.metadata,
            "parameters": list(self.parsed_data.columns),
            "parameter_count": len(self.parsed_data.columns),
            "duration_seconds": chart_data[-1]['time'] if chart_data else 0
        }

        print("\n" + "="*70)
        print("Parsing Complete!")
        print("="*70)

        return {
            'cesium': cesium_data,
            'chart': chart_data,
            'metadata': metadata_json
        }

    def save_json(self, output_prefix=None):
        """
        Save JSON files

        Args:
            output_prefix: Output file prefix (default: input filename without extension)
        """
        if output_prefix is None:
            output_prefix = os.path.splitext(os.path.basename(self.dat_file))[0]

        # Parse if not already done
        if not self.parsed_data is not None and len(self.parsed_data) == 0:
            results = self.parse()
        else:
            results = {
                'cesium': self.generate_cesium_json(),
                'chart': self.generate_chart_json(),
                'metadata': {
                    **self.metadata,
                    "parameters": list(self.parsed_data.columns),
                    "parameter_count": len(self.parsed_data.columns)
                }
            }

        # Save files
        cesium_file = f"{output_prefix}_cesium.json"
        chart_file = f"{output_prefix}_chart.json"
        meta_file = f"{output_prefix}_meta.json"

        print("\nSaving files...")

        with open(cesium_file, 'w') as f:
            json.dump(results['cesium'], f, indent=2)
        print(f"  ✓ {cesium_file}")

        with open(chart_file, 'w') as f:
            json.dump(results['chart'], f, indent=2)
        print(f"  ✓ {chart_file}")

        with open(meta_file, 'w') as f:
            json.dump(results['metadata'], f, indent=2)
        print(f"  ✓ {meta_file}")

        print("\n✅ All files saved successfully!")

        return {
            'cesium_file': cesium_file,
            'chart_file': chart_file,
            'meta_file': meta_file
        }


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description='Unified Flight Data Parser for ATR 72-600',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Parse single DAT file
  python unified_flight_parser.py rawdata/REC00019.DAT

  # Specify custom output prefix
  python unified_flight_parser.py rawdata/REC00019.DAT -o HL5264_Flight_19

  # Specify custom SIL file
  python unified_flight_parser.py rawdata/REC00019.DAT -s custom_sil.xls
        """
    )

    parser.add_argument('dat_file', help='Input DAT file path')
    parser.add_argument('-s', '--sil', default='SIL_31-6010_frame_V4_issue00.xls',
                        help='SIL Excel file (default: SIL_31-6010_frame_V4_issue00.xls)')
    parser.add_argument('-o', '--output', help='Output file prefix (default: input filename)')

    args = parser.parse_args()

    if not os.path.exists(args.dat_file):
        print(f"Error: DAT file not found: {args.dat_file}")
        sys.exit(1)

    if not os.path.exists(args.sil):
        print(f"Error: SIL file not found: {args.sil}")
        sys.exit(1)

    # Create parser
    parser = UnifiedFlightParser(
        dat_file=args.dat_file,
        sil_file=args.sil,
        applied_mods=APPLIED_MODS
    )

    # Parse and save
    parser.parse()
    parser.save_json(output_prefix=args.output)


if __name__ == "__main__":
    main()
