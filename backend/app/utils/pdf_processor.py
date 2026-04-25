"""PDF text extraction with multiple fallback methods"""

import os
from pathlib import Path
from typing import Optional


def extract_text_with_pdfplumber(pdf_path: str) -> Optional[str]:
    """Extract text from PDF using pdfplumber (better handling)"""
    try:
        import pdfplumber

        text_content = []
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                if text:
                    text_content.append(f"--- Page {page_num} ---\n{text}")

        return "\n\n".join(text_content) if text_content else None
    except Exception as e:
        print(f"pdfplumber extraction failed: {e}")
        return None


def extract_text_with_pypdf(pdf_path: str) -> Optional[str]:
    """Extract text from PDF using pypdf (fallback)"""
    try:
        from pypdf import PdfReader

        text_content = []
        with open(pdf_path, "rb") as file:
            reader = PdfReader(file)
            for page_num, page in enumerate(reader.pages, 1):
                text = page.extract_text()
                if text.strip():
                    text_content.append(f"--- Page {page_num} ---\n{text}")

        return "\n\n".join(text_content) if text_content else None
    except Exception as e:
        print(f"pypdf extraction failed: {e}")
        return None


def extract_text_with_pymupdf(pdf_path: str) -> Optional[str]:
    """Extract text from PDF using PyMuPDF (best quality)"""
    try:
        import fitz  # PyMuPDF

        text_content = []
        doc = fitz.open(pdf_path)
        for page_num, page in enumerate(doc, 1):
            text = page.get_text()
            if text.strip():
                text_content.append(f"--- Page {page_num} ---\n{text}")

        doc.close()
        return "\n\n".join(text_content) if text_content else None
    except Exception as e:
        print(f"PyMuPDF extraction failed: {e}")
        return None


def extract_pdf_text(pdf_path: str, output_txt: Optional[str] = None) -> bool:
    """Extract text from PDF with multiple fallback methods

    Args:
        pdf_path: Path to PDF file
        output_txt: Optional path to save extracted text as TXT file

    Returns:
        True if extraction successful, False otherwise
    """
    if not os.path.exists(pdf_path):
        print(f"PDF file not found: {pdf_path}")
        return False

    # Try extraction methods in order of preference
    methods = [
        ("pdfplumber", extract_text_with_pdfplumber),
        ("PyMuPDF", extract_text_with_pymupdf),
        ("pypdf", extract_text_with_pypdf),
    ]

    extracted_text = None
    for method_name, method_func in methods:
        print(f"Trying {method_name}...")
        extracted_text = method_func(pdf_path)
        if extracted_text and len(extracted_text.strip()) > 50:
            print(f"✅ Successfully extracted using {method_name}")
            break

    if not extracted_text:
        print("❌ Failed to extract text from PDF")
        return False

    # Save as TXT if specified
    if output_txt:
        try:
            with open(output_txt, "w", encoding="utf-8") as f:
                f.write(extracted_text)
            print(f"✅ Saved extracted text to: {output_txt}")
            return True
        except Exception as e:
            print(f"Error saving text file: {e}")
            return False

    return True


if __name__ == "__main__":
    # Example usage
    pdf_file = "./documents/sample.pdf"
    txt_file = "./documents/sample_extracted.txt"

    if os.path.exists(pdf_file):
        extract_pdf_text(pdf_file, txt_file)
