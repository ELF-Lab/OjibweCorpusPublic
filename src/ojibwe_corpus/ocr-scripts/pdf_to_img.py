import numpy as np
import os
import cv2
from PIL import Image
from skimage import io
from skimage.transform import rotate
from skimage.color import rgb2gray
from deskew import determine_skew
from matplotlib import pyplot as plt
from pdf2image import convert_from_path

pg_i = 9
pg_f = 24
# Convert PDF to images
output_dir = r"C:\Users\grace\ELF-Lab\ocr_scripts\indians-dont-cry\dpi200"
os.makedirs(output_dir, exist_ok=True)
pages = convert_from_path(r"C:\Users\grace\ELF-Lab\ocr_scripts\1.pdf", first_page=pg_i, last_page=pg_f, fmt='png', dpi=200, output_folder=output_dir, output_file="indians-dont-cry")



