
import pypdf

pdf_path = "Operation manual(data).pdf"
keywords = ["Protocol Type 2", "19 bytes", "20 bytes", "Checksum", "Header", "Footer", "Format error", "CM7509"]

try:
    reader = pypdf.PdfReader(pdf_path)
    print(f"Scanning {pdf_path} ({len(reader.pages)} pages) for Protocol details...")
    
    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        found = False
        for kw in keywords:
            if kw.lower() in text.lower():
                found = True
                
        if found:
            print(f"\n--- Page {i+1} Match ---")
            # Print lines containing the keywords
            lines = text.split('\n')
            for line in lines:
                for kw in keywords:
                    if kw.lower() in line.lower():
                         print(f"[{kw}]: {line.strip()}")
            
            # If "Protocol Type 2" explicitly mentioned, print more context
            if "Protocol Type 2".lower() in text.lower():
                 print("\n*** PROTOCOL TYPE 2 CONTEXT ***")
                 print(text[:1000])

except Exception as e:
    print(f"Error: {e}")
