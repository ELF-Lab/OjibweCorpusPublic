import pdfplumber
import pandas as pd
import os

    
# This is Cindy's getChapter() function
def getTextFromPageRange(filepath, pagerange=None, alternating=False):
    '''If pagerange is None or "all", process the entire pdf. Otherwise, expect pagerange to be a tuple (pagemin, pagemax).
    Returns a dict where keys are pdf page numbers and values are strings containing the text on that page.
    Note that pagerange uses zero-based indexing, but the dict keys are one-based.'''
    text_dict = {}

    
    print(f"\nProcessing {filepath}. Preview:\n")
    with pdfplumber.open(filepath) as pdf:

        pagemin, pagemax = pagerange[0], pagerange[1]

        step = 1 if not alternating else 2
        for page_num in range(pagemin, pagemax, step):
            page = pdf.pages[page_num]
            text = page.extract_text()
            text_dict[page_num+1] = text
            print(f"Page {page_num + 1}: {' '.join(text.split()[:10])}")

    
    return text_dict


def word_count(value):
    if isinstance(value, list):
        return sum(len(s.split()) for s in value)
    else:
        return len(value.split())


def getFullPageRange(file):
    with pdfplumber.open(file) as pdf:
        return (0, len(pdf.pages))



# pass in a string specifying page ranges.
# separate ranges are separated by commas, and ranges are specified with dashes
# eg "1, 13, 14-17"
# Returns a list of tuples (pagemin, pagemax)
def getPageRangesFromString(str):
    '''Returns pdf page ranges. Indexing is zero-based.'''
    str = str.replace(" ", "")
    ranges_str = str.split(",")
    ranges_int = []

    if str == "all":
        return "all"
    
    elif str == "":
        return "none"

    for r in ranges_str:
        if "-" in r:  
            min, max = map(int, r.split("-"))
        else:
            page = int(r)
            min, max = page, page
        ranges_int.append((min-1, max))
    
    return ranges_int

def makeFile(text, filepath):
    with open(filepath, "w", encoding='utf-8') as write_txt:
        write_txt.writelines(text)

