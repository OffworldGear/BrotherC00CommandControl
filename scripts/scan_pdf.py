
import pypdf
import os

pdf_path = "Operation manual(data).pdf"
keywords = ["External command", "Output data", "Command list", "Request data", "Position", "Modal", "Tool data", "PLC"]

try:
    reader = pypdf.PdfReader(pdf_path)
    print(f"Scanning {pdf_path} ({len(reader.pages)} pages)...")
    
    matches = {}
    
    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        for kw in keywords:
            if kw.lower() in text.lower():
                if kw not in matches:
                    matches[kw] = []
                matches[kw].append(i + 1)
                
                # Print a snippet if "External command" or "Command list" is found to verify it's the right section
                if kw in ["External command", "Command list"] and len(matches[kw]) < 3:
                     print(f"--- Page {i+1} snippet ({kw}) ---")
                     print(text[:500]) # Print first 500 chars

    print("\n--- Search Results (Page Numbers) ---")
    for kw, pages in matches.items():
        print(f"{kw}: {pages[:10]}..." if len(pages) > 10 else f"{kw}: {pages}")

except Exception as e:
    print(f"Error: {e}")
