#!/usr/bin/env python3
"""Find GPS word positions that give Toulouse coordinates"""
import numpy as np

def get_24bit_position(frame, msb_wpos, lsb_wpos, max_degrees=180.0):
    try:
        if msb_wpos > len(frame) or lsb_wpos > len(frame):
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
start = sync_indices[0]
frame = raw_data[start : start + 1024]

print("Searching for Toulouse coordinates (lat: 43.6°, lon: 1.4°)...\n")

# Target: Toulouse
target_lat = 43.6
target_lon = 1.4

matches = []

# Search through likely word positions
for lat_msb in range(400, 550):  # Common GPS word range
    for lat_lsb in [lat_msb+1, lat_msb+2]:  # LSB usually follows MSB
        lat = get_24bit_position(frame, lat_msb, lat_lsb, 90.0)
        if lat is None:
            continue

        # If lat is close to Toulouse
        if abs(lat - target_lat) < 1.0:
            # Search for matching longitude
            for lon_msb in range(lat_msb-50, lat_msb+50):
                for lon_lsb in [lon_msb+1, lon_msb+2]:
                    lon = get_24bit_position(frame, lon_msb, lon_lsb, 180.0)
                    if lon is None:
                        continue

                    if abs(lon - target_lon) < 1.0:
                        matches.append({
                            'lat_words': (lat_msb, lat_lsb),
                            'lon_words': (lon_msb, lon_lsb),
                            'lat': lat,
                            'lon': lon,
                            'lat_error': abs(lat - target_lat),
                            'lon_error': abs(lon - target_lon)
                        })

# Sort by total error
matches.sort(key=lambda x: x['lat_error'] + x['lon_error'])

print(f"Found {len(matches)} possible matches:\n")
for i, m in enumerate(matches[:5]):  # Show top 5
    print(f"{i+1}. Words {m['lat_words'][0]}+{m['lat_words'][1]} (lat), {m['lon_words'][0]}+{m['lon_words'][1]} (lon)")
    print(f"   → Lat: {m['lat']:.6f}° (error: {m['lat_error']:.6f}°)")
    print(f"   → Lon: {m['lon']:.6f}° (error: {m['lon_error']:.6f}°)")
    print()
