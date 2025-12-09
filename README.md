# PEQ to FabFilter Pro-Q Converter

Tools to convert parametric EQ text files into FabFilter Pro-Q 3 presets (`.ffp`).

## Best Use Case
This tool is specifically designed to work with headphone correction profiles from **[PEQdB.com](https://peqdb.com/)**.

1.  Search for your specific headphone model on [PEQdB.com](https://peqdb.com/).
2.  Download the **"15 Bands Fixed Band"** text file (usually labeled as `.txt`).
3.  Use this tool to convert that text file into a `.ffp` preset.
4.  Load the preset into FabFilter Pro-Q 3 to apply the correction curve.

## Reverse Engineering Findings (`.ffp`)

The FabFilter Pro-Q 3 preset format is a binary structure consisting of:

1.  **Header (20 bytes)**: Contains signature `FQ3p`, version, and total data size (in floats).
2.  **Band Data (Fixed Blocks)**: Each filter band consists of 13 floats (52 bytes).
    *   **Index 0**: Frequency (log2 scale)
    *   **Index 1**: Gain (dB)
    *   **Index 5**: Q Factor (mapped: `0.5 + 0.312 * log10(Q)`)
    *   **Index 6**: Filter Type (0=Bell, 1=Low Shelf, 2=Low Cut, 3=High Shelf, 4=High Cut, etc.)
    *   **Index 11**: **Chain Flag** (`1.0` = Has Next Band, `0.0` = Last Band). Critical for multi-band presets.
    *   **Index 12**: Enabled state (`1.0` = On, `0.0` = Off)
3.  **Footer**: Contains global parameters like Output Gain (stored as `dB / 36.0` at float offset 1).

## Utilities

### 1. Python Converter (`peq2ffp.py`)
A standalone CLI tool with zero dependencies. The binary template structure is embedded.

**Usage:**
```bash
python3 peq2ffp.py "filters.txt" [output.ffp]
```
If output filename is omitted, it defaults to the input name with `.ffp` extension.

### 2. Web Converter (`peq2ffp.html`)
A standalone HTML file implementing the same logic in JavaScript.

**Features:**
*   Runs locally in any browser (no server upload).
*   Drag-and-drop interface.
*   Dark Mode UI.
*   Generates downloadable `.ffp` files instantly.

## Input Format Support
The tools expect text files with lines formatted like:
```
Preamp: -7.9 dB
Filter 1: ON PK Fc 28 Hz Gain -0.4 dB Q 1.84
Filter 4: ON LSC Fc 107 Hz Gain -0.1 dB Q 0.70
```
Supports **PK** (Peak/Bell), **LSC** (Low Shelf), and **HSC** (High Shelf).