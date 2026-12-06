
import pypdf

pdf_path = "Operation manual(data).pdf"
try:
    reader = pypdf.PdfReader(pdf_path)
    print(f"Reading first 15 pages of {pdf_path} for Index/TOC...")
    for i in range(15):
        if i < len(reader.pages):
            print(f"\n--- Page {i+1} ---")
            print(reader.pages[i].extract_text())
except Exception as e:
    print(f"Error: {e}")
