# Ojibwe Corpus

Welcome to the repository for the Ojibwe Corpus! The current state of the project is updated through [Google Drive](https://docs.google.com/spreadsheets/d/1A097DReGhJq_9SOGsnhgUIpzsQwa1y6mIagXO4RxI4o/edit?usp=sharing). Please update it accordingly when you make changes.

## What is this? 
This repo stores the cleaned Ojibwe texts, and contains code for reading PDF files and .txt file conversion. <br>
The general pipeline for text processing is:

```
.txt → .xml → .vrt
```

**.txt:** cleaned .txt file, contains Ojibwe texts, stories, etc. <br>
**.xml:** intermediate .xml file, serves as a readable format to check parsing. <br>
**.vrt:** final .vrt file, used for upload to the [Korp](https://spraakbanken.gu.se/korp/#?lang=eng) database.

## Requirements
- [foma](https://fomafst.github.io/) (for error-checking and the Ojibwe FST)
- [cg3](https://edu.visl.dk/cg3/chunked/installation.html) (for disambiguation with the Ojibwe FST)

## Setup 

1. **Create and activate Conda environment**

    From the repository root run:

    ```bash
    conda env create -f environment.yml
    conda activate ojibwe_corpus
    ```

    If you already have the env, in case of env updates run:

    ```bash
    conda env update -f environment.yml
    ```

2. **Install package in editable mode**

    From repo root run:
    ```bash
    pip install -e .
    ```

3. **Choose editor**

    **VS Code**: Select `ojibwe_corpus` env as Python interpreter when running notebooks.

    **Jupyter**: Run `jupyter lab` and choose `ojibwe_corpus` as kernel.

## Workflow
The purpose of the repository is to convert physical Ojibwe texts into searchable corpora at [Korp](https://spraakbanken.gu.se/korp/#?lang=eng). The workflow is:

1. **Scan the physical texts**.  
2. **Convert scanned images or PDFs to .txt files with OCR.** We use the open-source OCR engine [Tesseract](https://github.com/tesseract-ocr/tesseract)'s API; see [tesseract_ocr.py](src/ojibwe_corpus/ocr-scripts/tesseract_ocr.py). (Tesseract's base English model can be used -- fine-tuning is possible but not present in this repository. Contact [Grace](https://github.com/gracemyz) for source files for finetuning with Tesseract). 
3. **Convert the OCR output to our custom .txt structure.** The .xml conversion expect a .txt file with certain formatting (i.e. specific headings, page numbers, and other typographical details). Some formatting is handled in the OCR script above, but for the most part this is done manually. See the [style guide](https://docs.google.com/spreadsheets/d/1A097DReGhJq_9SOGsnhgUIpzsQwa1y6mIagXO4RxI4o/edit?usp=sharing) for more details.
4. **Clean and correct the .txt file**. We expect a large number of errors in the .txt files arising from the OCR step. Here we manually correct any errors by comparing the .txt file to the source scans. (Error reports can help here -- see the next section.)
5. **Convert the cleaned .txt file to a structured .xml file.** The .xml file serves as an intermediate step between the still mostly "raw" .txt file and the .vrt format that will be uploaded to the corpus server. It contains FST readings not present in the former, and is considerably more readable than the latter.
6. **Convert the .xml file to the .vrt format used by Korp**. See the `src/tovrt.py` script.

A secondary purpose is to fill missing gaps in our Ojibwe FST. The workflow is:

1. Run an Ojibwe text through the FST, collating any tokens that the FST failed to parse into an "error" report. These can be true errors arising from e.g. typos or OCR mistakes, or simply gaps in the FST.
2. Update the FST.


## Storybooks
### Main modules
- [cg3_process.py](src/ojibwe_corpus/txt_parsing/cg3_process.py). Functions for disambiguation via subprocess calls to `cg3`. For updates to this and to the .cg3 grammar file, contact [Matthias](https://github.com/mdiederichsen).
- [flookup_process.py](src/ojibwe_corpus/txt_parsing/flookup_process.py). Functions for FST parsing via subprocess calls to `foma`. 
- [tools.py](src/ojibwe_corpus/txt_parsing/tools.py). Miscellaneous tools related to xml creation and error-checking. Probably outdated in a few places.
- [xml_tools.py](src/ojibwe_corpus/txt_parsing/xml_tools.py). Tools for converting a cleaned storybook .txt file to .xml.
- [tovrt.py](src/ojibwe_corpus/txt_parsing/tovrt.py). Script for converting a .xml file to a .vrt file that can be uploaded to Korp. 

### Creating a .xml file
1. Check that the `FOMABIN_PATH` variable in [flookup_process.py](src/ojibwe_corpus/txt_parsing/flookup_process.py) points to the most up-to-date Ojibwe FST binary.
2. Check that the `GRAMMAR_PATH` variable in [cg3_process.py](src/ojibwe_corpus/txt_parsing/cg3_process.py) points to the most up-to-date Ojibwe grammar file.
3. In [process_example.ipynb](notebooks/example_processing/process_example.ipynb):
    - Update the file paths to point to the .txt file to be processed.
    - In cell 5, set the `filepath` variable to point to th cleaned .txt file(s) to be converted to .xml. Can also pass in a list of cleaned `.txt` files. Run the cell.
    - Run cell 6 to create the `.xml` file and `.csv` error report.

### Creating an error report
#### From a .xml file
In `notebooks/example_processing/process_example.ipynb`, the error report is created by scanning the .xml file for `+?` readings (which is how we signify that the FST failed to parse a certain word).
An error report can be created from any existing .xml with the `list_errors_from_xml()` function in ``src/ojibwe_corpus/txt_parsing/xml_tools.py`.

#### From a .txt file
If all we need is an error report, then starting from the .xml file is unnecessarily slow, because the .xml creation step also does disambiguation. For the error report, we can stop as soon as the FST finds any possible reading for a token -- there's no need to disambiguate between multiple readings. Also, disambiguation requires the token's context, whereas an error report can reference a list of known parsable words to save time (i.e. skipping known tokens instead of feeding them through the FST again).

So it's a good idea to have a script that efficiently creates the error report directly from the cleaned .txt file (and maybe a list of known words). We used to have this -- see the functions called in `notebooks/fst_error_report.ipynb` -- but those functions haven't been maintained since we replaced the `fst_runtime` API with direct calls to `foma`. 

## Journals
Journals are not yet fully handled due to formatting discrepancies.

## Resources
**pdfplumber Documentation:**
https://azhar-sayyad.medium.com/a-step-by-step-guide-to-parsing-pdfs-using-the-pdfplumber-library-in-python-c12d94ae9f07
https://pypi.org/project/pdfplumber-aemc/0.5.28/

**PyPDF Documentation:**
https://pypdf2.readthedocs.io/en/1.27.12/user/installation.html
https://www.youtube.com/watch?v=0B5N6Xt5K8Q
