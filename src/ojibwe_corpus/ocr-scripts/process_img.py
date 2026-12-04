import numpy as np
import os, re
import cv2
from PIL import Image
from skimage import io
from skimage.transform import rotate
from skimage.color import rgb2gray
from deskew import determine_skew
from matplotlib import pyplot as plt
from pdf2image import convert_from_path


def split_pages_in_half(image):
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    height, width = gray.shape
    split_index = width // 2
    left = image[:, :split_index]
    right = image[:, split_index:]
    # plt.subplot(1, 2, 1)
    # plt.imshow(left)
    # plt.subplot(1, 2, 2)
    # plt.imshow(right)
    # plt.show()
    return left, right

def split_pages_by_spine(image):
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    height, width = gray.shape

    # slice_width = height//10
    # upper_img = gray[0:slice_width, :]
    # lower_img = gray[height-slice_width:height, :]

    # # try to find dark spine
    # ave_index = 0
    # for img in [upper_img, lower_img]:
    #     light_profile = np.sum(img, axis=0) # sum white along columns
    #     max_dark = np.argmin(light_profile)
    #     ave_index += max_dark
    #     print(f"max darkness {round(max_dark/width,2)}")
    # spine_x = ave_index // 2
    spine_x = np.argmin(np.sum(gray, axis=0))
    print(spine_x)


    # dark_profile = np.sum(255 - gray, axis=0)  # sum darkness along columns
    # spine_x = np.argmax(vertical_profile)
    # # the spine might be tilted. We'll get spine_x at the top and bottom of the page
    # print(spine_x)
    # print(image.shape)
    # # Split image at spine
    left = image[:, :spine_x]
    right = image[:, spine_x:]
    return left, right


# https://stackoverflow.com/questions/63164341/improving-image-deskew-using-python-and-opencv

def deskew(_img):
    image = io.imread(_img)
    if image.shape[2] == 4:
        image = image[:, :, :3]  # Drop alpha channel
    grayscale = rgb2gray(image)
    angle = determine_skew(grayscale)
    print(angle)
    rotated = rotate(image, angle, resize=True) * 255
    return rotated.astype(np.uint8)

def display_before_after(_original):
    plt.subplot(1, 2, 1)
    plt.imshow(io.imread(_original))
    plt.subplot(1, 2, 2)
    plt.imshow(deskew(_original))
    plt.show()

def split_pdf():
    image_dir = r"C:\Users\grace\ELF-Lab\ocr_scripts\indians-dont-cry\dpi200"
    image_files = [
        os.path.join(image_dir, f)
        for f in os.listdir(image_dir)
        if f.lower().endswith(".png")
    ]
    pages = [Image.open(f) for f in image_files]
    output_dir = r"C:\Users\grace\ELF-Lab\ocr_scripts\indians-dont-cry\to_ocr_dpi200"
    os.makedirs(output_dir, exist_ok=True)
    for i, img in enumerate(pages):
        left, right = split_pages_in_half(np.array(img))
        Image.fromarray(left).save(f"{output_dir}/p{i*2+2}_e.png")
        Image.fromarray(right).save(f"{output_dir}/p{i*2+3}_o.png")

split_pdf()