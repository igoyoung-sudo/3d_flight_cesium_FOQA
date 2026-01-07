#!/usr/bin/env python3
"""Brute force search for GPS word positions that match RE_sim.json coordinates"""
import numpy as np

# Target coordinates from RE_sim.json
TARGET_LAT = 43.59375
TARGET_LON = 1.318359375

def test_24bit_gps(frame, msb_word, lsb_word, max_degrees):
    """Test 24-bit GPS encoding (MSB 12-bit + LSB 12-bit)"""
    try:
        if msb_word < 1 or lsb_word < 1 or msb_word > len(frame) or lsb_word > len(frame):
            return None

        msb = frame[msb_word - 1]
        lsb = frame[lsb_word - 1]

        # 24-bit combination
        combined = (msb << 12) | lsb

        # 2's complement for signed value
        if combined >= (1 << 23):
            combined -= (1 << 24)

        # Scale
        value = combined * (max_degrees / (1 << 23))
        return value
    except:
        return None

def test_bnr_msb_lsb(frame, msb_word, lsb_word, msb_range, lsb_range):
    """Test separate MSB+LSB BNR encoding"""
    try:
        if msb_word < 1 or lsb_word < 1 or msb_word > len(frame) or lsb_word > len(frame):
            return None

        msb_raw = frame[msb_word - 1]
        lsb_raw = frame[lsb_word - 1]

        # MSB: 12-bit signed
        if msb_raw & 0x800:
            msb_raw -= 0x1000
        msb_value = msb_raw * (msb_range / (1 << 11))

        # LSB: 9-bit or 11-bit unsigned (fractional part)
        # Try both 9-bit and 11-bit
        for lsb_bits in [9, 11, 12]:
            lsb_mask = (1 << lsb_bits) - 1
            lsb_val = lsb_raw & lsb_mask
            lsb_value = lsb_val * (lsb_range / (1 << lsb_bits))

            total = msb_value + lsb_value
            return total
    except:
        return None

# Read RE.DAT
with open("RE.DAT", 'rb') as f:
    raw_data = np.fromfile(f, dtype='<u2') & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
frame = raw_data[sync_indices[0] : sync_indices[0] + 1024]

print("=== Searching for GPS Word Positions ===")
print(f"Target: Lat={TARGET_LAT}°, Lon={TARGET_LON}°\n")

# Search strategy 1: 24-bit combined encoding (old parsing.py style)
print("Strategy 1: 24-bit combined MSB+LSB encoding")
print("-" * 60)

best_matches = []

for lat_msb in range(1, 700):
    for lat_lsb in [lat_msb+1, lat_msb+2, lat_msb+3]:
        lat = test_24bit_gps(frame, lat_msb, lat_lsb, 90.0)

        if lat and abs(lat - TARGET_LAT) < 0.01:  # Within 0.01° (very close)
            # Found close latitude! Now search for longitude
            for lon_msb in range(max(1, lat_msb-10), min(700, lat_msb+10)):
                for lon_lsb in [lon_msb+1, lon_msb+2, lon_msb+3]:
                    lon = test_24bit_gps(frame, lon_msb, lon_lsb, 180.0)

                    if lon and abs(lon - TARGET_LON) < 0.01:
                        error = abs(lat - TARGET_LAT) + abs(lon - TARGET_LON)
                        best_matches.append({
                            'strategy': '24-bit combined',
                            'lat_words': (lat_msb, lat_lsb),
                            'lon_words': (lon_msb, lon_lsb),
                            'lat': lat,
                            'lon': lon,
                            'error': error
                        })

if best_matches:
    print(f"\nFound {len(best_matches)} matches!\n")
    best_matches.sort(key=lambda x: x['error'])

    for i, match in enumerate(best_matches[:3]):
        print(f"{i+1}. Words: Lat({match['lat_words'][0]}+{match['lat_words'][1]}), "
              f"Lon({match['lon_words'][0]}+{match['lon_words'][1]})")
        print(f"   Result: Lat={match['lat']:.8f}°, Lon={match['lon']:.8f}°")
        print(f"   Error: {match['error']:.8f}°\n")
else:
    print("No matches found with 24-bit strategy\n")

# Strategy 2: BNR MSB+LSB (spec style)
print("\nStrategy 2: Separate BNR MSB+LSB encoding")
print("-" * 60)

best_matches_bnr = []

# Test spec-suggested positions first
spec_tests = [
    (397, 401, 405, 409),  # GPS1: Lat MSB+LSB, Lon MSB+LSB
    (461, 465, 469, 473),  # GPS2: Lat MSB+LSB, Lon MSB+LSB
    (450, 458, 641, 463),  # Alternative from spec
    (469, 474, 472, 479),  # Alternative from spec
]

for lat_msb, lat_lsb, lon_msb, lon_lsb in spec_tests:
    lat = test_bnr_msb_lsb(frame, lat_msb, lat_lsb, 180.0, 0.0878906)
    lon = test_bnr_msb_lsb(frame, lon_msb, lon_lsb, 180.0, 0.0878906)

    if lat and lon:
        error = abs(lat - TARGET_LAT) + abs(lon - TARGET_LON)
        print(f"Words: Lat({lat_msb}+{lat_lsb}), Lon({lon_msb}+{lon_lsb})")
        print(f"  Result: Lat={lat:.8f}°, Lon={lon:.8f}°, Error={error:.6f}°\n")

        if error < 1.0:
            best_matches_bnr.append({
                'strategy': 'BNR MSB+LSB',
                'lat_words': (lat_msb, lat_lsb),
                'lon_words': (lon_msb, lon_lsb),
                'lat': lat,
                'lon': lon,
                'error': error
            })

# Print all word values around common GPS positions
print("\n" + "="*60)
print("Raw word values (for debugging):")
print("="*60)

for word in [397, 401, 405, 409, 450, 458, 461, 465, 469, 472, 473, 474, 479, 641, 463]:
    if word <= len(frame):
        print(f"Word {word:4d}: 0x{frame[word-1]:03x} ({frame[word-1]:4d})")
