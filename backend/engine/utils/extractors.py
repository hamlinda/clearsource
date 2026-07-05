"""
MODULE NAME: extractors.py

LAYMEN'S EVALUATION:
This utility file acts as the universal document reader for the application. It knows how to open and read plain text files, Word documents, and PDFs, returning a single block of text regardless of the original file format.

TECHNICAL EVALUATION:
A stateless utility module that provides safe extraction of textual data from various supported file formats (txt, md, py, json, csv, pdf, docx). It enforces a strict 10MB memory-safety limit before attempting to parse files via `pypdf` or `python-docx`.

INTERNAL CONNECTIONS:
- Inputs from: `src.agents.orchestrator.PlagiarismOrchestrator`
- Outputs to: None (returns primitive string data).
"""
import os
from pypdf import PdfReader
from docx import Document

def extract_text_from_file(file_path: str) -> str:
    """
    Safely extracts raw text content from the specified file path.

    It supports multiple formats including plain text (TXT, MD, PY, JSON, CSV),
    Portable Document Format (PDF), and Microsoft Word (DOCX). Before extraction,
    it enforces a hard 10MB file size limit to prevent out-of-memory errors
    or Denial of Service (DoS) attacks.

    Args:
        file_path (str): The absolute or relative path to the file to be extracted.

    Returns:
        str: The fully extracted textual content of the file as a single string.

    Raises:
        FileNotFoundError: If the specified file does not exist.
        ValueError: If the file size exceeds 10MB or if the file extension is unsupported.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    # Check file size (max 10MB to avoid memory issues/DoS)
    file_size = os.path.getsize(file_path)
    if file_size > 10 * 1024 * 1024:
        raise ValueError("File exceeds maximum allowed size (10MB).")

    _, ext = os.path.splitext(file_path.lower())
    
    if ext in ['.txt', '.md', '.py', '.json', '.csv']:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
            
    elif ext == '.pdf':
        text_content = []
        reader = PdfReader(file_path)
        for page in reader.pages:
            text = page.extract_text()
            if text:
                text_content.append(text)
        return "\n".join(text_content)
        
    elif ext == '.docx':
        text_content = []
        doc = Document(file_path)
        for para in doc.paragraphs:
            if para.text:
                text_content.append(para.text)
        return "\n".join(text_content)
        
    else:
        raise ValueError(f"Unsupported file extension: {ext}")
