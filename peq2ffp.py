import struct
import math
import re
import argparse
import sys
import os

# --- Constants & Mappings ---
# Header is 20 bytes: Magic + Version + ?
HEADER_SIZE = 20
# Band structure size in floats (derived from analysis)
BAND_STRIDE_FLOATS = 13
BAND_SIZE_BYTES = BAND_STRIDE_FLOATS * 4

# Fixed Header and Footer from reverse engineering (compatible with 24 bands)
TEMPLATE_HEADER_HEX = "4651337004000000660100000000803f0000803f"
TEMPLATE_FOOTER_HEX = "0000803fa0aaaabd00000000000000000000000000000000000000000000803f0000803f000080bf00000000000000000000803f00000040000000000000803f0000803f000040400000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"

def parse_peq_file(filepath):
    """
    Parses the PEQdB text file.
    Expected format:
    "Preamp: -7.9 dB"
    "Filter X: ON [Type] Fc [Freq] Gain [Gain] Q [Q]"
    """
    filters = []
    preamp_gain = 0.0
    
    # Regex for filters
    line_pattern = re.compile(
        r"Filter\s+\d+:\s+ON\s+([A-Z]+)\s+Fc\s+([\d\.]+)\s*(?:Hz)?\s+Gain\s+([-\d\.]+)\s*(?:dB)?\s+Q\s+([\d\.]+)"
    )
    # Regex for preamp
    preamp_pattern = re.compile(r"Preamp:\s+([-\d\.]+)\s*(?:dB)?")
    
    with open(filepath, 'r') as f:
        for line in f:
            # Check for Preamp
            p_match = preamp_pattern.search(line)
            if p_match:
                preamp_gain = float(p_match.group(1))
                continue

            # Check for Filters
            match = line_pattern.search(line)
            if match:
                f_type_str, freq_str, gain_str, q_str = match.groups()
                
                # Map Type based on 'all-filters.ffp' analysis
                # 0=Bell, 1=Low Shelf, 2=Low Cut, 3=High Shelf, 4=High Cut
                # 5=Notch, 6=Band Pass, 7=Tilt Shelf, 8=Flat Tilt
                
                f_type = 0.0 # Default to Bell (PK)
                if f_type_str == 'LSC':
                    f_type = 1.0 # Low Shelf
                elif f_type_str == 'HSC':
                    f_type = 3.0 # High Shelf
                # Add more mappings if needed (e.g. LC, HC)
                
                filters.append({
                    'type': f_type,
                    'freq': float(freq_str),
                    'gain': float(gain_str),
                    'q': float(q_str),
                    'enabled': 1.0
                })
                
    return filters, preamp_gain

def map_q_to_ffp(q_val):
    """
    Maps standard Q value to FFP internal format.
    Derived formula: val = 0.5 + 0.312 * log10(Q)
    """
    if q_val <= 0: return 0.5
    return 0.5 + 0.312 * math.log10(q_val)

def create_band_data(filter_data):
    """
    Creates the 13-float binary block for a single filter.
    Indices based on analysis:
    0 (Offset 5 in file): Freq (log2)
    1 (Offset 6 in file): Gain (dB)
    2 (Offset 7 in file): Type (0=Bell, etc)
    3 (Offset 8 in file): Slope? (24dB/oct = 1.0?) Default 1.0
    4 (Offset 9 in file): Stereo Placement? (Stereo = 0?)
    5 (Offset 10 in file): Q Factor (Mapped)
    ... others ...
    """
    # Defaults observed in test.ffp for unused/standard params
    # 0, 1, 1, Q_val, 0, 1, 2, 1, 0, 0
    
    freq_log2 = math.log2(filter_data['freq'])
    gain = filter_data['gain']
    f_type = filter_data['type']
    q_mapped = map_q_to_ffp(filter_data['q'])
    
    # Construct the 13 floats
    # Based on file dump:
    # 0: Freq
    # 1: Gain
    # 2: 0.0 (Type? - assumed 0 for Bell) -> Update with f_type
    # 3: 1.0 (Slope/Q-Type?)
    # 4: 1.0 (L/R?)
    # 5: Q (Mapped)
    # 6: 0.0
    # 7: 1.0
    # 8: 2.0 (L/R/M/S?)
    # 9: 1.0
    # 10: 0.0
    # 11: 0.0
    # 12: 1.0 (Enabled?) - Wait, index 4 was 1.0 in file analysis which is index -1 here?
    
    # Re-aligning with 0-based index of the 13-float block:
    # The block seems to start at file index 5.
    # File Idx 5 -> Block Idx 0: Freq
    # File Idx 6 -> Block Idx 1: Gain
    # File Idx 7 -> Block Idx 2: 0.0
    # File Idx 8 -> Block Idx 3: 1.0
    # File Idx 9 -> Block Idx 4: 1.0
    # File Idx 10 -> Block Idx 5: Q
    # File Idx 11 -> Block Idx 6: 0.0
    # File Idx 12 -> Block Idx 7: 1.0
    # File Idx 13 -> Block Idx 8: 2.0
    # File Idx 14 -> Block Idx 9: 1.0
    # File Idx 15 -> Block Idx 10: 0.0
    # File Idx 16 -> Block Idx 11: 0.0
    # File Idx 17 -> Block Idx 12: 1.0
    
    # Corrected mapping based on analysis of 'all-filters.ffp'
    # Index 6 is Filter Type (0=Bell, 1=LS, 2=LC, 3=HS, 4=HC, 5=Notch, 6=BP, 7=Tilt, 8=Flat)
    # Index 11 seems to be "Has Next Band" flag? (1.0 = Yes, 0.0 = No)
    
    band = [0.0] * 13
    band[0] = freq_log2
    band[1] = gain
    band[2] = 0.0     # Unknown, usually 0.0
    band[3] = 1.0     # Slope/Q-Type? 1.0 seems standard
    band[4] = 1.0     # Stereo mode?
    band[5] = q_mapped
    band[6] = f_type  # Filter Type
    band[7] = 1.0     # Slope? (Varies for some types, keeping 1.0 default)
    band[8] = 2.0     # Stereo placement (2.0 = Stereo?)
    band[9] = 1.0
    band[10] = 0.0
    band[11] = 0.0    # "Has Next" flag - needs to be set by caller!
    band[12] = 1.0    # Enabled
    band[10] = 0.0
    band[11] = 0.0
    band[12] = 1.0    # Enabled?
    
    return struct.pack('<13f', *band)

def main():
    parser = argparse.ArgumentParser(description="Convert PEQdB text files to FabFilter Pro-Q .ffp presets")
    parser.add_argument("input_file", help="Path to PEQdB text file")
    parser.add_argument("output_file", nargs="?", help="Path to output .ffp file (optional)")
    
    args = parser.parse_args()
    
    # Determine output filename
    output_path = args.output_file
    if not output_path:
        base, _ = os.path.splitext(args.input_file)
        output_path = base + ".ffp"
    
    print(f"Reading filters from {args.input_file}...")
    filters, preamp_gain = parse_peq_file(args.input_file)
    print(f"Found {len(filters)} filters. Preamp Gain: {preamp_gain}dB")
    
    # Use embedded template structure
    print("Using embedded template structure (24 bands)...")
    header_part = bytes.fromhex(TEMPLATE_HEADER_HEX)
    footer_part = bytes.fromhex(TEMPLATE_FOOTER_HEX)
    num_bands_in_template = 24
    
    # Update Footer with Preamp Gain
    # Output Gain is at Float Index 1 of the footer (based on analysis of test.ffp)
    # Mapping: Val = dB / 36.0
    if len(footer_part) >= 8: # Ensure footer has at least 2 floats
        mapped_gain = preamp_gain / 36.0
        
        # Convert footer to mutable list
        footer_list = bytearray(footer_part)
        
        # Pack new gain
        gain_bytes = struct.pack('<f', mapped_gain)
        
        # Update bytes 4-7 (Float Index 1)
        footer_list[4] = gain_bytes[0]
        footer_list[5] = gain_bytes[1]
        footer_list[6] = gain_bytes[2]
        footer_list[7] = gain_bytes[3]
        
        footer_part = bytes(footer_list)
        print(f"Updated Output Gain in footer to {mapped_gain} (Raw)")

    # Construct new bands block
    new_bands_data = bytearray()
    
    # 1. Write Active Filters
    num_filters = len(filters)
    for i, filt in enumerate(filters):
        if i >= num_bands_in_template:
            print(f"Warning: Too many filters! Skipping filter {i+1}...")
            break
            
        print(f"  Writing Filter {i+1}: {filt['freq']}Hz, {filt['gain']}dB, Q={filt['q']}")
        
        # Create band data
        band_bytes = create_band_data(filt)
        
        # Modify Index 11 ("Has Next") flag
        # If this is NOT the last filter, set it to 1.0
        if i < num_filters - 1:
            # Convert to mutable list of floats
            band_floats = list(struct.unpack('<13f', band_bytes))
            band_floats[11] = 1.0
            band_bytes = struct.pack('<13f', *band_floats)
            
        new_bands_data.extend(band_bytes)
        
    # 2. Write Empty/Disabled Bands for the rest
    remaining_slots = num_bands_in_template - len(filters)
    if remaining_slots > 0:
        # Create a default "disabled" band
        # Freq=1000Hz (Log2=9.96), Gain=0, Enabled=0
        disabled_band = [0.0] * 13
        disabled_band[0] = 9.96578 # 1kHz
        disabled_band[1] = 0.0
        disabled_band[2] = 0.0     # Type Bell
        disabled_band[3] = 1.0     # Slope 24dB/oct (default)
        disabled_band[4] = 1.0     # Stereo
        disabled_band[5] = 0.5     # Q=1
        disabled_band[6] = 0.0
        disabled_band[7] = 1.0
        disabled_band[8] = 2.0     # L/R
        disabled_band[9] = 1.0
        disabled_band[10] = 0.0
        disabled_band[11] = 0.0
        disabled_band[12] = 0.0    # DISABLED
        
        packed_disabled = struct.pack('<13f', *disabled_band)
        for _ in range(remaining_slots):
            new_bands_data.extend(packed_disabled)

    with open(output_path, 'wb') as f:
        f.write(header_part)      # Original Header (with original count!)
        f.write(new_bands_data)   # New Bands
        f.write(footer_part)      # Original Footer

    print(f"Successfully created {output_path}")

if __name__ == "__main__":
    main()