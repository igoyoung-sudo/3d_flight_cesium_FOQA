#!/usr/bin/env python3
"""Compare RE_sim.json with RE_atr_official.json"""
import json

# Load both files
with open('RE_sim.json') as f:
    sim = json.load(f)[0]
with open('RE_atr_official.json') as f:
    official = json.load(f)[0]

print('='*70)
print('Data Comparison: RE_sim.json vs RE_atr_official.json (First Frame)')
print('='*70)
print(f'{"Parameter":<15} {"RE_sim.json":>18} {"RE_atr_official":>18}  {"Match":>6}')
print('-'*70)

def check_match(val1, val2, threshold):
    return "OK" if abs(val1 - val2) < threshold else "FAIL"

print(f'{"Latitude":<15} {sim["lat"]:18.8f} {official["lat"]:18.8f}  {check_match(sim["lat"], official["lat"], 0.001):>6}')
print(f'{"Longitude":<15} {sim["lon"]:18.8f} {official["lon"]:18.8f}  {check_match(sim["lon"], official["lon"], 0.001):>6}')
print(f'{"Altitude":<15} {sim["alt"]:18.1f} {official["alt"]:18.1f}  {check_match(sim["alt"], official["alt"], 1.0):>6}')
print(f'{"Pitch":<15} {sim["p"]:18.6f} {official["p"]:18.6f}  {check_match(sim["p"], official["p"], 0.001):>6}')
print(f'{"Roll":<15} {sim["r"]:18.6f} {official["r"]:18.6f}  {check_match(sim["r"], official["r"], 0.001):>6}')
print(f'{"Heading":<15} {sim["h"]:18.6f} {official["h"]:18.6f}  {check_match(sim["h"], official["h"], 0.001):>6}')
print(f'{"Speed":<15} {sim["spd"]:18.1f} {official["spd"]:18.1f}  {check_match(sim["spd"], official["spd"], 0.1):>6}')
print('='*70)

all_match = all([
    abs(sim["lat"] - official["lat"]) < 0.001,
    abs(sim["lon"] - official["lon"]) < 0.001,
    abs(sim["alt"] - official["alt"]) < 1.0,
    abs(sim["p"] - official["p"]) < 0.001,
    abs(sim["r"] - official["r"]) < 0.001,
    abs(sim["h"] - official["h"]) < 0.001,
    abs(sim["spd"] - official["spd"]) < 0.1
])

if all_match:
    print('Result: ALL PARAMETERS MATCH!')
    print('Parser verification: SUCCESS')
else:
    print('Result: Some parameters do not match')
    print('Parser verification: NEEDS REVIEW')
