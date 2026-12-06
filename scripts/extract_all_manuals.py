
import os
import pypdf

def extract_text_from_pdfs():
    # Create output directory
    output_dir = "manual_texts"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"Created directory: {output_dir}")

    # Find all PDF files in current directory
    pdf_files = [f for f in os.listdir('.') if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print("No PDF files found in the current directory.")
        return

    print(f"Found {len(pdf_files)} PDF files. Starting extraction...")

    for pdf_file in pdf_files:
        try:
            print(f"Processing: {pdf_file}")
            reader = pypdf.PdfReader(pdf_file)
            text_content = []
            
            # Extract text from each page
            for i, page in enumerate(reader.pages):
                text = page.extract_text()
                if text:
                    text_content.append(f"--- Page {i+1} ---\n{text}\n")
            
            # Save to text file
            output_filename = os.path.join(output_dir, f"{pdf_file}.txt")
            with open(output_filename, "w", encoding="utf-8") as f:
                f.write("".join(text_content))
            
            print(f"  -> Saved to {output_filename} ({len(reader.pages)} pages)")
            
        except Exception as e:
            print(f"  -> Error processing {pdf_file}: {e}")

if __name__ == "__main__":
    extract_text_from_pdfs()
