
import pypdf

pdf_path = "Operation manual(data).pdf"
# Pages are 0-indexed in pypdf, so subtract 1 from the manual's page numbers
# Focusing on likely "Command List" sections
pages_to_scan = range(19, 35) # Focusing on Position (Manual pgs 20-35)
pages_to_scan_modal = range(94, 110) # Focusing on PLC/Modal (Manual pgs 95-110)

try:
    reader = pypdf.PdfReader(pdf_path)
    print(f"Extracting protocol details from {pdf_path}...")

    print("\n--- POSITION COMMAND CANDIDATES (Pages 20-35) ---")
    for i in pages_to_scan:
        if i < len(reader.pages):
            text = reader.pages[i].extract_text()
            # Look for lines that might be commands
            lines = text.split('\n')
            for line in lines:
                if "%" in line or "Command" in line or "Response" in line:
                     # Filter for lines that look like definitions
                     if len(line) < 100: 
                        print(f"[Pg {i+1}] {line.strip()}")

    print("\n--- MODAL/PLC COMMAND CANDIDATES (Pages 95-110) ---")
    for i in pages_to_scan_modal:
        if i < len(reader.pages):
            text = reader.pages[i].extract_text()
            lines = text.split('\n')
            for line in lines:
                 if "%" in line or "Modal" in line or "R register" in line:
                    if len(line) < 100:
                        print(f"[Pg {i+1}] {line.strip()}")

except Exception as e:
    print(f"Error: {e}")
