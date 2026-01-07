#!/usr/bin/env python3
"""Debug attitude parameter decoding"""
import numpy as np

# Read RE.DAT
with open("RE.DAT", 'rb') as f:
    raw_data = np.fromfile(f, dtype='<u2') & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
frame = raw_data[sync_indices[0] : sync_indices[0] + 1024]

# Expected values from RE_sim.json
EXPECTED_PITCH = -0.439453
EXPECTED_ROLL = -0.439453
EXPECTED_HEADING = 93.4277078

# Raw words
pitch_word = frame[42 - 1]   # Word 42
roll_word = frame[34 - 1]    # Word 34
heading_word = frame[24 - 1] # Word 24

print("="*70)
print("Attitude Parameter Decoding Debug")
print("="*70)
print(f"\nExpected values (from RE_sim.json):")
print(f"  Pitch:   {EXPECTED_PITCH:.6f}°")
print(f"  Roll:    {EXPECTED_ROLL:.6f}°")
print(f"  Heading: {EXPECTED_HEADING:.6f}°")

print(f"\nRaw word values:")
print(f"  Word 42 (Pitch):   0x{pitch_word:03x} ({pitch_word})")
print(f"  Word 34 (Roll):    0x{roll_word:03x} ({roll_word})")
print(f"  Word 24 (Heading): 0x{heading_word:03x} ({heading_word})")

print("\n" + "="*70)
print("Testing decoding methods:")
print("="*70)

# Method 1: Current parser method (BNR -180 to 180)
def decode_bnr_range(word, range_min, range_max):
    """Current BNR decoder"""
    # 12-bit signed
    if word & 0x800:
        signed = word - 0x1000
    else:
        signed = word

    num_bits = 12
    scale = (range_max - range_min) / (1 << num_bits)
    return signed * scale + range_min

pitch_bnr = decode_bnr_range(pitch_word, -180.0, 180.0)
roll_bnr = decode_bnr_range(roll_word, -180.0, 180.0)
heading_bnr = decode_bnr_range(heading_word, -180.0, 180.0)

print(f"\nMethod 1: BNR with range -180 to 180:")
print(f"  Pitch:   {pitch_bnr:.6f}° (error: {abs(pitch_bnr - EXPECTED_PITCH):.6f}°)")
print(f"  Roll:    {roll_bnr:.6f}° (error: {abs(roll_bnr - EXPECTED_ROLL):.6f}°)")
print(f"  Heading: {heading_bnr:.6f}° (error: {abs(heading_bnr - EXPECTED_HEADING):.6f}°)")

# Method 2: CLAUDE.md scale (0.0878906 per count)
def decode_scale(word, scale):
    """Direct scale factor"""
    # 12-bit signed
    if word & 0x800:
        signed = word - 0x1000
    else:
        signed = word

    return signed * scale

scale = 0.0878906  # From CLAUDE.md

pitch_scale = decode_scale(pitch_word, scale)
roll_scale = decode_scale(roll_word, scale)
heading_scale = decode_scale(heading_word, scale)

print(f"\nMethod 2: Direct scale (0.0878906°/count):")
print(f"  Pitch:   {pitch_scale:.6f}° (error: {abs(pitch_scale - EXPECTED_PITCH):.6f}°)")
print(f"  Roll:    {roll_scale:.6f}° (error: {abs(roll_scale - EXPECTED_ROLL):.6f}°)")
print(f"  Heading: {heading_scale:.6f}° (error: {abs(heading_scale - EXPECTED_HEADING):.6f}°)")

# Method 3: Calculate what scale would give exact match
if pitch_word & 0x800:
    pitch_signed = pitch_word - 0x1000
else:
    pitch_signed = pitch_word

if heading_word & 0x800:
    heading_signed = heading_word - 0x1000
else:
    heading_signed = heading_word

calculated_pitch_scale = EXPECTED_PITCH / pitch_signed if pitch_signed != 0 else 0
calculated_heading_scale = EXPECTED_HEADING / heading_signed if heading_signed != 0 else 0

print(f"\nMethod 3: Calculated scale for exact match:")
print(f"  Pitch signed value: {pitch_signed}")
print(f"  Pitch scale needed: {calculated_pitch_scale:.10f}°/count")
print(f"  Heading signed value: {heading_signed}")
print(f"  Heading scale needed: {calculated_heading_scale:.10f}°/count")
print(f"  Reference scale (CLAUDE.md): 0.0878906°/count")
print(f"  Reference scale (360/4096): {360.0/4096.0:.10f}°/count")

# Check if 0.0878906 is exact
print(f"\nScale verification:")
print(f"  0.0878906 = {0.0878906}")
print(f"  360/4096  = {360.0/4096.0}")
print(f"  Match: {abs(0.0878906 - 360.0/4096.0) < 0.0000001}")
