from datetime import datetime

import pandas as pd
import string, csv, re
import xml.etree.ElementTree as ET

from collections import defaultdict
from ojibwe_corpus.txt_parsing.tools import *
from ojibwe_corpus.txt_parsing.cg3_process import ojibwe_sentence_to_cg3_format, disambiguate_sentences, cg3_to_sentences, preload_fst_sentences
import os
from copy import deepcopy

# Global variables
# The regex for <SECTION >, <PG >, <CH > and <AUTHOR > tags are defined here
# These are used across the module, so if formatting changes, update here

TEMPLATE_RE = r"<REPLACE_ME\s+([^>/]+?)(?:\s*/\s*([^>]+?))?\s*>"

# The expected format is <SECTION {SEC_NUM} {OJ_TITLE}(/{EN_TITLE)>, {EN_TITLE} is optional.
# The three captured groups are: {SEC_NUM}, {OJ_TITLE}, and {EN_TITLE}. 
# If no {EN_TITLE}, will set EN_TITLE = OJ_TITLE. 
SEC_RE = re.compile(r"<SECTION\s+(\d+)\s+([^>/]+?)(?:\s*/\s*([^>]+?))?\s*>")

# e.g. <PG 171 O>  or  <PG 172 E>
PG_RE = re.compile(r"<PG\s(\d+)\s([OE])>")
OPD_PG_RE = re.compile(r"<PG\s+([^>\s]+)\s+([OE])>")

# e.g. [1], [30]
PARA_RE = re.compile(r"\[(\d+)\]")

# The expected format is <CH {CH_NUM} {OJ_TITLE}/{EN_TITLE}>
# Or, like section, also support single name e.g. <CH 2 NUM 2>
CH_RE = re.compile(r"<CH\s+(\d+)\s+([^>/]+?)(?:\s*/\s*([^>]+?))?\s*>")

# Expected format is <AUTHOR {FIRST (MIDDLE) (LAST)}> 
# Allows a single name - e.g. Ojibwe name, or up to 3 names
# Any of the three names can end with period, e.g. John D. Nichols
AUTHOR_RE = r"<AUTHOR\s+(\w+\.?\s*\w*\.?\s*\w*\.?)>" 

SPEAKER_RE = r"<SPEAKER(.*)>"
TRANSCRIBER_RE = r"<TRANSCRIBER\s+([^>]+?)\s*>"
# Expected format is {ATTRIB anything here} 
ATTRIB_RE = r"{NAME\s*([^}]*)}" # matches anything except }

YEAR_RE = r"<YEAR\s+(\d{4})>"

# Parsing tags introduced by OCR 
# TODO: check for consistent formatting of these across texts
PARA_BREAK_TAG = "_MIDPARAPAGEBREAK_"
WORD_BREAK_TAG = "_MIDWORDBREAK_"
LINE_BREAK_TAG = "MIDLINEBREAK" # note that this is the same as a word break; just labeled differently in some texts
LINE_BREAK_RE = r"_?MIDLINEBREAK_?"

class Chapter(object):
    def __init__(self, text, use_cg3=False, speaker=None, transcriber=None, pg_re=PG_RE, parsing_opd=False):

        self.errors = {}
        self.found = {}
        self.raw = text
        self.use_cg3 = use_cg3
        self.pg_re = pg_re
        self.parsing_opd = parsing_opd
        
        # match section header in text
        section_matches = SEC_RE.search(text)
        if section_matches:
            # Print for progress tracking
            print("Section header: ", section_matches.group(0), "\n")
            self.section_num = section_matches.group(1)
            self.section_title_ojb = section_matches.group(2)
            # handle cases w/ only Oj title or repeated section header (e.g. <SECTION 1 SECTION 1>)
            self.section_title_eng = section_matches.group(3) or self.section_title_ojb
        else:
            # section is now optional
            self.section_num = None
            self.section_title_ojb = None
            self.section_title_eng = None

        # Match section header: same logic as above.
        chapter_matches = CH_RE.search(text)
        if chapter_matches:
            # Print for progress tracking
            print("Chapter header: ", chapter_matches.group(0), "\n")
            self.chapter_num = chapter_matches.group(1)
            self.chapter_title_ojb = chapter_matches.group(2)
            self.chapter_title_eng = chapter_matches.group(3) or self.chapter_title_ojb
        else:
            raise ValueError(
                "Missing or malformed <CH> header."
            )

        # Check for outdated author tag
        r = re.compile(AUTHOR_RE)
        if r.search(text):
            print("Tag 'author' is no longer supported. It will be ignored.")
            print("Please use one of the following tags instead: speaker, transcriber, editor")

        # Check for chapter-level speaker(s). A chapter can have more than one
        # <SPEAKER ...>/<STORYTELLER ...> tag, so collect all matches into a list
        # rather than keeping only the last one found.
        role_to_check = ['speaker', 'storyteller']
        self.chapter_speakers = []
        for role in role_to_check:
            r = re.compile(SPEAKER_RE.replace('SPEAKER', role.upper()))
            matches = r.findall(text)
            if not matches:
                continue

            for ch_speaker_text in matches:
                speaker_dict = build_speaker_dict(ch_speaker_text)
                self.chapter_speakers.append(speaker_dict)
                print("Chapter speaker: ", speaker_dict["name1"], "\n")

        if not self.chapter_speakers:
            # `speaker` here is the book-level speaker(s) passed down from
            # multichapter_to_xml, which is now a list of speaker dicts.
            default_speakers = speaker if isinstance(speaker, list) else [speaker]
            print(f"No speaker found for Chapter {self.chapter_num}. Setting chapter speaker(s) to book-level speaker(s): {[s['name1'] for s in default_speakers]}.")
            self.chapter_speakers = default_speakers

        RETRANSCRIBER_RE = re.compile(AUTHOR_RE.replace('AUTHOR', "RETRANSCRIBER"))
        
        transcriber_match = re.search(TRANSCRIBER_RE, text)
        self.transcriber = transcriber_match.group(1) if transcriber_match else None
        if self.transcriber:
            print(f"Chapter transcriber: {self.transcriber}")
        if not self.transcriber:
            self.transcriber = transcriber
            print(f"No transcriber found for Chapter {self.chapter_num}. Setting self.transcriber to \"{self.transcriber}\".")
        if RETRANSCRIBER_RE.search(text):
            self.retranscriber = RETRANSCRIBER_RE.search(text).group(1)



        # TODO: Moved para_split() here from create_xml_new. I think it's more reasonable since we build the chapter object here.
        #       But, will have to see if any refactoring is necessary to make this more readable. 
        self.para_split()

        return None
        
    
    def para_split(self):
        """
        Helper to split paragraphs, also calls page_split()
        Paragraphs are expected to have some content, e.g. [1] aaniin
        returns self
        """
        self.paras = {}
        pages = self.page_split()

        for page_num, lang, contents in pages:
            
            parts = PARA_RE.split(contents)

            if len(parts) < 3:
                if ("<" not in parts[0] and ">" not in parts[0]):
                    # No [n] found: warn and skip.
                    # Don't print the warning if it's supposed to be skipped (i.e. <SOMETHING >)
                    print(f"NOTE: no paragraph markers on page {page_num} {lang}")
                continue

            if len(parts) % 2 == 0:
                # expect odd length: [pre, n, text, n, text, ...]
                print(f"WARNING: unexpected para split length {len(parts)} on page {page_num} {lang}")

            prev_para_num = 0
            # store contents in paras dict
            for para_num, para_text in zip(parts[1::2], parts[2::2]):
                if (prev_para_num != 0 and int(prev_para_num)+1 != int(para_num)):
                    print(f"WARNING: expected para {str(int(prev_para_num)+1)} but got {para_num} on page {page_num} {lang}")
                self.paras[(para_num, lang)] = (page_num, para_text)
                prev_para_num = para_num

        return self
    
    def page_split(self):
        """
        Helper to split O/E contents on pages.
        self.pages is a list of tuples, e.g. [("1", "O", "Ojibwe text")]
        returns self.pages
        """
        self.pages = []
        all_pages = self.pg_re.split(self.raw)
        self.has_english = False

        if not all_pages:
            print("WARNING: Page split produced no output.")
            return self.pages
        
        # remove everything before the first actual match (i.e. section headers, etc.)
        chunks = all_pages[1:]

        # structure should be [page_num, lang, text, ...] so expect multiple of 3.
        if len(chunks) % 3 != 0:
            print(f"WARNING: expected chunks to be multiple of 3, got {len(chunks)}")

        for page_num, lang, contents in zip(chunks[0::3], chunks[1::3], chunks[2::3]):
            # drop structural tags
            # the data from these was already handled in split_section_into_chapters()
            contents = CH_RE.sub("", contents)
            for role in ['author', 'storyteller', 'speaker', 'retranscriber']:
                r = re.compile(AUTHOR_RE.replace('AUTHOR', role.upper()))
                contents = r.sub("", contents)
                contents = re.sub(TRANSCRIBER_RE, "", contents)

            self.pages.append((page_num, lang, contents))

        return self.pages
    
    def handle_spaces(self, para_text):
        #TODO: what other characters need to be handled here? 
        """
        Helper function for create_dataframe
        Returns para_text with spaces removed before quotes « », parentheses (),  and final punctuation . ! ?
        """
        # remove spaces before final punctuation and end quote »
        para_text = re.sub(r'\s+([?!.»)])', r'\1', para_text)
        # remove spaces after begin quote «
        para_text = re.sub(r'([«()])\s+', r'\1', para_text)
        return para_text
    
    def create_dataframe(self, no_eng=False):
        """
        Return a pandas df w/ columns ['text_ojb', 'page_ojb', 'fst', 'text_eng', 'page_eng'].
        Rows are segmented per paragraph. 
        """
        # per-language maps, keyed by paragraph number
        oj_map = {}
        en_map = {}

        para_pattern = re.compile(r'\[(\d+)\]')
        pages = self.page_split()

        for idx, (page_num, lang, contents) in enumerate(pages):
            # split on paragraph markers e.g. [1] 
            # we get a list like [pre, id1, text1, id2, text2, ...]
            parts = re.split(para_pattern, contents)
            # loop through (id, text) pairs
            for i in range(1, len(parts), 2):
                pid = parts[i]
                para_text = parts[i+1] if i+1 < len(parts) else ""

                # clean text: remove tags from OCR
                has_para_break = PARA_BREAK_TAG in para_text
                if has_para_break:
                    para_text = handle_midpara_page_break(para_text)

                has_word_break = WORD_BREAK_TAG in para_text
                if has_word_break:
                    para_text = para_text.replace(WORD_BREAK_TAG, "")

                has_line_break = LINE_BREAK_TAG in para_text
                if has_line_break:
                    para_text = re.sub(LINE_BREAK_RE, "", para_text)

                para_text = handle_dashes(para_text)
                # this was for

                para_text = self.handle_spaces(para_text)

                if lang == 'O':
                    # sentence split for Ojibwe
                    sentence_list = re.split(r'(?:(?<=[\.?!][")])|(?<=[\.?!]))\s', para_text)
                    sentence_list = [s.lstrip() for s in sentence_list if s and s != '\n']
                    sentence_list = [s for s in sentence_list if s != ""] # remove empty sentences

                    if has_para_break:
                        next_pg = next((p for p, l, _ in pages[idx + 1:] if l == lang), None)
                        # if mid-para break, carry both page nums; else normal page_num
                        page_val = (page_num, str(int(page_num)+2)) if has_para_break else page_num
                    else:
                        page_val = page_num
                    oj_map[pid] = (sentence_list, page_val)

                else:  # English part
                    page_val = page_num
                    en_map[pid] = (para_text, page_val)

        # Run flookup once for all words in chapter
        all_ojibwe_sentences = [sentence for sentence_list, _ in oj_map.values() for sentence in sentence_list]
        preload_fst_sentences(all_ojibwe_sentences)

        if self.use_cg3:
            cg3_blocks = disambiguate_sentences(all_ojibwe_sentences)
            parsed_sentences = [
                cg3_to_sentences(block)
                for block in cg3_blocks
            ]
        else:
            parsed_sentences = [
                cg3_to_sentences(
                    ojibwe_sentence_to_cg3_format(sentence)
                )
                for sentence in all_ojibwe_sentences
            ]

        result_index = 0
        for pid, (sentence_list, page_val) in list(oj_map.items()):
            next_index = result_index + len(sentence_list)
            fst_list = parsed_sentences[result_index:next_index]
            oj_map[pid] = (sentence_list, page_val, fst_list)
            result_index = next_index
                    
        # Merge keys and build rows
        all_pids = sorted(set(oj_map.keys()) | set(en_map.keys()), key=lambda x: int(x))
        rows = []
        for pid in all_pids:
            o_sent, o_page, fst = oj_map.get(pid, ([], "", []))
            e_text, e_page = en_map.get(pid, ("", ""))
            rows.append([pid, o_sent, o_page, fst, e_text, e_page])

        # create the dataframe
        df = pd.DataFrame(rows, columns=['pid','text_ojb','page_ojb','fst','text_eng','page_eng'])
        df = df.set_index('pid')
        return df
    
    def create_xml_new(self,root,no_eng=False):
        split = self.para_split()
        if no_eng is True:
            df = split.create_dataframe(no_eng=True)
        else:
            df = split.create_dataframe()

        # create chapter element for XML tree
        chapter_element = ET.Element("chapter", {
            "num": str(self.chapter_num),
            "ojb_title": self.chapter_title_ojb,
            "eng_title": self.chapter_title_eng,
        })

        # add one <chapter_speaker> child per speaker found for this chapter.
        # These are siblings of <paragraph>, both direct children of <chapter>.
        for sp in self.chapter_speakers:
            ch_speaker_element = ET.Element("chapter_speaker", {
                "name1": sp.get("name1", ""),
                "name2": sp.get("name2", ""),
                "affiliation": sp.get("affiliation", ""),
                "birthdate": sp.get("birthdate", ""),
                "gender": sp.get("gender", "")
            })
            chapter_element.append(ch_speaker_element)

        elements_to_add_conditionally = ['transcriber', 'retranscriber']
        for elem in elements_to_add_conditionally:
            if (hasattr(self, elem) and getattr(self, elem)):
                chapter_element.attrib[elem.replace('chapter_', '')] = getattr(self, elem)

        # if section is present, include it, otherwise just build with chapters
        if getattr(self, "section_num", None) is not None:
            # reuse an existing <section> with the same num if one has already
            # been created (e.g. by an earlier chapter in the same section),
            # rather than creating a duplicate <section> per chapter.
            section_element = None
            for existing_section in root.findall("section"):
                if existing_section.get("num") == str(self.section_num):
                    section_element = existing_section
                    break

            if section_element is None:
                section_element = ET.Element("section", {
                    "num": str(self.section_num),
                    "ojb_title": self.section_title_ojb,
                    "eng_title": self.section_title_eng
                })
                root.append(section_element)

            # tree structure is [root [section [chapter [chapter_speaker(s), paragraph(s)]]]]
            section_element.append(chapter_element)
        else:
            # tree structure is [root [chapter [chapter_speaker(s), paragraph(s)]]]
            root.append(chapter_element)

        for ind, row in df.iterrows():
            if no_eng is True:
                para_element = ET.Element("paragraph", {
                "num": ind,
                "page_ojb": str(row["page_ojb"])
            })
            else:
                para_element = ET.Element("paragraph", {
                    "num": ind,
                    "page_ojb": str(row["page_ojb"]),
                    "page_eng": str(row["page_eng"])
                })
                ET.SubElement(para_element, "text_eng").text = str(row["text_eng"])
            
            ojb_element = ET.Element("text_ojb")

            for ind, sent in enumerate(row["text_ojb"]):
                sent_element = ET.Element("sentence", {
                    "num": str(ind+1)
                })
                ET.SubElement(sent_element, "sent_text").text = str(sent)
                fst_element = ET.Element("fst")
                for word, analyses in row["fst"][ind]: # ("word": [{"lemma": lemma, "analysis": analysis}])
                    token_element = ET.Element("token", {"word": word})
                    if len(analyses) == 0:
                        analysis_element = ET.Element("fst_output", {
                            "lemma": word,
                            "analysis": ""
                        })
                        token_element.append(analysis_element)
                    for analysis in analyses:
                        
                        analysis_element = ET.Element("fst_output", analysis)
                        token_element.append(analysis_element)
                    
                    fst_element.append(token_element)
                    sent_element.append(token_element)
                ojb_element.append(sent_element)
            para_element.append(ojb_element)
            chapter_element.append(para_element)

        for elem in root.iter():
            for k, v in list(elem.attrib.items()):
                if v is None:
                    print("Found None attribute:", elem.tag, k, v)
        # Convert tree to string
        return ET.tostring(root, encoding="utf-8").decode()
    
def split_section_into_chapters(section_text: str, pg_re=PG_RE) -> list[str]:
    """
    Takes a single section as a block of text, parses the text using a per-line stream.
    Returns a list of chapters with pages numbers and both Ojibwe and English parts.
    """
    # matches section header e.g. <SEC 4 OJ/EN>
    sec = SEC_RE.search(section_text)
    # adjust to allow section to be optional
    if sec:
        section_header = sec.group(0)
        after = section_text[sec.end():]
    else:
        section_header = ""
        after = section_text

    # Per-chapter content store: { "1": {"O": [lines], "E": [lines]}, ... }
    chapters = {}
    # Keep which chapter is currently "open" in each language
    open_ch = {"O": None, "E": None}
    has_paras = {}
    # Keep which page is currently "open" in each language
    current_page = {"O": None, "E": None}
    # Latest language seen in the stream
    current_lang = None
    # If <PG ...> appears before any chapter text, stash it here per language
    pending = {"O": [], "E": []}

    # Main parsing loop: Parse per line, depending on line contents update the above dicts
    for line in after.splitlines(True):  # keep line breaks
        # looking for e.g. <PG 171 O>  or  <PG 172 E>
        m = pg_re.match(line)
        if m:
            current_lang = m.group(2)  # "O" or "E"
            current_page[current_lang] = m.group(1)

            # If the chapter does not have E
            other = "E" if current_lang == "O" else "O"
            cur_ch, other_ch = open_ch[current_lang], open_ch[other]
            if (cur_ch is not None and other_ch is not None
                and int(cur_ch) < int(other_ch)
                and not has_paras.get(cur_ch, {}).get(current_lang, False)):
                open_ch[current_lang] = other_ch

            # Always preserve the page marker
            if open_ch[current_lang] is None:
                # if no chapter, stash until a chapter opens 
                # (should only happen at the beginning)
                pending[current_lang].append(line)
            else:
                chnum = open_ch[current_lang]
                chapters.setdefault(chnum, {"O": [], "E": []})
                chapters[chnum][current_lang].append(line)
            continue

        # match e.g. <CH 2 OJ/EN>
        m = CH_RE.match(line)
        if m:
            chnum = m.group(1)
            # ensure record
            chapters.setdefault(chnum, {"O": [], "E": []})

            # TODO: the first if case is to account for cases when no Pages have been encountered yet. This
            #       should only be at the beginning of a section. In this case, we set current language as O
            #       and both O and E are set to be on this chapter. 
            if current_lang is None:
                current_lang = "O"
                open_ch["O"] = chnum
                open_ch["E"] = chnum
            else:
                # The first if case handles CH headers only on En pages (currently seen in Gii-nitaa-aadisooke)
                # The assumption is that if we hit an En chapter, it is safe to set the Oj chapter to matching
                # TODO: the above relies on the fact that En is always after Oj.
                if current_lang == "E" and int(open_ch["O"]) < int(chnum): 
                    open_ch["O"] = chnum
                open_ch[current_lang] = chnum

            # If this chapter’s stream is empty, and we're in the middle of a page
            # synthesize page header so page_split() sees one
            # TODO: currently, this kind of introduces a weird split of functionality 
            #       maybe updating page_split() to have better logic makes more sense
            if not chapters[chnum][current_lang] and current_page[current_lang] is not None:
                chapters[chnum][current_lang].append(f"<PG {current_page[current_lang]} {current_lang}>\n")

            chapters[chnum][current_lang].append(line)
            continue


        elements_to_add_conditionally = ['speaker', 'author', 'storyteller', 'transcriber', 'retranscriber']
        matched_role = False
        for e in elements_to_add_conditionally:
            r = re.compile(AUTHOR_RE.replace('AUTHOR', e.upper()))
            m = r.match(line)
            if m: 
                matched_role = True
                if current_lang in ("O", "E") and open_ch[current_lang]:
                    chnum = open_ch[current_lang]
                    chapters[chnum][current_lang].append(line)
                break
            if matched_role:
                continue

        

        # Plain text: append to the currently open chapter in the current language
        if current_lang in ("O", "E") and open_ch[current_lang]:
            chnum = open_ch[current_lang]
            chapters[chnum][current_lang].append(line)
            if PARA_RE.search(line):
                has_paras.setdefault(chnum, {"O": False, "E": False})[current_lang] = True
        
        # else case: ignore line if it occurs before any chapter/lang is known (this can be updated)

    # Assemble output chunks
    # each chunk is SECTION + Oj part + En part
    out = []
    for chnum in sorted(chapters.keys(), key=int):
        oj = "".join(chapters[chnum]["O"])
        en = "".join(chapters[chnum]["E"])
        if not oj and not en:
            continue
        parts = []
        #check for section header
        if section_header:
            parts.append(section_header)
        if oj:
            parts.append(oj)
        if en:
            parts.append(en)
        out.append("".join(parts))

    return out

def multichapter_to_xml(fst_version: str, filenames=[], filename=None, title=None, authors=None, editors=None, speaker=None, use_cg3=True, parsing_opd=False,):
    """
    Convert either a list of files containing one chapter each (filenames)
    or a single file containing multiple chapters (filename) to xml.

    use_cg3: switch to use disambiguation. default True. 
    """
    # OPD txt has URLs instead of page numbers
    pg_re = OPD_PG_RE if parsing_opd else PG_RE

    chapters = {}
    xml = ""
    if filenames:
        for f in filenames:
            try:
                with open(f, 'r', encoding="utf-8") as file:
                    chapters[f] = file.read()
            except Exception as e:
                raise RuntimeError(f"Couldn't open {f}") from e
    if filename:
            with open(filename, "r", encoding="utf-8") as file:
                file_text = file.read()
                text = file_text[max(file_text.find('<SECTION'),0):]
                sections_list = list(filter(None, re.split(r'(<SECTION.*?>)', text))) 
                sections_to_process = []
                current_sec = ""
                # adjusted to handle no sections
                for chunk in sections_list:                    
                    if chunk.startswith("<SECTION"):
                        if current_sec:
                            sections_to_process.append(current_sec)
                        current_sec = chunk
                    else:
                        current_sec += chunk

                if current_sec:
                    sections_to_process.append(current_sec)

                # Now iterate over our safely built list
                for section_text in sections_to_process:
                    per_chapter = split_section_into_chapters(section_text)

                    for ch_text in per_chapter:
                        label = ch_text[:80].replace('\n', ' ') 
                        chapters[label] = ch_text

    
    params = {'title': title, 'speaker': speaker, 'editor': editors, 'transcriber': None}
    en_params = { 'title': None, 'speaker': None, 'editor': None, 'transcriber': None }
    if '<SECTION' in file_text:
        top_level_tags = file_text[0:file_text.find('<SECTION')]
    else:
        top_level_tags = file_text[0:file_text.find('<CH')]

    r = re.compile(AUTHOR_RE)
    if r.search(top_level_tags):
        print("Parameter 'author' is no longer supported. It will be ignored.")
 
    # Allow metadata to be pulled from txt as <SPEAKER x/y...> etc. Can be overridden by params.
    for key,value in params.items():
        if key in ('speaker', 'transcriber'):
            continue  # speaker is handled separately below to support multiple book-level speakers
        re_match = (re.compile(TEMPLATE_RE.replace('REPLACE_ME', key.upper()))).search(top_level_tags)
        if re_match and value is None:
            params[key] = re_match.group(1)
            print(f"Text {key}: {params[key]}")
            if re_match.group(2):
                en_params[key] = re_match.group(2) #Optional English title (e.g. <TITLE OJ/EN>)
            else:
                en_params[key] = params[key]
            print(f"Text English {key}: {en_params[key]}")
        elif value is not None:
            en_params[key] = value
            print(f"Using {key} from parameters, overriding {key} from .txt: {params[key]}")
            print(f"Using English {key} from parameters, overriding {key} from .txt: {en_params[key]}")

    # Book-level speaker(s). A book can have more than one top-level <SPEAKER ...>
    # tag, so collect all matches into a list rather than keeping only the first.
    SPEAKER_TEMPLATE_RE = re.compile(TEMPLATE_RE.replace('REPLACE_ME', 'SPEAKER'))
    if params['speaker'] is not None:
        # speaker(s) passed in as a function parameter; allow either a single value or a list
        speaker_values = params['speaker'] if isinstance(params['speaker'], list) else [params['speaker']]
        params['speaker'] = [build_speaker_dict(s) for s in speaker_values]
        print(f"Using speaker(s) from parameters, overriding speaker(s) from .txt: {[s['name1'] for s in params['speaker']]}")
    else:
        speaker_matches = SPEAKER_TEMPLATE_RE.findall(top_level_tags)
        params['speaker'] = [build_speaker_dict(m[0]) for m in speaker_matches]
        for sp in params['speaker']:
            print(f"Text speaker: {sp['name1']}")
    
    if params['transcriber'] is None:
        transcriber_match = re.search(TRANSCRIBER_RE, top_level_tags)
        params['transcriber'] = transcriber_match.group(1) if transcriber_match else None
        if params['transcriber'] is not None:
            print(f"Text transcriber: {params['transcriber']}")
    else:
        print(f"Using transcriber from parameters, overriding transcriber from .txt: {params['transcriber']}")

    year_match = (re.compile(YEAR_RE)).search(top_level_tags)
    if year_match:
        params['year'] = year_match.group(1)
        print(f"Text year: {params['year']}")

    # Root XML element
    div = ET.Element("div")

    params['fst_version'] = fst_version
    params['date_generated'] = datetime.today().strftime('%Y-%m-%d')
    for label, value in params.items():
        if label in ['title', 'editor'] and en_params[label]:
                ET.SubElement(div, label, attrib={f"en": en_params[label]}).text = str(value)
        elif label == 'speaker':
            # value is now a list of speaker dicts; add one <speaker> element per entry
            for sp in value:
                ET.SubElement(div, 'speaker', attrib=sp)
        else:
            ET.SubElement(div, label).text = str(value)
    merged_dict = defaultdict(int)
    for label, ch in chapters.items():
        # create chapter object
        ch = Chapter(ch, use_cg3=use_cg3, transcriber=params["transcriber"], speaker=params["speaker"], pg_re=pg_re, parsing_opd=parsing_opd)

        # build up the xml for each chapter
        xml = ch.create_xml_new(div)
        # build up error dict
        for key, num in ch.errors.items():
            merged_dict[key] += num
    

    errors = list_errors_from_xml(xml)
    root_as_string = f"<root>{xml}</root>"
    return root_as_string, errors

def makeFile(text, filepath):
    """
    Write list of strings to file.
    """
    with open(filepath, "w") as write_txt:
        write_txt.writelines(text)

def list_errors_from_xml(xml):
    root = ET.fromstring(xml)
    error_dict = defaultdict(int)
    for fst_output in root.iter("fst_output"):
        if fst_output.get("analysis", "") == "":
            word = fst_output.get("lemma", "")
            if word != "PUNCT":
                error_dict[word] += 1

    errors_by_frequency = dict(sorted(error_dict.items(), key=lambda item: item[1], reverse=True))
    return errors_by_frequency

def add_top_level_tags(file, tags, values):
    with open(file, "r") as f:
        content = f.read()
    for tag, value in zip(tags, values):
        section_index = content.find("<section")
        if (tag in content[0:section_index]):
            content = re.sub(f"<{tag}>.*?</{tag}>", f"<{tag}>{value}</{tag}>", content[0:section_index]) + content[section_index:]
        else: 
            content = content.replace("</editors>", f"</editors>\n        <{tag}>{value}</{tag}>")
    with open(file, "w") as f:
        f.write(content)

def build_speaker_dict(speaker_text):
    """
    Build speaker dict with or without sub-attributes from speaker text
    speaker_text: "name n. name" OR "{NAME1 jane} {NAME2 jill s.} {BIRTHDATE 06-07-2020} {GENDER woman}"
        - can come from .txt file in the format <SPEAKER speaker_text>
        - can come from parameters of multichapter_to_xml()
    returns dict of the form {'name1': "jane", 'name2': "jill s.", 'affiliation': "", 'birthdate': "06-07-2020", 'gender': "woman"}
    """
    speaker_attributes = ['name1', 'name2', 'affiliation', 'birthdate', 'gender']
    speaker_dict = {}

    if "{" not in speaker_text: # this means no sub-attributes were passed, i.e. <SPEAKER Lizzie H> 
        speaker_dict = {'name1': speaker_text, 'name2': "", 'affiliation': "", 'birthdate': "", 'gender': ""}
        return speaker_dict

    # otherwise, sub-attributes were passed, i.e. <SPEAKER {NAME1 jane} {NAME2 jill s.} {BIRTHDATE 06-07-2020}>
    for attr in speaker_attributes:
        r = re.compile(ATTRIB_RE.replace('NAME', attr.upper()))
        attr_matches = r.search(speaker_text)
        if attr_matches:
            speaker_dict[attr] = attr_matches.group(1).strip() # add the given attribute to speaker dict
        else: # "" if no matches
            speaker_dict[attr] = ""
            print(f"No {attr} found for {speaker_dict['name1']}. Setting {attr} to \"\".") 
    return speaker_dict

def recombine_xmls(file1, file2):
    tree1 = ET.parse(file1)
    root = tree1.getroot()
    root1 = root.find('./div')

    tree2 = ET.parse(file2)
    root2 = tree2.getroot()

    tree2_chapters = root2.findall('.//chapter')

    for chapter in tree2_chapters:
        num = chapter.attrib.get('num')
        isCopied = False
        for tree1_chapter in root1.iter():
            if tree1_chapter.tag == 'chapter' and tree1_chapter.attrib.get('num') == num:
                print("removing chapter ", num)
                root1.remove(tree1_chapter)
                root1.append(deepcopy(chapter))
                isCopied = True
                break
        if not isCopied:
            root1.append(deepcopy(chapter))
    
    sorted_chapters = sorted(root1, key=lambda x: int(x.attrib.get('num', 0)))
    root1[:] = sorted_chapters

    directory, filename = os.path.split(file1)
    base, ext = os.path.splitext(filename)
    outname = f"{base.replace(r'_ojb-only', '')}-combined{ext}"
    output = os.path.join(directory, outname) if directory else outname

    # Write combined tree to output
    ET.indent(root)
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=False)

    
