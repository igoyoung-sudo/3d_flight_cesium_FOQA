#!/usr/bin/env python3
"""Debug GPS decoding - check raw word values and manual calculation"""
import numpy as np

# Read RE.DAT
with open("RE.DAT", 'rb') as f:
    raw_data = np.fromfile(f, dtype='<u2') & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
frame = raw_data[sync_indices[0] : sync_indices[0] + 1024]

print("="*70)
print("GPS Decoding Debug - Word 469, 474, 472, 479")
print("="*70 + "\n")

# Raw word values
lat_msb_word = frame[469 - 1]
lat_lsb_word = frame[474 - 1]
lon_msb_word = frame[472 - 1]
lon_lsb_word = frame[479 - 1]

print(f"Raw Word Values:")
print(f"  Word 469 (Lat MSB): 0x{lat_msb_word:03x} ({lat_msb_word})")
print(f"  Word 474 (Lat LSB): 0x{lat_lsb_word:03x} ({lat_lsb_word})")
print(f"  Word 472 (Lon MSB): 0x{lon_msb_word:03x} ({lon_msb_word})")
print(f"  Word 479 (Lon LSB): 0x{lon_lsb_word:03x} ({lon_lsb_word})")

print("\n" + "-"*70)
print("Method 1: BNR per ATR spec (MSB 12-bit signed, LSB 11-bit unsigned)")
print("-"*70)

# Method 1: ATR spec way
# MSB: 12-bit signed, range -180 to 180
if lat_msb_word & 0x800:  # Check sign bit
    lat_msb_signed = lat_msb_word - 0x1000
else:
    lat_msb_signed = lat_msb_word

lat_msb_value = lat_msb_signed * (360.0 / 4096.0)  # 12-bit: 360°/4096

# LSB: 11-bit unsigned, range 0 to 0.0878906
lat_lsb_value = lat_lsb_word * (0.0878906 / 2047.0)  # 11-bit: 0.0878906/2047

lat_total = lat_msb_value + lat_lsb_value

print(f"Latitude:")
print(f"  MSB: {lat_msb_word} → signed: {lat_msb_signed} → {lat_msb_value:.6f}°")
print(f"  LSB: {lat_lsb_word} → {lat_lsb_value:.6f}°")
print(f"  Total: {lat_total:.6f}°")

# Same for longitude
if lon_msb_word & 0x800:
    lon_msb_signed = lon_msb_word - 0x1000
else:
    lon_msb_signed = lon_msb_word

lon_msb_value = lon_msb_signed * (360.0 / 4096.0)
lon_lsb_value = lon_lsb_word * (0.0878906 / 2047.0)
lon_total = lon_msb_value + lon_lsb_value

print(f"\nLongitude:")
print(f"  MSB: {lon_msb_word} → signed: {lon_msb_signed} → {lon_msb_value:.6f}°")
print(f"  LSB: {lon_lsb_word} → {lon_lsb_value:.6f}°")
print(f"  Total: {lon_total:.6f}°")

print("\n" + "-"*70)
print("Method 2: Combined 24-bit (from earlier testing)")
print("-"*70)

# Method 2: 24-bit combined
lat_24bit = (lat_msb_word << 12) | lat_lsb_word
if lat_24bit >= (1 << 23):
    lat_24bit -= (1 << 24)
lat_method2 = lat_24bit * (90.0 / (1 << 23))

lon_24bit = (lon_msb_word << 12) | lon_lsb_word
if lon_24bit >= (1 << 23):
    lon_24bit -= (1 << 24)
lon_method2 = lon_24bit * (180.0 / (1 << 23))

print(f"Latitude (24-bit): {lat_method2:.6f}°")
print(f"Longitude (24-bit): {lon_method2:.6f}°")

print("\n" + "-"*70)
print("Method 3: MSB only (ignoring LSB)")
print("-"*70)

lat_msb_only = lat_msb_signed * (180.0 / 2048.0)  # 11-bit signed (-2048 to 2047)
lon_msb_only = lon_msb_signed * (180.0 / 2048.0)

print(f"Latitude (MSB only): {lat_msb_only:.6f}°")
print(f"Longitude (MSB only): {lon_msb_only:.6f}°")

print("\n" + "="*70)
print(f"Expected (from RE_sim.json): 43.59375°, 1.318359375°")
print("="*70)

print("\nMethod comparison:")
print(f"  Method 1 (ATR BNR): Lat={lat_total:.6f}°, Lon={lon_total:.6f}°")
print(f"  Method 2 (24-bit):  Lat={lat_method2:.6f}°, Lon={lon_method2:.6f}°")
print(f"  Method 3 (MSB only): Lat={lat_msb_only:.6f}°, Lon={lon_msb_only:.6f}°")
