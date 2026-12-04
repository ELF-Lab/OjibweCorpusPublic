import pytesseract
from pdf2image import convert_from_path
from PIL import Image
import logging, os, re
import pymupdf

TESS_PATH = 'C:\\Program Files\\Tesseract-OCR\\tesseract.exe'
OJI_LABEL = 'ojiv2' # 'ojiv2', 'eng' for Tesseract's pretrained English model


def pdf_to_text_without_ocr(pdf_path, pagerange, alt=False, text_dict={}, ojibwefirst=False):
    doc = pymupdf.open(pdf_path)
    pagenums = [page for start, end in pagerange for page in range(start, end + 1)]
    is_en = False if ojibwefirst else True 
    lang = OJI_LABEL
    for i, pagenum in enumerate(pagenums):
        # logging.warning("on page " + str(pagenum))
        page = doc[pagenum - 1]
        if alt and is_en:
            lang = 'eng'
            is_en = False
        elif alt and not is_en:
            lang = OJI_LABEL   
            is_en = True
        text_dict[pagenum] = [lang, page.get_text("text")]
    
    return text_dict

def pdf_to_text(pdf_path, pagerange, alt=False, text_dict={}, ojibwefirst=False, config='--psm 6'):
    
    if TESS_PATH:
        pytesseract.pytesseract.tesseract_cmd = TESS_PATH
    
    images = []
    for r in pagerange:
        print(r)
        images.extend(convert_from_path(pdf_path, dpi=200, first_page=r[0], last_page=r[1], fmt='png', output_folder='to_ocr'))

    
    is_en = False if ojibwefirst else True
    lang = OJI_LABEL
    pagenums = [page for start, end in pagerange for page in range(start, end + 1)]

    for i, pagenum in enumerate(pagenums):
        logging.warning("on page " + str(pagenum))
        image = images[i]
        if alt and is_en:
            lang = 'eng'
            is_en = False
        elif alt and not is_en:
            lang = OJI_LABEL   
            is_en = True
        text_dict[pagenum] = [lang, pytesseract.image_to_string(image,lang=lang, config=config)]
        break
    return text_dict

def images_to_text(directory, text_dict={}, ojibwefirst=False, config='--psm 6'):
    # expects proper naming. eg p135_e
    
    if TESS_PATH:
        pytesseract.pytesseract.tesseract_cmd = TESS_PATH
    image_files = [os.path.join(directory, f) for f in os.listdir(directory) if f.lower().endswith(".png")]
    
    is_en = False if ojibwefirst else True
    lang = OJI_LABEL
    for file in image_files:
        match = re.search(r'p(\d+)', file)
        if match:
            pagenum = int(match.group(1))
            print(f"Page number: {pagenum}")
        
        logging.warning("on page " + str(pagenum))

        is_en = True if pagenum % 2 == 0 else False # hardcoded
        if is_en:
            lang = 'eng'
            is_en = False
            text_dict[pagenum] = ['eng', pytesseract.image_to_string(file,lang='eng', config=config)]
        elif not is_en:
            lang = OJI_LABEL   
            is_en = True
            text_dict[pagenum] = ['oji', pytesseract.image_to_string(file,lang=lang, config=config)]
        
    return text_dict

# modify
def get_page_label(pdf_page, offset, lang_label=None, option=None):
    if not option:
        return f"\n<PG {str(pdf_page+offset)} {lang_label}>\n" # default
    elif option == "twotoone": # two book pages to one pdf page. Here offset should be the pdf page when book page is 0 or 1 
        return f"\n<PG {str((pdf_page - offset) * 2)} {lang_label}>\n"

PSM = '--psm 3'
pagerange_oji = []
pagerange_alt = []
text_dict = {}

offset = 0
pagerange_alt = [[2,175]] # 2 175
file = r"C:\Users\grace\ELF-Lab\ocr_scripts\indians-dont-cry\to_ocr_dpi200"

outputfile = r"C:\Users\grace\ELF-Lab\ocr_scripts\indians-dont-cry\indians-dont-cry_part1_psm3_dpi200_ojiv2.txt"
text_dict = images_to_text(file, text_dict=text_dict, ojibwefirst=False, config=PSM)

with open(outputfile, "w", encoding="utf-8") as f:
    for pagenum, page in dict(sorted(text_dict.items())).items():
        print(page)
        logging.warning("printing page " + str(pagenum))
        lang_label = 'O' if page[0] == 'oji' else 'E'
        f.write(get_page_label(pagenum, offset, lang_label))
        f.write(page[1])
        # break
