
import pypdf

pdf_path = "PLC_System Manual.pdf"
keywords = ["Chapter 5", "computer link", "read command", "R register", "tcp"]

try:
    reader = pypdf.PdfReader(pdf_path)
    print(f"Scanning {pdf_path} for communication details...")
    
    # Heuristic: Search for "Chapter 5" to find the start, then read a few pages
    start_page = -1
    for i in range(min(50, len(reader.pages))): # Check first 50 pages for the Chapter header
        text = reader.pages[i].extract_text()
        if "CHAPTER 5 COMMUNICATION" in text.upper():
            start_page = i
            print(f"Found Chapter 5 start at Page {i+1}")
            break
            
    if start_page != -1:
        # Read the first 10 pages of Chapter 5 to get an overview of supported methods
        for i in range(start_page, min(start_page + 10, len(reader.pages))):
             print(f"\n--- Page {i+1} ---")
             print(reader.pages[i].extract_text()[:1000]) # First 1000 chars
    else:
        print("Could not find 'CHAPTER 5 COMMUNICATION' in first 50 pages. Searching full text for keywords...")
        # Fallback keyword search
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if "computer link" in text.lower() or "read command" in text.lower():
                 print(f"Found keyword on Page {i+1}")
                 print(text[:500])
                 break

except Exception as e:
    print(f"Error: {e}")
