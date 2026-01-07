#!/usr/bin/env python3
"""
ARINC 429 Decoder Module
Handles various ARINC 429 encoding formats used in ATR 72-600 DFDR data
"""

import numpy as np


# ARINC 429 6-bit Character Encoding Table
ARINC_CHAR_TABLE = {
    0: ' ',  # Space
    1: 'A', 2: 'B', 3: 'C', 4: 'D', 5: 'E', 6: 'F', 7: 'G', 8: 'H', 9: 'I',
    10: 'J', 11: 'K', 12: 'L', 13: 'M', 14: 'N', 15: 'O', 16: 'P', 17: 'Q',
    18: 'R', 19: 'S', 20: 'T', 21: 'U', 22: 'V', 23: 'W', 24: 'X', 25: 'Y', 26: 'Z',
    27: '0', 28: '1', 29: '2', 30: '3', 31: '4', 32: '5', 33: '6', 34: '7', 35: '8', 36: '9'
}


def is_ncd(value, param_type='BNR'):
    """
    Check if value is NCD (No Computed Data) / Invalid

    Args:
        value: Raw value to check
        param_type: Parameter type ('BNR', 'BCD', 'Discrete')

    Returns:
        bool: True if value is invalid/NCD
    """
    try:
        v = float(value)

        if param_type == 'BNR':
            # BNR NCD pattern: typically 5600-5800 range
            if 5600 <= v <= 5800:
                return True
            # Maximum value patterns
            if v >= 4095 or v <= -4095:
                return True

        elif param_type == 'BCD':
            # BCD invalid patterns
            if v == 4095 or v == 0:
                return True

        elif param_type == 'Discrete':
            # Discrete invalid patterns
            if v == 4095:
                return True

        return False

    except (ValueError, TypeError):
        return True


def decode_bnr(value, scale=1.0, offset=0.0, num_bits=12, signed=True):
    """
    Decode BNR (Binary Number Representation) value

    Args:
        value: Raw binary value (int or array)
        scale: Scaling factor (a1 from SIL)
        offset: Offset (b1 from SIL)
        num_bits: Number of bits (default 12)
        signed: Whether value is signed (2's complement)

    Returns:
        Decoded engineering value
    """
    # Handle array or single value
    if isinstance(value, (list, np.ndarray)):
        value = np.array(value)

    # Apply 2's complement if signed
    if signed:
        max_val = 1 << (num_bits - 1)
        mask = (1 << num_bits)

        if isinstance(value, np.ndarray):
            value = np.where(value >= max_val, value - mask, value)
        else:
            if value >= max_val:
                value = value - mask

    # Apply scaling and offset
    return value * scale + offset


def decode_bcd(value):
    """
    Decode BCD (Binary Coded Decimal) value
    Each 4-bit nibble represents a decimal digit

    Args:
        value: Raw BCD value (e.g., 0x3512)

    Returns:
        Decoded decimal value as string
    """
    if isinstance(value, (list, np.ndarray)):
        # Handle array of values
        return [decode_bcd(v) for v in value]

    try:
        val = int(value)
        result = ""

        # Extract each nibble (4 bits)
        while val > 0:
            digit = val & 0xF
            if digit > 9:  # Invalid BCD digit
                return None
            result = str(digit) + result
            val >>= 4

        return result if result else "0"

    except (ValueError, TypeError):
        return None


def decode_character(value):
    """
    Decode ARINC 429 6-bit character encoding

    Args:
        value: 6-bit encoded value (0-36)

    Returns:
        ASCII character
    """
    try:
        val = int(value)
        if 0 <= val <= 36:
            return ARINC_CHAR_TABLE.get(val, ' ')
        return ' '
    except (ValueError, TypeError):
        return ' '


def decode_string(values):
    """
    Decode array of ARINC 429 character values to string

    Args:
        values: Array of 6-bit character values

    Returns:
        Decoded string
    """
    if not isinstance(values, (list, tuple)):
        values = [values]

    chars = [decode_character(v) for v in values]
    return ''.join(chars).strip()


def decode_flight_number(char_values):
    """
    Decode flight number from multiple character fields

    Args:
        char_values: List of character values (e.g., from columns "A/C Flight ident 1 character 1-10")

    Returns:
        Decoded flight number string (e.g., "KE123")
    """
    return decode_string(char_values)


def decode_aircraft_registration(char_values):
    """
    Decode aircraft registration number from character fields

    Args:
        char_values: List of character values (e.g., from "A/C Ident 1-9")

    Returns:
        Decoded registration (e.g., "HL5264")
    """
    return decode_string(char_values)


def decode_date(year_val, month_val, day_val):
    """
    Decode flight date from ARINC 429 date encoding

    Args:
        year_val: Year offset or absolute year
        month_val: Month or day-of-year
        day_val: Day of month

    Returns:
        ISO date string (YYYY-MM-DD)
    """
    try:
        # Attempt to parse date
        # Different aircraft may use different encoding schemes

        # Common pattern: year_val = years since 2000, month_val = day of year
        if month_val > 31:  # Likely day-of-year format
            year = 2000 + int(year_val)
            day_of_year = int(month_val)

            from datetime import datetime, timedelta
            date = datetime(year, 1, 1) + timedelta(days=day_of_year - 1)
            return date.strftime('%Y-%m-%d')

        else:  # Standard year/month/day
            year = 2000 + int(year_val) if year_val < 100 else int(year_val)
            month = int(month_val)
            day = int(day_val) if day_val else 1

            from datetime import datetime
            date = datetime(year, month, day)
            return date.strftime('%Y-%m-%d')

    except (ValueError, TypeError):
        return None


def decode_discrete(value, bit_mask=None):
    """
    Decode discrete (on/off) parameter

    Args:
        value: Raw discrete value
        bit_mask: Optional bit mask to apply

    Returns:
        Boolean or integer state
    """
    try:
        val = int(value)

        if bit_mask is not None:
            val = val & bit_mask

        return bool(val)

    except (ValueError, TypeError):
        return None


def decode_squawk_code(value):
    """
    Decode 4096 Ident Code (Squawk Code) from BCD format

    Args:
        value: Raw BCD squawk code

    Returns:
        4-digit squawk code string (e.g., "3512")
    """
    bcd_str = decode_bcd(value)
    if bcd_str:
        # Pad to 4 digits
        return bcd_str.zfill(4)
    return None


# Parameter-specific decoders
def decode_parameter(param_name, raw_value, scale=1.0, offset=0.0, param_type='BNR'):
    """
    General parameter decoder that routes to appropriate decoder

    Args:
        param_name: Parameter name from SIL
        raw_value: Raw value or array of values
        scale: Scaling factor (a1)
        offset: Offset (b1)
        param_type: Parameter type hint

    Returns:
        Decoded value(s)
    """
    # Check for NCD first
    if is_ncd(raw_value, param_type):
        return None

    # Route to appropriate decoder
    if 'Flight ident' in param_name or 'A/C Ident' in param_name:
        # Character encoding
        return decode_character(raw_value)

    elif '4096 Ident Code' in param_name:
        # Squawk code (BCD)
        return decode_squawk_code(raw_value)

    elif 'Date' in param_name and 'year' in param_name.lower():
        # Date fields - return raw, decode later with full context
        return raw_value

    elif param_type == 'BCD':
        return decode_bcd(raw_value)

    elif param_type == 'Discrete':
        return decode_discrete(raw_value)

    else:
        # Default to BNR
        return decode_bnr(raw_value, scale, offset)
