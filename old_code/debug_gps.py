#!/usr/bin/env python3
"""Debug GPS parsing from first frame"""
import numpy as np

def get_24bit_position(frame, msb_wpos, lsb_wpos, max_degrees=180.0):
    """MSB+LSB 조합으로 24비트 위경도 값 추출"""
    try:
        msb = frame[msb_wpos - 1]
        lsb = frame[lsb_wpos - 1]
        combined = (msb << 12) | lsb
        if combined >= (1 << 23):
            combined -= (1 << 24)
        return combined * (max_degrees / (1 << 23))
    except IndexError:
        return 0.0

# Read file
with open("RE.DAT", 'rb') as f:
    raw_data = np.fromfile(f, dtype='<u2') & 0x0FFF

# Find first sync
sync_indices = np.where(raw_data == 0x247)[0]
print(f"Found {len(sync_indices)} frames")

# Parse first frame
start = sync_indices[0]
frame = raw_data[start : start + 1024]

# Test different word positions
print("\n=== Testing GPS Word Positions ===")
print(f"\nGPS2 (Words 469+470, 472+473):")
lat_469 = get_24bit_position(frame, 469, 470, 90.0)
lon_472 = get_24bit_position(frame, 472, 473, 180.0)
print(f"  Lat: {lat_469:.6f}°")
print(f"  Lon: {lon_472:.6f}°")

print(f"\nGPS1 (Words 450+405 - mixed source):")
lat_450 = get_24bit_position(frame, 450, 451, 90.0)
lon_405 = get_24bit_position(frame, 405, 406, 180.0)
print(f"  Lat: {lat_450:.6f}°")
print(f"  Lon: {lon_405:.6f}°")

# Check raw word values
print(f"\n=== Raw Word Values (first frame) ===")
print(f"Word 469 (MSB): {frame[468]:04x} ({frame[468]})")
print(f"Word 470 (LSB): {frame[469]:04x} ({frame[469]})")
print(f"Word 472 (MSB): {frame[471]:04x} ({frame[471]})")
print(f"Word 473 (LSB): {frame[472]:04x} ({frame[472]})")
