# Ojibwe Corpus

Welcome to the repository for the Ojibwe Corpus! This repo stores cleaned Ojibwe texts, and contains code for reading PDF files and TXT file conversion. The general pipeline for text processing is:

```
.txt → .xml → .vrt
```

**.txt:** cleaned TXT file, contains Ojibwe texts, stories, etc. <br>
**.xml:** intermediate/final XML file, serves as a readable format to check parsing. <br>
**.vrt:** final VRT file, used for upload to the University of Alberta Alt-Lab instance of [Korp](https://korp.altlab.dev/) ([original](https://spraakbanken.gu.se/korp/#?lang=eng)).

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
2. **Convert scanned images or PDFs to TXT files with OCR.** We use the open-source OCR engine [Tesseract](https://github.com/tesseract-ocr/tesseract)'s API; see [tesseract_ocr.py](src/ojibwe_corpus/ocr-scripts/tesseract_ocr.py). (Tesseract's base English model can be used -- fine-tuning is possible but not present in this repository.) 
3. **Convert the OCR output to our custom TXT structure.** The XML conversion expect a TXT file with certain formatting (i.e. specific headings, page numbers, and other typographical details). Some formatting is handled in the OCR script above, but for the most part this is done manually. See the [example TXT](#txt-files) for more details.
4. **Clean and correct the TXT file**. We expect a large number of errors in the TXT files arising from the OCR step. Here we manually correct any errors by comparing the TXT file to the source scans. (Error reports can help here -- see the next section.)
5. **Convert the cleaned TXT file to a structured XML file.** The XML file is a processed TXT file, containing FST analyses not present in the original TXT, and is considerably more readable than the subsequent VRT files. The .vml files for Oshkaabewis are also read by the [Language Explorer](https://elflab.linguistics.ubc.ca/ojibwe-reader-pilot/index.html).
6. **Convert the XML file to the VRT format used by Korp**. See the `src/tovrt.py` script.

A secondary purpose is to fill missing gaps in our Ojibwe FST. The workflow is:

1. Run an Ojibwe text through the FST, collating any tokens that the FST failed to parse into an "error" report. These can be true errors arising from e.g. typos or OCR mistakes, or simply gaps in the FST.
2. Update the FST.


## Storybooks
### Main modules
- [cg3_process.py](src/ojibwe_corpus/txt_parsing/cg3_process.py). Functions for disambiguation via subprocess calls to `cg3`. For updates to this and to the .cg3 grammar file, contact [Matthias](https://github.com/mdiederichsen).
- [flookup_process.py](src/ojibwe_corpus/txt_parsing/flookup_process.py). Functions for FST parsing via subprocess calls to `foma`. 
- [tools.py](src/ojibwe_corpus/txt_parsing/tools.py). Miscellaneous tools related to xml creation and error-checking. Probably outdated in a few places.
- [xml_tools.py](src/ojibwe_corpus/txt_parsing/xml_tools.py). Tools for converting a cleaned storybook TXT file to XML.
- [tovrt.py](src/ojibwe_corpus/txt_parsing/tovrt.py). Script for converting a XML file to a VRT file that can be uploaded to Korp. 

### Creating a XML file
1. Check that the `FOMABIN_PATH` variable in [flookup_process.py](src/ojibwe_corpus/txt_parsing/flookup_process.py) points to the most up-to-date Ojibwe FST binary.
2. Check that the `GRAMMAR_PATH` variable in [cg3_process.py](src/ojibwe_corpus/txt_parsing/cg3_process.py) points to the most up-to-date Ojibwe grammar file.
3. In [process_example.ipynb](notebooks/example_processing/process_example.ipynb):
    - Update the file paths to point to the TXT file(s) to be processed.
    - In cell 5, set the `filepath` variable to point to th cleaned TXT file(s) to be converted to XML. Can also pass in a list of cleaned `.txt` files. Run the cell.
    - Run cell 6 to create the `.xml` file and `.csv` error report.

### Creating an error report
#### From a XML file
In `notebooks/example_processing/process_example.ipynb`, the error report is created by scanning the XML file for `+?` readings (which is how we signify that the FST failed to parse a certain word).
An error report can be created from any existing XML with the `list_errors_from_xml()` function in `src/ojibwe_corpus/txt_parsing/xml_tools.py`.

#### From a TXT file
If all we need is an error report, then starting from the XML file is unnecessarily slow, because the XML creation step also does disambiguation. For the error report, we can stop as soon as the FST finds any possible reading for a token -- there's no need to disambiguate between multiple readings. Also, disambiguation requires the token's context, whereas an error report can reference a list of known parsable words to save time (i.e. skipping known tokens instead of feeding them through the FST again).

So it's a good idea to have a script that efficiently creates the error report directly from the cleaned TXT file (and maybe a list of known words). We used to have this -- see the functions called in `notebooks/fst_error_report.ipynb` -- but those functions haven't been maintained since we replaced the `fst_runtime` API with direct calls to `foma`. 

## File Specifications for TXT and XML

### TXT Files

TXT files are generated from the OCR of a text scan, cleaned, corrected, and annotated. 

An example of formatted TXT is given below. 


```HTML
<TITLE Example Title>
<SPEAKER {NAME1 Jane Doe} {NAME2 Nimkii} {AFFILIATION Aazhomog community, Mille Lacs} {BIRTHDATE 1999-12-31} {GENDER woman}>
<TRANSCRIBER Chato Ombishkebines Gonzalez>
<EDITOR Michael Migizi Sullivan Sr., John D. Nichols, Susan S. Smith>
<YEAR 2026>

<CH 1 Gaa-onjikaamagak o'ow/Introduction>

<PG 2 O>
[1] Note that this chapter has the same speaker as the text overall.

<PG 3 E>
[2] Speaker attributes can be written in any order in the format {ATTRIBUTE text text text} and no attribute is mandatory. 
Possible attributes are: NAME1, NAME2, AFFILIATION, BIRTHDATE, GENDER.


<CH 2 The Muppet Movie>
<SPEAKER {NAME1 Kermit the Frog} {AFFILIATION The Muppets}>
<SPEAKER {NAME1 Miss Piggy} {NAME2 Ms. Piggy} {AFFILIATION The Muppets} {GENDER woman}>

<PG 4 O>
[3] Note that this chapter has its own speaker.
```

## XML Files 

.xml files can be generated by running the `processing` Jupyter Notebooks on an annotated TXT file; in particular, it runs `multichapter_to_xml(filename, fst_version)` from  `src/ojibwe_corpus/txt_parsing/xml_tools.py`. 

A mock XML is given below. Note that the indentation will not necessarily be in every XML file; it is here for readability.

```XML
<root>
    <div>
        <title en="Aanjikiing">Aanjikiing</title>
        <speaker 
            name1="Lee Staples" 
            name2="" 
            affiliation="Aazhoomog" 
            birthdate="1969" 
            gender="">
                Lee Staples
        </speaker>
        <editor en="John Nichols">John Nichols</editor>
        <transcriber>Chato Ombishkebines Gonzalez</transcriber>
        <year>2015</year>
        <fst_version>ojibwe20260711</fst_version>
        <date_generated>2026-07-13</date_generated>
        <chapter 
            num="1" 
            ojb_title="Gaa-onjikaamagak o'ow" 
            eng_title="Introduction"
            transcriber="Chato Ombishkebines Gonzalez"
            retranscriber="Anton Treuer">
                <chapter_speaker
                    name1="Lee Staples"
                    name2=""
                    affiliation="Aazhoomog"
                    birthdate="1969" 
                    gender="" />
                <paragraph num="1" page_ojb="2" page_eng="3">
                    <text_eng>My name is Obizaan.</text_eng>
                    <text_ojb>
                        <sentence num="1">
                            <sent_text>Obizaan indizhinikaaz.</sent_text>
                            <token word="obizaan">
                                <fst_output lemma="obizaan" analysis="obizaan+?" />
                            </token>
                            <token word="indizhinikaaz">
                                <fst_output lemma="izhinikaazo"
                                    analysis="izhinikaazo+VAI+Ind+Pos+Neu+1SgSubj" />
                            </token>
                        </sentence>
                </paragraph>
        </chapter>
        <chapter num="2" ojb_title="WAABOOZ" eng_title="WAABOOZ" transcriber="Chato Ombishkebines Gonzalez">
            <chapter_speaker name1="A. Mosay" name2="" affiliation="Aazhoomog" birthdate="" gender="" />
            <chapter_speaker name1="B. Mosay" name2="" affiliation="Aazhoomog" birthdate="" gender="" />
            <paragraph num="1" page_ojb="5" page_eng="">
                <text_eng />
                <text_ojb>
                    <sentence num="1">
                        <sent_text>Mii i'iw.</sent_text>
                        <token word="mii">
                            <fst_output lemma="mii" analysis="mii+ADVPred" />
                        </token>
                        <token word="i'iw">
                            <fst_output lemma="i'iw" analysis="PRONDem+i'iw+NI+Sg" />
                        </token>
                    </sentence>
                </text_ojb>
            </paragraph>
        </chapter>
    </div>
</root>
```

## Glossary

| TXT Tag  | XML Tag  | Parent    | Attributes    | Description   |
| :---     | :---                 | :---      | :---          | :---          |
|  | root                |           |            | The root node of the XML tree. |
|  | div                 | root      |            | Parent of metadata and text. |
| TITLE | title             | div       | en            | The title of the text (e.g. a book). The TXT uses a `/` to separate the Ojibwe title from its English translation, if one exists. <ul><li>en: English title. Can be the same as the Ojibwe title.</li></ul> |
| SPEAKER | speaker         | div       | name1, name2, affiliation, birthdate, gender | The main producer of the Ojibwe words. If spoken and transcribed, this describes the speaker. If written directly into Ojibwe, this describes the author. A text may contain multiple speakers. <ul><li>name1: The name most frequently used by the speaker for the texts that we have.</li><li>name2: An alternate name for the same speaker, e.g. their English name, if name1 was their Ojibwe name.</li><li>affiliation: Tied to the dialect of the speaker. The community, tribe, hometown, etc. of the speaker.</li><li>birthdate: Year that the speaker was born.</li><li>gender: Gender of the speaker, if known.</li></ul> |
| TRANSCRIBER | transcriber | div | en | The transcriber of the text, if it was originally spoken. The TXT uses a `/` to separate the Ojibwe name from its English equivalent, if one exists. Multiple transcribers are comma-separated. Optional. |
| EDITOR | editor | div | en | If the text is a collection of works, the person who compiled the works together. The TXT uses a `/` to separate the Ojibwe name from its English equivalent, if one exists. Multiple editors are comma-separated. Optional. |
| YEAR | year               | div          |         | The year that the text was originally created or spoken. |
|  | fst_version          | div         |         | The filename of the FST that was used to generate the XML file. |
|  | date_generated |     div           |        | The date the XML was generated. 
| SECTION | section     | div              | num, ojb_title, eng_title      | The section of a text, if it is divided into multiple parts. The TXT uses a `/` to separate the Ojibwe section title from its English translation, if one exists. Optional. |
| CH | chapter          | section (if applicable), div | num, ojb_title, eng_title, transcriber, retranscriber | Contains the entirety of a chapter. Chapters are numbered. The TXT uses a `/` to separate the Ojibwe chapter title from its English translation, if one exists. | 
| SPEAKER | chapter_speaker | chapter | name1, name2, affiliation, birthdate, gender | Same as speaker, but on a chapter level for a collection of works by different speakers. A chapter may contain multiple speakers. |
| PG |                  | SECTION or root | num, O/E | The page annotated in the TXT. The XML is instead organised by paragraph. Paragraphs indicate the page that they were on via `page_ojb` and `page_eng`. <ul><li>O/E: Indicates whether the page contains Ojibwe text or its English translation. Typically, an Ojibwe text has its English translation on the opposite page, if one exists.</li></ul> | 
| `[num]` | paragraph | chapter       | num, page_ojb, page_eng | Paragraph numberings. They are manually entered in the TXT, and may carry over a page (which is fixed by the XML script when annotated with `_MIDPARAPAGEBREAK_`). <ul><li>page_eng: The page containing the English translation of this paragraph, if it exists.</li><li>page_ojb: The page containing the Ojibwe text for this paragraph.</li></ul> |
| | text_eng            | paragraph     | | The English translation of the entire paragraph in its original form. |
|  | text_ojb           | paragraph     | | The element containing the Ojibwe text, further broken down into tokens. |
|  | sentence         | text_ojb         | num | Sentence. Automatically parsed and numbered by the XML script. |
| | sent_text        | sentence         |      | The actual text of the Ojibwe sentence in its original form. |
| | token      | sentence             | word | The word/token as it appears in the text. |
| | fst_output | token                | lemma, analysis | The lemma and analysis output by the FST. Each token may contain more than one `fst_output`, if its reading is ambiguous. |

## Processing Oshkaabewis

_Oshkaabewis_ is broken down into 'parts', each with a volume and number. Because of the constraints of our current script, some pre-processing has to be done to generate a new XML file for each part. 

- **6.1**: This part contains a 'chapter' (17) with sub-parts, so the decision was made to put it in a different part/file, and given a `<section>` with the title "CHAPTER 17 GINIIGAAN-AYI'IIMINAAN/ CHAPTER 17 OUR FUTURE".

- **7.1**: The interview (chapter 9) has been removed from the corpus since our script is unable to handle the code-switching and different speakers per paragraph. 

- **Deduped for stats**: Some chapters of _Oshkaabewis_ are also in other works; in these cases, the chapters have been removed from the _Oshkaabewis_ versions so as to not double-count duplicate text.