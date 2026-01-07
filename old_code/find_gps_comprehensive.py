#!/usr/bin/env python3
"""Comprehensive GPS word search across multiple frames"""
import numpy as np

def get_24bit_position(frame, msb_wpos, lsb_wpos, max_degrees=180.0):
    try:
        if msb_wpos > len(frame) or lsb_wpos > len(frame) or msb_wpos < 1 or lsb_wpos < 1:
            return None
        msb = frame[msb_wpos - 1]
        lsb = frame[lsb_wpos - 1]
        combined = (msb << 12) | lsb
        if combined >= (1 << 23):
            combined -= (1 << 24)
        return combined * (max_degrees / (1 << 23))
    except:
        return None

# Read file
with open("RE.DAT", 'rb') as f:
    raw_data = np.fromfile(f, dtype='<u2') & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]

# Check frames 0, 100, 500
test_frames = [0, 100, 500]

for frame_idx in test_frames:
    if frame_idx >= len(sync_indices):
        continue

    start = sync_indices[frame_idx]
    frame = raw_data[start : start + 1024]

    print(f"=== Frame {frame_idx} ===")

    # Exact target from RE_sim.json
    target_lat = 43.59375
    target_lon = 1.318359375

    best_match = None
    best_error = float('inf')

    # Comprehensive search
    for lat_msb in range(1, 1000):
        for lat_lsb in range(lat_msb, min(lat_msb+5, 1000)):
            lat = get_24bit_position(frame, lat_msb, lat_lsb, 90.0)
            if lat is None or abs(lat) > 90:
                continue

            # Check if close to target
            if abs(lat - target_lat) < 2.0:
                for lon_msb in range(1, 1000):
                    for lon_lsb in range(lon_msb, min(lon_msb+5, 1000)):
                        lon = get_24bit_position(frame, lon_msb, lon_lsb, 180.0)
                        if lon is None or abs(lon) > 180:
                            continue

                        if abs(lon - target_lon) < 2.0:
                            error = abs(lat - target_lat) + abs(lon - target_lon)
                            if error < best_error:
                                best_error = error
                                best_match = {
                                    'lat_words': (lat_msb, lat_lsb),
                                    'lon_words': (lon_msb, lon_lsb),
                                    'lat': lat,
                                    'lon': lon
                                }

    if best_match:
        print(f"  Best match:")
        print(f"    Lat words: {best_match['lat_words'][0]} + {best_match['lat_words'][1]} → {best_match['lat']:.6f}°")
        print(f"    Lon words: {best_match['lon_words'][0]} + {best_match['lon_words'][1]} → {best_match['lon']:.6f}°")
        print(f"    Error: {best_error:.6f}°")
    else:
        print(f"  No match found")
    print()
