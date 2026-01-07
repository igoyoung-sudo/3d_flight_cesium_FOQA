#!/usr/bin/env python3
"""Universal DFDR Parser - Extract all parameters from RE.DAT based on specification"""
import numpy as np
import json
import sys

class UniversalDFDRParser:
    def __init__(self, spec_file="dfdr_spec_parameters.json"):
        """Initialize parser with parameter specifications"""
        with open(spec_file, 'r') as f:
            self.spec = json.load(f)
        print(f"Loaded {len(self.spec)} parameter definitions")

    def extract_bits(self, word, msb, lsb):
        """Extract specific bit range from 12-bit word"""
        if msb < lsb or lsb < 1 or msb > 12:
            return 0

        # Create mask for bit range
        num_bits = msb - lsb + 1
        mask = ((1 << num_bits) - 1) << (lsb - 1)
        value = (word & mask) >> (lsb - 1)

        return value

    def get_bnr_value(self, word, msb, lsb, range_str):
        """Extract BNR (Binary Number Representation) value with proper scaling"""
        raw_value = self.extract_bits(word, msb, lsb)
        num_bits = msb - lsb + 1

        # Check for signed value (MSB of extracted value)
        if raw_value & (1 << (num_bits - 1)):
            raw_value -= (1 << num_bits)

        # Parse range string to get scale factor
        scale = self.parse_range_scale(range_str, num_bits)

        return raw_value * scale

    def parse_range_scale(self, range_str, num_bits):
        """Calculate scale factor from range string"""
        try:
            # Parse "X to Y unit" format
            parts = range_str.replace('to', ' ').replace('+', '').replace('-', ' ').split()
            numbers = [float(p) for p in parts if self.is_number(p)]

            if len(numbers) >= 2:
                min_val = min(numbers)
                max_val = max(numbers)
                # For signed values: scale = range / (2^(n-1))
                # For unsigned: scale = range / (2^n)
                if min_val < 0:
                    scale = (max_val - min_val) / (1 << num_bits)
                else:
                    scale = max_val / ((1 << num_bits) - 1)
                return scale
            elif len(numbers) == 1:
                # Single number (max value for unsigned)
                return numbers[0] / ((1 << num_bits) - 1)
        except:
            pass

        # Default scale (raw value)
        return 1.0

    def is_number(self, s):
        """Check if string is a number"""
        try:
            float(s)
            return True
        except:
            return False

    def parse_parameter(self, frame, param_name):
        """Extract specific parameter from frame data"""
        if param_name not in self.spec:
            return None

        param = self.spec[param_name]
        word_pos = param['word']

        # Handle single word or multiple words
        if isinstance(word_pos, list):
            # For multi-word parameters, use first word for now
            word_pos = word_pos[0]

        if word_pos < 1 or word_pos > len(frame):
            return None

        word = frame[word_pos - 1]
        param_type = param['type']

        if param_type == 'BNR':
            return self.get_bnr_value(word, param['msb'], param['lsb'], param['range'])
        else:
            # For discrete/other types, return raw bits
            return self.extract_bits(word, param['msb'], param['lsb'])

    def parse_gps_coordinate(self, frame, msb_param, lsb_param):
        """Parse GPS coordinate from MSB+LSB parameters"""
        msb_value = self.parse_parameter(frame, msb_param)
        lsb_value = self.parse_parameter(frame, lsb_param)

        if msb_value is None or lsb_value is None:
            return 0.0

        return msb_value + lsb_value

    def parse_frame(self, frame, param_list=None):
        """Parse entire frame or specific parameters"""
        result = {}

        if param_list is None:
            # Parse all parameters (warning: slow!)
            param_list = self.spec.keys()

        for param_name in param_list:
            value = self.parse_parameter(frame, param_name)
            if value is not None:
                result[param_name] = value

        return result

    def parse_file(self, filename, output_file=None, frame_limit=None):
        """Parse entire RE.DAT file"""
        print(f"\nReading {filename}...")

        # Read binary data
        raw_data = np.fromfile(filename, dtype='<u2') & 0x0FFF

        # Find sync words
        sync_indices = np.where(raw_data == 0x247)[0]
        print(f"Found {len(sync_indices)} frames")

        if frame_limit:
            sync_indices = sync_indices[:frame_limit]
            print(f"Processing first {frame_limit} frames")

        # Key parameters to extract
        key_params = {
            # GPS coordinates (testing multiple sources)
            'gps1_lat': ('LATitude 1 MSB', 'LATitude 1 LSB'),
            'gps1_lon': ('LONGitude 1 MSB', 'LONGitude 1 LSB'),
            'gps2_lat': ('LATitude 2 MSB', 'LATitude 2 LSB'),
            'gps2_lon': ('LONGitude 2 MSB', 'LONGitude 2 LSB'),

            # Altitude
            'alt_gps1': ('GPS1 altitude (MSB)', 'GPS1 altitude (LSB)'),
            'alt_gps2': ('GPS2 altitude (MSB)', 'GPS2 altitude (LSB)'),
            'alt_press': 'Pressure Altitude 1',

            # Attitude
            'pitch': 'Pitch Attitude 1',
            'roll': 'Roll Attitude 1',
            'heading': 'Magnetic Heading 1',

            # Speed
            'ias': 'Computed Airspeed 1',
            'gs_gps1': 'Ground Speed 1',
            'gs_gps2': 'Ground Speed 2',

            # Vertical speed
            'vs': 'Inertial Vertical Speed 1'
        }

        flight_data = []

        for idx, sync_idx in enumerate(sync_indices):
            frame = raw_data[sync_idx : sync_idx + 1024]

            record = {'t': idx}

            # Parse GPS coordinates
            record['gps1_lat'] = self.parse_gps_coordinate(frame, *key_params['gps1_lat'])
            record['gps1_lon'] = self.parse_gps_coordinate(frame, *key_params['gps1_lon'])
            record['gps2_lat'] = self.parse_gps_coordinate(frame, *key_params['gps2_lat'])
            record['gps2_lon'] = self.parse_gps_coordinate(frame, *key_params['gps2_lon'])

            # Parse altitudes
            record['alt_gps1'] = self.parse_gps_coordinate(frame, *key_params['alt_gps1'])
            record['alt_gps2'] = self.parse_gps_coordinate(frame, *key_params['alt_gps2'])
            record['alt_press'] = self.parse_parameter(frame, key_params['alt_press'])

            # Parse attitude
            record['pitch'] = self.parse_parameter(frame, key_params['pitch'])
            record['roll'] = self.parse_parameter(frame, key_params['roll'])
            record['heading'] = self.parse_parameter(frame, key_params['heading'])

            # Parse speeds
            record['ias'] = self.parse_parameter(frame, key_params['ias'])
            record['gs_gps1'] = self.parse_parameter(frame, key_params['gs_gps1'])
            record['gs_gps2'] = self.parse_parameter(frame, key_params['gs_gps2'])
            record['vs'] = self.parse_parameter(frame, key_params['vs'])

            flight_data.append(record)

            if (idx + 1) % 100 == 0:
                print(f"  Processed {idx + 1}/{len(sync_indices)} frames...")

        print(f"\nParsed {len(flight_data)} frames")

        # Save to JSON
        if output_file:
            with open(output_file, 'w') as f:
                json.dump(flight_data, f, indent=2)
            print(f"Saved to {output_file}")

        return flight_data


if __name__ == "__main__":
    parser = UniversalDFDRParser()

    # Parse first 10 frames for testing
    print("\n" + "="*80)
    print("Testing parser with first 10 frames")
    print("="*80)

    data = parser.parse_file("RE.DAT", output_file="RE_universal_test.json", frame_limit=10)

    # Display results
    print("\n" + "="*80)
    print("First 3 frames - GPS comparison:")
    print("="*80)

    for i in range(min(3, len(data))):
        record = data[i]
        print(f"\nFrame {i}:")
        print(f"  GPS1: Lat={record['gps1_lat']:.6f}°, Lon={record['gps1_lon']:.6f}°")
        print(f"  GPS2: Lat={record['gps2_lat']:.6f}°, Lon={record['gps2_lon']:.6f}°")
        print(f"  Altitude (Press): {record['alt_press']:.1f} ft")
        print(f"  Attitude: Pitch={record['pitch']:.2f}°, Roll={record['roll']:.2f}°, Hdg={record['heading']:.1f}°")

    print("\n" + "="*80)
    print("Expected Toulouse coordinates: Lat ≈ 43.59°, Lon ≈ 1.32°")
    print("="*80)
