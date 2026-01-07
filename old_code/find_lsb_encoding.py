#!/usr/bin/env python3
"""Find correct LSB encoding method for GPS coordinates"""
import numpy as np

# Read RE.DAT
with open("RE.DAT", 'rb') as f:
    raw_data = np.fromfile(f, dtype='<u2') & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
frame = raw_data[sync_indices[0] : sync_indices[0] + 1024]

# Known exact values from RE_sim.json
TARGET_LAT = 43.59375
TARGET_LON = 1.318359375

# Raw words
lat_msb = frame[469 - 1]  # 0x1f0 = 496
lat_lsb = frame[474 - 1]  # 0x08c = 140
lon_msb = frame[472 - 1]  # 0x00f = 15
lon_lsb = frame[479 - 1]  # 0x6f5 = 1781

print("="*70)
print("Finding Correct LSB Encoding")
print("="*70)
print(f"\nTarget: Lat={TARGET_LAT:.8f}°, Lon={TARGET_LON:.10f}°\n")

print(f"Raw values:")
print(f"  Lat MSB: 0x{lat_msb:03x} ({lat_msb})")
print(f"  Lat LSB: 0x{lat_lsb:03x} ({lat_lsb}) = 0b{lat_lsb:012b}")
print(f"  Lon MSB: 0x{lon_msb:03x} ({lon_msb})")
print(f"  Lon LSB: 0x{lon_lsb:03x} ({lon_lsb}) = 0b{lon_lsb:012b}")

# MSB decoding (already verified)
lat_msb_signed = lat_msb if not (lat_msb & 0x800) else lat_msb - 0x1000
lon_msb_signed = lon_msb if not (lon_msb & 0x800) else lon_msb - 0x1000

lat_msb_value = lat_msb_signed * (180.0 / 2048.0)
lon_msb_value = lon_msb_signed * (180.0 / 2048.0)

print(f"\nMSB values (verified):")
print(f"  Lat MSB: {lat_msb_value:.8f}°")
print(f"  Lon MSB: {lon_msb_value:.10f}°")

# Calculate what LSB should contribute
lat_lsb_target = TARGET_LAT - lat_msb_value
lon_lsb_target = TARGET_LON - lon_msb_value

print(f"\nLSB should contribute:")
print(f"  Lat LSB target: {lat_lsb_target:.10f}° (to reach {TARGET_LAT:.8f}°)")
print(f"  Lon LSB target: {lon_lsb_target:.10f}° (to reach {TARGET_LON:.10f}°)")

print("\n" + "="*70)
print("Testing LSB encoding methods:")
print("="*70)

# Test different bit ranges and scales
test_cases = [
    ("9-bit (0-0.0878906)", 9, 0.0878906),
    ("10-bit (0-0.0878906)", 10, 0.0878906),
    ("11-bit (0-0.0878906)", 11, 0.0878906),
    ("12-bit (0-0.0878906)", 12, 0.0878906),
    ("9-bit (0-0.087890625)", 9, 0.087890625),
    ("11-bit (0-0.087890625)", 11, 0.087890625),
]

for desc, bits, max_val in test_cases:
    mask = (1 << bits) - 1

    lat_lsb_extracted = lat_lsb & mask
    lon_lsb_extracted = lon_lsb & mask

    lat_lsb_decoded = lat_lsb_extracted * (max_val / ((1 << bits) - 1))
    lon_lsb_decoded = lon_lsb_extracted * (max_val / ((1 << bits) - 1))

    lat_total = lat_msb_value + lat_lsb_decoded
    lon_total = lon_msb_value + lon_lsb_decoded

    lat_error = abs(lat_total - TARGET_LAT)
    lon_error = abs(lon_total - TARGET_LON)

    print(f"\n{desc}:")
    print(f"  Lat: {lat_lsb_extracted} → {lat_lsb_decoded:.10f}° → Total: {lat_total:.8f}° (error: {lat_error:.10f}°)")
    print(f"  Lon: {lon_lsb_extracted} → {lon_lsb_decoded:.10f}° → Total: {lon_total:.10f}° (error: {lon_error:.12f}°)")

    if lat_error < 0.0001 and lon_error < 0.0001:
        print(f"  *** EXACT MATCH! ***")

# Test if LSB is actually zero (not used)
print("\n" + "="*70)
print("Test if LSB is not used (zero contribution):")
print("="*70)

if abs(lat_msb_value - TARGET_LAT) < 0.00001:
    print(f"Latitude MSB alone ({lat_msb_value:.8f}°) == Target ({TARGET_LAT:.8f}°) - LSB NOT NEEDED")
else:
    print(f"Latitude MSB alone ({lat_msb_value:.8f}°) ≠ Target ({TARGET_LAT:.8f}°) - LSB REQUIRED")

if abs(lon_msb_value - TARGET_LON) < 0.00001:
    print(f"Longitude MSB alone ({lon_msb_value:.10f}°) == Target ({TARGET_LON:.10f}°) - LSB NOT NEEDED")
else:
    print(f"Longitude MSB alone ({lon_msb_value:.10f}°) ≠ Target ({TARGET_LON:.10f}°) - LSB REQUIRED")

# Check if "Fine" parameters exist
print("\n" + "="*70)
print("Checking 'Fine' parameter words:")
print("="*70)

# Latitude Fine 2: Word 470 (MOD 7975) or Word 288 (MOD 10470)
lat_fine_470 = frame[470 - 1]
lon_fine_473 = frame[473 - 1]

print(f"  Latitude Fine 2 (Word 470): 0x{lat_fine_470:03x} ({lat_fine_470})")
print(f"  Longitude Fine 2 (Word 473): 0x{lon_fine_473:03x} ({lon_fine_473})")

# Test if Fine contributes the LSB part
lat_fine_decoded = lat_fine_470 * (0.000172 / 2047.0)  # 11-bit, range 0-0.000172°
lon_fine_decoded = lon_fine_473 * (0.000172 / 2047.0)

lat_with_fine = lat_msb_value + lat_fine_decoded
lon_with_fine = lon_msb_value + lon_fine_decoded

print(f"\nUsing Fine parameters:")
print(f"  Lat: {lat_msb_value:.8f}° + {lat_fine_decoded:.10f}° = {lat_with_fine:.8f}°")
print(f"  Lon: {lon_msb_value:.10f}° + {lon_fine_decoded:.10f}° = {lon_with_fine:.10f}°")
print(f"  Lat error: {abs(lat_with_fine - TARGET_LAT):.10f}°")
print(f"  Lon error: {abs(lon_with_fine - TARGET_LON):.12f}°")
