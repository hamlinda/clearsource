import os
from pypdf import PdfReader
from docx import Document

def extract_text_from_file(file_path: str) -> str:
    """
    Safely extracts text from txt, md, pdf, or docx files.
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
