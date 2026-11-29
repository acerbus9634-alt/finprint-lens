from pathlib import Path
import io
import fitz
from PIL import Image
import pytesseract

def extract_document(path: Path):
    pages=[]
    if path.suffix.lower()==".pdf":
        with fitz.open(path) as pdf:
            for i,page in enumerate(pdf):
                text=page.get_text("text").strip()
                if len(text)<20:
                    pix=page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False)
                    image=Image.open(io.BytesIO(pix.tobytes("png")))
                    try: text=pytesseract.image_to_string(image).strip()
                    except pytesseract.TesseractNotFoundError: text=""
                pages.append({"page_number":i+1,"text":text})
    elif path.suffix.lower() in {".jpg",".jpeg",".png"}:
        image=Image.open(path).convert("RGB")
        try: text=pytesseract.image_to_string(image).strip()
        except pytesseract.TesseractNotFoundError: text=""
        pages=[{"page_number":1,"text":text}]
    else: raise ValueError("Unsupported document type.")
    if not pages or not any(p["text"].strip() for p in pages):
        raise ValueError("No readable text found. Check the file or install Tesseract OCR.")
    return pages
