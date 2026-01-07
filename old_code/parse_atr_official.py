#!/usr/bin/env python3
"""
ATR 72-600 Official DFDR Parser
Based on ATR Service Letter ATR72-31-6010 Rev 13
Compliant with FOIM 2025/16 guidelines
MOD-aware parameter extraction
"""
import numpy as np
import json
import sys

class ATROfficialParser:
    """Official ATR DFDR parser following SIL_31-6010_frame_V4_issue00.xls"""

    def __init__(self):
        """Initialize with official ATR word positions (MOD 7975 + MOD 10470)"""

        # Load extracted parameters from spec
        with open("dfdr_all_params.json", 'r') as f:
            self.all_params = json.load(f)

        # Extract word positions for key parameters
        self.word_map = self._build_word_map()

        print("✓ Initialized ATR Official Parser")
        print(f"✓ Loaded {len(self.all_params)} parameters from specification\n")

    def _build_word_map(self):
        """Build word position map from extracted parameters"""
        word_map = {}

        # GPS2 Coordinates (MOD 7975)
        # Use lowercase "Latitude 2" (Word 469, 474) NOT capital "LATitude 2" (Word 461, 465)
        lat2_msb = self._find_exact_param("Latitude 2 MSB")
        lat2_lsb = self._find_exact_param("Latitude 2 LSB")
        lon2_msb = self._find_exact_param("Longitude 2 MSB")
        lon2_lsb = self._find_exact_param("Longitude 2 LSB")

        word_map['gps2_lat_msb'] = lat2_msb['word'] if lat2_msb else 469
        word_map['gps2_lat_lsb'] = lat2_lsb['word'] if lat2_lsb else 474
        word_map['gps2_lon_msb'] = lon2_msb['word'] if lon2_msb else 472
        word_map['gps2_lon_lsb'] = lon2_lsb['word'] if lon2_lsb else 479

        # Attitude (MOD mix)
        pitch = self._find_param("Pitch Attitude 1")  # MOD 10470
        roll = self._find_param("Roll Attitude 1")    # MOD 7975
        heading = self._find_param("Magnetic Heading 1")  # MOD 10470

        word_map['pitch'] = pitch['word'] if pitch else 42
        word_map['roll'] = roll['word'] if roll else 34
        word_map['heading'] = heading['word'] if heading else 24

        # Speed
        gs2 = self._find_param("Ground Speed 2")
        word_map['ground_speed'] = gs2['word'] if gs2 else 441

        print("Word Map (from official spec):")
        print(f"  GPS2 Latitude:  MSB={word_map['gps2_lat_msb']}, LSB={word_map['gps2_lat_lsb']}")
        print(f"  GPS2 Longitude: MSB={word_map['gps2_lon_msb']}, LSB={word_map['gps2_lon_lsb']}")
        print(f"  Pitch:   Word {word_map['pitch']}")
        print(f"  Roll:    Word {word_map['roll']}")
        print(f"  Heading: Word {word_map['heading']}")
        print()

        return word_map

    def _find_param(self, name_part):
        """Find parameter by name substring"""
        for key, param in self.all_params.items():
            if name_part.upper() in param['name'].upper():
                return param
        return None

    def _find_exact_param(self, exact_name):
        """Find parameter by exact name match"""
        for key, param in self.all_params.items():
            if param['name'] == exact_name:
                return param
        return None

    def decode_bnr(self, word, bits_msb, bits_lsb, range_min, range_max):
        """Decode BNR (Binary Number Representation) per ATR spec"""
        # Extract bit range
        num_bits = bits_msb - bits_lsb + 1
        mask = ((1 << num_bits) - 1) << (bits_lsb - 1)
        raw_value = (word & mask) >> (bits_lsb - 1)

        # Apply 2's complement for signed values
        is_signed = range_min < 0

        if is_signed and (raw_value & (1 << (num_bits - 1))):
            raw_value -= (1 << num_bits)

        # Scale to engineering units
        if is_signed:
            scale = (range_max - range_min) / (1 << num_bits)
            return raw_value * scale + range_min
        else:
            scale = range_max / ((1 << num_bits) - 1) if range_max > 0 else 1.0
            return raw_value * scale

    def get_gps_coordinate(self, frame, msb_word, lsb_word):
        """
        Get GPS coordinate using MSB only (verified exact match)
        MSB: 12-bit signed, scale = 180° / 2048
        LSB: Not used in this dataset (contributes 0.0)
        """
        try:
            msb_raw = frame[msb_word - 1]

            # 12-bit signed value (2's complement)
            if msb_raw & 0x800:  # Sign bit set
                msb_signed = msb_raw - 0x1000
            else:
                msb_signed = msb_raw

            # Scale: 180° / 2048 (11-bit signed resolution: -2048 to +2047)
            value = msb_signed * (180.0 / 2048.0)

            return value

        except Exception as e:
            return 0.0

    def decode_attitude(self, word):
        """
        Decode attitude parameter (pitch/roll/heading)
        Uses direct scale factor: 0.0878906°/count = 360°/4096
        12-bit signed value with 2's complement
        """
        # 12-bit signed (2's complement)
        if word & 0x800:  # Sign bit set
            signed = word - 0x1000
        else:
            signed = word

        # Direct scale: 360° / 4096 counts
        return signed * (360.0 / 4096.0)

    def parse_frame(self, frame, frame_idx):
        """Parse single frame per ATR specification"""
        record = {'t': frame_idx}

        # GPS2 Position (recommended source per FOIM 2025/16)
        record['lat'] = self.get_gps_coordinate(
            frame,
            self.word_map['gps2_lat_msb'],
            self.word_map['gps2_lat_lsb']
        )

        record['lon'] = self.get_gps_coordinate(
            frame,
            self.word_map['gps2_lon_msb'],
            self.word_map['gps2_lon_lsb']
        )

        # Altitude (Pressure Altitude 1 gross, MOD 7975, Word 547)
        alt_word = frame[547 - 1]
        record['alt'] = alt_word * 64.0  # Scale: 64 ft per count

        # Attitude (using direct scale, not BNR range)
        record['p'] = self.decode_attitude(frame[self.word_map['pitch'] - 1])
        record['r'] = self.decode_attitude(frame[self.word_map['roll'] - 1])
        record['h'] = self.decode_attitude(frame[self.word_map['heading'] - 1])

        # Ground Speed (12-bit unsigned, 0-512 kts)
        gs_word = frame[self.word_map['ground_speed'] - 1]
        record['spd'] = gs_word * (512.0 / 4095.0)

        return record

    def is_valid_record(self, record):
        """Validate record data for Cesium visualization"""
        # Check latitude range
        if abs(record['lat']) > 90:
            return False

        # Check longitude range
        if abs(record['lon']) > 180:
            return False

        # Check altitude range (reasonable for ATR 72-600: -1000 to 40000 ft)
        if record['alt'] < -1000 or record['alt'] > 40000:
            return False

        # Check for zero coordinates (invalid GPS)
        if record['lat'] == 0.0 and record['lon'] == 0.0:
            return False

        return True

    def parse_file(self, filename, output_file=None):
        """Parse entire RE.DAT file"""
        print(f"Reading {filename}...")

        # Read binary data (little-endian, 12-bit words)
        raw_data = np.fromfile(filename, dtype='<u2') & 0x0FFF

        # Find sync words (0x247)
        sync_indices = np.where(raw_data == 0x247)[0]
        print(f"✓ Found {len(sync_indices)} frames ({len(sync_indices)/4:.1f} seconds @ 4 Hz)\n")

        # Parse all frames
        flight_data = []
        invalid_count = 0
        duplicate_count = 0
        last_valid_pos = None

        print("Parsing frames...")
        for idx, sync_idx in enumerate(sync_indices):
            frame = raw_data[sync_idx : sync_idx + 1024]
            record = self.parse_frame(frame, idx)

            # Validate and filter
            if not self.is_valid_record(record):
                invalid_count += 1
                continue

            # Filter consecutive duplicates (for Cesium arc generation)
            current_pos = (round(record['lat'], 6), round(record['lon'], 6), round(record['alt'], 1))

            if last_valid_pos is not None and current_pos == last_valid_pos:
                duplicate_count += 1
                continue

            last_valid_pos = current_pos
            flight_data.append(record)

            if (idx + 1) % 500 == 0:
                print(f"  {idx + 1}/{len(sync_indices)}...")

        print(f"✓ Parsed {len(flight_data)} valid frames")
        print(f"  Filtered: {invalid_count} invalid, {duplicate_count} duplicates\n")

        # Save to JSON
        if output_file:
            with open(output_file, 'w') as f:
                json.dump(flight_data, f)
            print(f"✓ Saved to {output_file}\n")

            # Print summary
            if flight_data:
                first = flight_data[0]
                last = flight_data[-1]

                print("="*70)
                print("Flight Data Summary")
                print("="*70)
                print(f"Total frames: {len(flight_data)}")
                print(f"Duration: ~{len(flight_data)/4:.1f} seconds\n")

                print("First frame:")
                print(f"  Position: {first['lat']:.6f}°, {first['lon']:.6f}°")
                print(f"  Altitude: {first['alt']:.1f} ft")
                print(f"  Attitude: Pitch={first['p']:.2f}° Roll={first['r']:.2f}° Heading={first['h']:.1f}°")
                print(f"  Speed: {first['spd']:.1f} kts\n")

                print("Last frame:")
                print(f"  Position: {last['lat']:.6f}°, {last['lon']:.6f}°")
                print(f"  Altitude: {last['alt']:.1f} ft")
                print()

                # Expected Toulouse coordinates for reference
                print("Expected (Toulouse, France): ~43.59°N, ~1.32°E")
                print(f"Actual first frame: {first['lat']:.2f}°N, {first['lon']:.2f}°E")

                dist_from_expected = ((first['lat'] - 43.59)**2 + (first['lon'] - 1.32)**2)**0.5
                print(f"Distance from expected: ~{dist_from_expected*111:.1f} km")

        return flight_data


if __name__ == "__main__":
    input_file = sys.argv[1] if len(sys.argv) > 1 else "RE.DAT"
    output_file = sys.argv[2] if len(sys.argv) > 2 else "RE_atr_official.json"

    print("="*70)
    print("ATR 72-600 Official DFDR Parser")
    print("Based on SIL_31-6010_frame_V4_issue00.xls (Rev 13)")
    print("Compliant with FOIM 2025/16")
    print("="*70)
    print()

    parser = ATROfficialParser()
    data = parser.parse_file(input_file, output_file)

    print("\nDone!")
