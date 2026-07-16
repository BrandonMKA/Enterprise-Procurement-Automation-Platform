import pytesseract
from PIL import Image

def ocr_page_tesseract(pil_img: Image.Image) -> str:
    if pil_img.mode != "RGB":
        pil_img = pil_img.convert("RGB")

    w, h = pil_img.size
    pil_img = pil_img.resize((int(w * 1.5), int(h * 1.5)))

    config = "--oem 1 --psm 6"
    return pytesseract.image_to_string(pil_img, config=config) or ""