import subprocess, os, string
from ojibwe_corpus.txt_parsing.tools import *
from ojibwe_corpus.txt_parsing.flookup_process import *


import re
from typing import List, Tuple
from pathlib import Path

# cg3 file
REPO_ROOT = Path(__file__).resolve().parents[3]
PKG_ROOT = Path(__file__).resolve().parents[1]
GRAMMAR_PATH = PKG_ROOT / "cg3" / "disambiguation.cg3"

# Name of cg3 command 
CG3_NAME = "vislcg3" # or cg3"

# constants for tokenization
PUNCTUATIONS = r'[.,;:!?(){}\[\]<>«»“”"]'   
OJIBWE_WORD_RE = r'[\w\'_-]+' # words can include dashes; underscores included to capture blanks __ in some texts
NOT_WORD_RE = r'[^\w\'_-]'
PRESERVE_TOKEN = "..." # keep ... as literal as in some sentences
ELLIPSIS_RE = r'\.\.\.'

def fst_parse_word(input_word:str, fst_parser=None) -> list[str]:
    """
    Parse an Ojibwe word using a finite-state transducer (FST) and return a list of analyses.

    Parameters
    ----------
    input_word : str
        The Ojibwe word to be analyzed.
    fst_parser : Fst
        An FST parser object that provides the `up_analysis` method for morphological analysis.

    Returns
    -------
    list of str
        A list of analysis strings produced by the FST for the given input word.

    """
    fst_analyses = fst_parser.up_analysis(wordform=input_word)
    return [item.output_string
            for item in fst_analyses
            ] 

def normalize_and_parse(word, fst_parser):
    """Handle capitalization robustly
    """
    if word != word.lower():
        candidate = word.capitalize()  # eg convert GABEKANAANSING to Gabekanaansing
        analysis = fst_parse_word(candidate, fst_parser=fst_parser)
        if analysis == ['+?']:
            candidate = word.lower() # eg convert Mewinzha to mewinzha
            analysis = fst_parse_word(candidate, fst_parser=fst_parser)
            # if not analysis: # couldn't parse as either capitalized or lower-case; use lowercase.
            #     candidate = word
        else:
            print(f"Found proper noun {candidate}")
    else:
        candidate = word
        analysis = fst_parse_word(candidate, fst_parser=fst_parser)
    return candidate, analysis

def handle_case(word):
    # word: a string that is not fully lowercase
    candidate = word.capitalize() # eg convert GABEKANAANSING to Gabekanaansing
    output_dict = flookup([candidate])[0]
    
    if not output_dict['fst_analyses']:
        
        candidate = word.lower() # eg convert Mewinzha to mewinzha
        output_dict = flookup([candidate])[0]

    else:
        print(f"case handling: found proper noun {candidate}")
    return output_dict

    
    
def fst_parse_sentence(input_words:list[str], fst_parser=None) -> list:
    """
    Parse an Ojibwe sentence and return analyses for each word.

    Parameters
    ----------
    input_words : list of str
        A list of words representing the Ojibwe sentence to be parsed.
    fst_parser : Fst
        An FST (Finite State Transducer) parser instance used to analyze each word.

    Returns
    -------
    list of dict
        A list of dictionaries, each containing:
            - 'word_form': str, the original word.
            - 'fst_analyses': list, the analyses produced by the FST parser for the word.

    """
    parsed_list = flookup(input_words)
    unparsed_upper_idx = [i for i, (word, result) in enumerate(zip(input_words, parsed_list))
                    if word != word.lower() and not result["fst_analyses"]]
    unparsed_upper_results = flookup(input_words[i].lower() for i in unparsed_upper_idx)
    for i, unparsed_upper_result in zip(unparsed_upper_idx,unparsed_upper_results,strict=True):
        parsed_list[i] = unparsed_upper_result

    return parsed_list
    


def tokenize(ojibwe_sentence:str) -> list[str]:
    """
    Tokenize an Ojibwe sentence, separating punctuation symbols from words.

    Parameters
    ----------
    ojibwe_sentence : str
        The Ojibwe sentence to tokenize.
    Returns
    -------
    list of str
        A list of tokens, where punctuation symbols are separated from words.
    """
    
    # raw_tokens = ojibwe_sentence.lower().split()
    raw_tokens = ojibwe_sentence.split()
    
    output = []
    for item in raw_tokens:
        if PRESERVE_TOKEN not in item: 
            regex =  OJIBWE_WORD_RE + r'|' + NOT_WORD_RE  # separate all word characters from non word characters 
        else:
            regex =  OJIBWE_WORD_RE + r'|' + ELLIPSIS_RE + r'|' + NOT_WORD_RE  # retain PRESERVE_TOKEN (...) in once piece
            
        wordparts = re.findall(regex, item) # e.g. list of wordparts: ['"', '...', da-ni-ozhibii'igaadeg', '!', '"']
        
        if ''.join(wordparts) != item: # check for dropped characters
            print(f"WARNING: Character mismatach between item {item} and wordparts {wordparts}")
        
        output.extend(wordparts) 
    #print(output)
    return output 


def fst_tags_to_cg3_reading(fst_analysis: str) -> str:
    """
    Convert FST (Finite State Transducer) tags to CG3 (Constraint Grammar 3) reading format.

    The function transforms an FST analysis string containing tags separated by '+'
    into a CG3 reading format where the first word is quoted and the remaining tags
    are listed separately, separated by spaces.

    Parameters
    ----------
    fst_analysis : str
        The input FST analysis string containing tags separated by '+'.

    Returns
    -------
    str
        The CG3 reading format of the input string.

    Examples
    --------
    >>> fst_tags_to_cg3_reading("waabam+VTA+Cnj+Pos+Neu+1SgSubj+3SgProxObj")
    '"waabam" VTA Cnj Pos Neu 1SgSubj 3SgProxObj'
    """    
    output = ""
    
    tags = fst_analysis.split("+") 

    # scan for Pre-verb / Pre-noun tags
    lemma_id = 0
    for i in range(len(tags)):
        if not tags[i].startswith("P") and not tags[i] == "ChCnj":
            lemma_id = i
            break 

    lemma = tags.pop(lemma_id)
    
    # post processing
    lemma = f'"{lemma}"'
    tags = " ".join(tags)    

    output = f"{lemma} {tags}"
    return output 

def fst_output_to_cg3_format(fst_item: dict[str, list]) -> str:
    """
    Reformat FST (Finite State Transducer) output to CG3 (Constraint Grammar 3) format.

    Parameters
    ----------
    fst_item : dict[str, list]
        A dictionary where the key is a string representing a lexical item,
        and the value is a list of attributes or tags associated with that item.

    Returns
    -------
    str
        A string representing the FST output in CG3 format, with the lexical item quoted
        and its attributes separated by spaces.
    """
    output = ""
    word_form = fst_item.get("word_form", "")
    
    word_form_line = f'"<{word_form}>"'
    reading_lines = []
    
    for analysis in fst_item.get("fst_analyses", []):
        reading_line_item = f"\t{fst_tags_to_cg3_reading(fst_analysis=analysis)}"
        reading_lines.append(reading_line_item)
    
    joined_readings = '\n'.join(reading_lines)
    output = f"{word_form_line}\n{joined_readings}"

    return output
    
def ojibwe_sentence_to_cg3_format(ojibwe_sentence: str, fst=None) -> str:
    """
    Convert an Ojibwe sentence to CG3 (Constraint Grammar 3) format.

    Parameters
    ----------
    ojibwe_sentence : str
        The Ojibwe sentence to be converted.
    fst : Fst
        The Finite State Transducer used to analyze the sentence and generate its linguistic tags.

    Returns
    -------
    str
        The Ojibwe sentence reformatted into the CG3 format.

    """
    output = "" 
    tokens = tokenize(ojibwe_sentence=ojibwe_sentence)
    sentence_fst_outputs = fst_parse_sentence(input_words=tokens, fst_parser=fst)
    output = "\n".join([fst_output_to_cg3_format(fst_item=item)
                        for item in sentence_fst_outputs
                        ])
    return output

def preload_fst_sentences(sentences: list[str]):
    tokens = [
        token
        for sentence in sentences
        for token in tokenize(sentence)
    ]

    fst_parse_sentence(tokens)


def is_cg3_available() -> bool:
    """
    Check if CG3 (Constraint Grammar 3) is installed in the system.

    Returns
    -------
    bool
        `True` if CG3 is installed and accessible, otherwise `False`.

    True
    """
    print(f"cg3 file is {GRAMMAR_PATH}")
    command = [CG3_NAME, "--help"]  # display cg3 help
    output = subprocess.run(command, capture_output=True, text=True)
    
    return output.returncode == 0 # return code = 0 means calling cg3 successfully


def cg3_process_text(input_text: str, cg3_grammar_filepath: str) -> str:
    """
    Process input text with the CG3 parser using a custom grammar file.

    Parameters
    ----------
    input_text : str
        The text to be processed.
    cg3_grammar_filepath : str
        Path to the custom CG3 grammar rules file.

    Returns
    -------
    str
        The processed output in CG3 format.
    """
    command = [CG3_NAME, "--grammar", cg3_grammar_filepath] 
    process = subprocess.Popen(command, 
                               stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE,
                               text=True,
                               encoding="utf-8"                        
                               )
    try:
        output, error = process.communicate(input=input_text)
        if error:
            print("Error:", error)
        return output
    except Exception as e:
        print("Error:", e)
        return "" 
    
def disambiguate(sentence: str, cg3_grammar_filepath: str=GRAMMAR_PATH, fst=None, verbose: bool = False) -> str:
    """
    Disambiguate a sentence using FST readings and CG3 rules.

    Parameters
    ----------
    sentence : str
        The sentence to process.
    cg3_grammar_filepath : str
        Path to the CG3 grammar rules file.
    fst : Fst
        The Finite State Transducer for generating readings.
    verbose : bool, optional
        If True, provides detailed processing information (default is False).

    Returns
    -------
    str
        The disambiguated readings of the sentence.
    """
    input_readings = ojibwe_sentence_to_cg3_format(ojibwe_sentence=sentence, fst=fst)
    disambiguated_str = cg3_process_text(input_text=input_readings, cg3_grammar_filepath=cg3_grammar_filepath)
    if verbose:
        print("Before parsing:")
        print(input_readings)
        print("-"*20)
        print("After parsing:")
        print(disambiguated_str)
    # print(disambiguated_str)

    return disambiguated_str


def disambiguate_sentences(sentences: list[str], cg3_grammar_filepath: str = GRAMMAR_PATH, fst=None) -> list[str]:
    if not sentences:
        return []

    formatted_sentences = [
        ojibwe_sentence_to_cg3_format(sentence, fst=fst)
        for sentence in sentences
    ]

    # count number of tokens for each sentence
    token_counts = [
        len(re.findall(r'^\s*"<[^>]+>"\s*$', formatted, re.MULTILINE))
        for formatted in formatted_sentences
    ]

    batch_input = "\n\n".join(formatted_sentences) + "\n\n"

    batch_output = cg3_process_text(
        input_text=batch_input,
        cg3_grammar_filepath=cg3_grammar_filepath,
    )

    cohort_line = re.compile(r'^\s*"<[^>]+>"\s*$')

    output_blocks = []
    current = []
    token_count = 0
    sentence_index = 0

    def close_block():
        nonlocal current, token_count, sentence_index
        while current and not current[-1].strip():
            current.pop()
        output_blocks.append("\n".join(current))
        current = []
        token_count = 0
        sentence_index += 1

    for line in batch_output.splitlines():
        if cohort_line.match(line):
            while (
                sentence_index < len(token_counts)
                and token_count == token_counts[sentence_index]
            ):
                close_block()

            if sentence_index == len(token_counts):
                raise ValueError(
                    "CG batching mismatch: the output has more tokens than "
                    f"the {len(sentences)} input sentences"
                )

            token_count += 1

        current.append(line)

    while (
        sentence_index < len(token_counts)
        and token_count == token_counts[sentence_index]
    ):
        close_block()

    if len(output_blocks) != len(sentences):
        raise ValueError(
            f"CG batching mismatch: {len(sentences)} input sentences, "
            f"{len(output_blocks)} output sentences"
        )

    return output_blocks


def cg3_to_sentences(cg3_text: str) -> List[List[Tuple[str, List[str]]]]:
    """
    Convert CG3‑formatted text into a list‑of‑lists‑of‑tuples structure.

    Parameters
    ----------
    cg3_text : str
        The raw CG3 output, e.g.:
        "<ningoding>"
            "ningoding" ADVTmp
        "<zaaga’igan>"
        "<omadaagon*>"
        "<.>"

    Returns
    -------
    List[List[Tuple[str, List[str]]]]
        * Outer list  : sentences
        * Inner list  : (word, analyses) pairs
        * Tuple[0]    : the token surface form as a string
        * Tuple[1]    : list of analysis strings for that token
    """
    # regex helpers
    tok_line_re     = re.compile(r'^\s*"<([^>]+)>"\s*$')
    analysis_line_re = re.compile(r'^\s*"(.+?)"\s*(.*)$')

    sentences: List[List[Tuple[str, List[str]]]] = []
    cur_sentence: List[Tuple[str, List[str]]] = []
    cur_word   : str | None   = None
    cur_readings: List[str]   = []
    for raw in cg3_text.splitlines():
        line = raw.rstrip()

        # Sentence boundary: completely blank line
        if not line.strip():
            if cur_word:
                cur_sentence.append((cur_word, cur_readings))
                cur_word, cur_readings = None, []
            if cur_sentence:
                (sentences.append)(cur_sentence)
                cur_sentence = []
            continue

        # New token line ("<word>") 
        tok_match = tok_line_re.match(line)
        if tok_match:
            # flush previous token
            if cur_word:
                cur_sentence.append((cur_word, cur_readings))
            cur_word     = tok_match.group(1)  # actual surface form
            cur_readings = []
            continue

        # Analysis line (tab‑indented) 
        if cur_word and line.lstrip().startswith('"'):
            # cur_readings.append(line.strip())
            cur_readings.append(cg3_reading_to_fst_analysis(line.strip()))
            continue


    # Flush last token / sentence 
    if cur_word:
        cur_sentence.append((cur_word, cur_readings))
    if cur_sentence:
        sentences.append(cur_sentence)

    if sentences:
        flattened = []
        for sent in sentences:
            flattened.extend(sent)
        return flattened
    return []

def cg3_reading_to_fst_analysis(analysis):
    
    split = re.split(r'[\t ]+', analysis)
    lemma = split[0].strip(PUNCTUATIONS)
    analyses = split[1:]
    if not analyses:
        analyses = ''
    else:
        for i, analysis in enumerate(analyses): 
            if not analysis.startswith('P') and not analysis == "ChCnj":
                analyses.insert(i, lemma)
                break


        analyses = '+'.join(analyses)
    return {"lemma": lemma, "analysis": analyses}

