#!/usr/bin/env python3
"""Extended search for 24-bit GPS encoding"""
import numpy as np

TARGET_LAT = 43.59375
TARGET_LON = 1.318359375

print(f"Target analysis:")
print(f"  Lat: {TARGET_LAT} = {TARGET_LAT * (1 << 23) / 90.0:.1f} raw units (if max=90°)")
print(f"  Lon: {TARGET_LON} = {TARGET_LON * (1 << 23) / 180.0:.1f} raw units (if max=180°)")

# Calculate expected raw values
expected_lat_raw = int(TARGET_LAT * (1 << 23) / 90.0)
expected_lon_raw = int(TARGET_LON * (1 << 23) / 180.0)

print(f"  Expected raw lat: {expected_lat_raw} = 0x{expected_lat_raw:06x}")
print(f"  Expected raw lon: {expected_lon_raw} = 0x{expected_lon_raw:06x}\n")

# Read file
with open("RE.DAT", 'rb') as f:
    raw_data = np.fromfile(f, dtype='<u2') & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
frame = raw_data[sync_indices[0] : sync_indices[0] + 1024]

def get_24bit(frame, w1, w2):
    """Combine two 12-bit words into 24-bit value"""
    if w1 < 1 or w2 < 1 or w1 > len(frame) or w2 > len(frame):
        return None
    return (frame[w1-1] << 12) | frame[w2-1]

print("Searching for word pairs that contain expected raw values...\n")

# Search for latitude
lat_candidates = []
for w1 in range(1, 1000):
    for w2 in range(1, 1000):
        if w1 == w2:
            continue
        val_24 = get_24bit(frame, w1, w2)
        if val_24 is not None:
            # Test as signed 24-bit
            if val_24 >= (1 << 23):
                val_signed = val_24 - (1 << 24)
            else:
                val_signed = val_24

            # Convert to latitude
            lat = val_signed * (90.0 / (1 << 23))

            if abs(lat - TARGET_LAT) < 0.0001:  # Very precise match
                lat_candidates.append((w1, w2, lat, val_24))

print(f"Found {len(lat_candidates)} exact latitude matches:")
for w1, w2, lat, raw in lat_candidates[:10]:
    print(f"  Words {w1}+{w2}: Lat={lat:.8f}° (raw=0x{raw:06x})")

# Search for longitude
lon_candidates = []
for w1 in range(1, 1000):
    for w2 in range(1, 1000):
        if w1 == w2:
            continue
        val_24 = get_24bit(frame, w1, w2)
        if val_24 is not None:
            # Test as signed 24-bit
            if val_24 >= (1 << 23):
                val_signed = val_24 - (1 << 24)
            else:
                val_signed = val_24

            # Convert to longitude
            lon = val_signed * (180.0 / (1 << 23))

            if abs(lon - TARGET_LON) < 0.0001:  # Very precise match
                lon_candidates.append((w1, w2, lon, val_24))

print(f"\nFound {len(lon_candidates)} exact longitude matches:")
for w1, w2, lon, raw in lon_candidates[:10]:
    print(f"  Words {w1}+{w2}: Lon={lon:.8f}° (raw=0x{raw:06x})")

# Find matching pairs
print("\n" + "="*60)
print("Matching Lat+Lon pairs:")
print("="*60)

for lat_w1, lat_w2, lat, _ in lat_candidates:
    for lon_w1, lon_w2, lon, _ in lon_candidates:
        # Check if they're close together in the frame (typical for GPS data)
        if abs(lat_w1 - lon_w1) < 20:
            print(f"\nLat: Words {lat_w1}+{lat_w2} = {lat:.8f}°")
            print(f"Lon: Words {lon_w1}+{lon_w2} = {lon:.8f}°")
            print(f"Word distance: {abs(lat_w1 - lon_w1)}")
