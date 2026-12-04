import pdfplumber


def getChapter(filepath, pagemin, pagemax):
    """
    Extract text from a PDF in range [pagemin, pagemax].
    Returns a list of strings, with one string per page.
    """
    text_list = []
    # convert to 0-based index
    pageminim = pagemin - 1

    with pdfplumber.open(filepath) as pdf:
        for page_num in range(pageminim, pagemax, 1):
            page = pdf.pages[page_num]
            text = page.extract_text()
            text_list.append(text)
    
    return text_list

def cleanChapter(rawtext, divider):
    """
    Insert divider (passed as arg) between pages. 
    Returns a list as [page0, divider, page1, divider, ...]
    """
    # make a new list, adding a placeholder for text
    # e.g. [None, divider, None, divider, ...]
    clean_text = [None, divider] * len(rawtext)
    # fill in place holders for text with elements in rawtext
    # e.g [page0, divider, page1, divider, ...]
    clean_text[0::2] = rawtext
    return clean_text

def toClean(ch_num, page_start, page_end, filepath="Portage_Lake.pdf"):
    """
    Read a chapter's pages from pdf, and add <PG > headers between pages.
    Returns a .txt file with the cleaned chapter. 
    """
    chapter = getChapter(filepath, page_start, page_end)
    clean_chapter = cleanChapter(chapter, "\n<PG >\n")
    return makeFile(clean_chapter, f"ch_{ch_num}_to_be_cleaned.txt")