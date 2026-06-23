import pypdf
import os

# SCANNER FOR PORT 20000 / PLC
# SCANNER FOR PORT 20000 / PLC
txt_path = r"C:\Users\matti\OneDrive\SoftwareDevelopment\Industrial Controls\manual_texts\Operation manual(data).pdf.txt"
keywords = ["20000", "PLC Interface", "Socket", "TCP", "UDP", "header"]

try:
    print(f"Scanning {txt_path}...")
    with open(txt_path, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()
    
    lines = content.split('\n')
    for i, line in enumerate(lines):
        if any(k.lower() in line.lower() for k in keywords):
             # Print context (previous 2 lines and next 2 lines)
             print(f"\n--- Line {i} Match ---")
             start = max(0, i-2)
             end = min(len(lines), i+3)
             for j in range(start, end):
                 prefix = ">> " if j == i else "   "
                 print(f"{prefix}{lines[j].strip()}")

except Exception as e:
    print(f"Error: {e}")
