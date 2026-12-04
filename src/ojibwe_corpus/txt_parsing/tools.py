from collections import defaultdict
import tkinter as tk
import os, sys
from tkinter import filedialog, simpledialog, messagebox
import logging, string, re, csv


flag = "FST_ERR"
TAGGED_BOOK = 'tagged book' # ignore <section tags> and [paragraph numbers]
TO_STRIP = "!\"#$%&()*+,-./:;<=>?@[\\]^_`{|}~«»—"
DASH_MARKER = "hhyypphh"
FST_PATH = os.path.join(os.path.dirname(os.path.realpath(__file__)), "ojibwe-June30_2025.att")
ERROR_REPORTS_PATH = os.path.join(os.path.dirname(os.path.realpath(__file__)), r"..\text_files\error_reports")
PAGEBREAK_MARKER = "_MIDPARAPAGEBREAK_"

DASH_STRATEGY = 'orthographic' # assume that all line-ending dashes are orthographic
DATE = ""

def report_errors_to_csv(errors, outfile):
    sortederrs = dict(sorted(errors.items(), key=lambda x: x[1], reverse=True)) # by frequency
    with open(outfile, 'w', newline='') as out_file:
        writer = csv.writer(out_file)
        for key, value in sortederrs.items():
            writer.writerow([key, value])

            



def concatenate_files():
    file_paths = filedialog.askopenfilenames(title="Select text files", filetypes=[("Text Files", "*.txt")])
    output_file = filedialog.asksaveasfilename(title="Save as", defaultextension=".txt", filetypes=[("Text Files", "*.txt")])

    if file_paths and output_file:
        with open(output_file, 'w', encoding='utf-8') as outfile:
            for file_path in file_paths:
                with open(file_path, 'r', encoding='utf-8') as infile:
                    outfile.write(infile.read() + '\n\n')  

    print(f"Files concatenated into {output_file}")



def generator_is_empty(gen):
    # consumes an item if the generator is not empty; 
    # doesn't matter if we don't need the tagged forms
    try: next(gen) 
    except StopIteration: return True
    return False

def handle_midpara_page_break(section):
    section = re.sub(rf'\s*{re.escape(PAGEBREAK_MARKER)}\s*[\r\n]+', '\n', section)
    return section



def handle_dashes(section):
    section = re.sub(r'--', ' -- ', section) # -- marks an em dash
    dash_marker = DASH_MARKER if DASH_STRATEGY == 'replace' else '-'
    section = re.sub(r'-[\r\n]+', dash_marker, section) # Mark line-ending dashes for checking
    section = re.sub(r'[\r\n]+', ' ', section) # Replace remaining newlines with spaces

    return section

def split_text(section, replace_pagebreak_marker=False):
    if replace_pagebreak_marker:
        section = handle_midpara_page_break(section)
    section = handle_dashes(section)
    return section.split()


def up_analyze_word(word, fst, found={}, errors={}, existing={}, founddict={}, keepfoundasdict=False):
    unhyph = None
    word = word.strip(TO_STRIP).lower() # removes punctuation from beginning and end of word
    if DASH_MARKER in word and DASH_STRATEGY == 'replace':
        unhyph = word.replace(DASH_MARKER, '') # to check if the hyphen was splitting a word
    analyses = []

    if word == "":
        return (founddict, errors) if keepfoundasdict else (found, errors)

    if word in errors:
        errors[word] += 1
        return (founddict, errors) if keepfoundasdict else (found, errors)


    if not keepfoundasdict and (word in existing or word in found): # not for the dict case
        found[word] += 1
        return found, errors
    
    if keepfoundasdict and word in founddict:
        return founddict, errors
    
    # now that that's done with... handle the case where we actually need the fst
        
    gen = fst.up_analysis(word)

    if keepfoundasdict:
        for output in gen:
            analyses.append(get_analyses_from_fst_output(output))
        if analyses:
            founddict[word] = analyses
        else:
            if unhyph: # try again without the hyphen
                gen = fst.up_analysis(unhyph)
                for output in gen:
                    an = get_analyses_from_fst_output(output)
                    print(an)
                    analyses.append(an)
                if not analyses: errors[word.replace(DASH_MARKER, '-')] += 1
                else:
                    founddict[unhyph] = analyses
            else:
                errors[word] += 1
        return founddict, errors
    else:
        if generator_is_empty(gen):
            if unhyph: 
                if generator_is_empty(fst.up_analysis(unhyph)):
                    errors[word.replace(DASH_MARKER, '-')] += 1
                else:
                    print(unhyph, word)
                    found[unhyph] += 1
            else:
                errors[word] += 1
        else:
            found[word] += 1
        return found, errors


def get_analyses_from_fst_output(output):
    # print('hey')
    analysis = output.output_string
    # print(analysis)
    # assume that the lemma is either at the beginning or immediately after any preverbs/prenouns and ChCnj tag
    split = analysis.split('+') 
    pre_lemma_tag = "P" or "ChCnj"
    lemma = next(morpheme for morpheme in split if not morpheme.startswith("P") and morpheme != "ChCnj")
    return {"lemma": lemma, "analysis": analysis}



def up_analyze_str(str, fst):
    # print(str)
    for item in fst.up_analysis(str):
        print(item)

def combine_error_reports(outfile="combined_error_report.csv"):
    root = tk.Tk()
    root.withdraw()
    infiles = filedialog.askopenfilenames()
    errors = defaultdict(defaultdict)
    textfiles = []
    for f in infiles: 
        with open(f, "r") as file:
            reader = csv.reader(file)
            textfile = next(reader)[0]
            textfiles.append(textfile)
            print(f"Adding {textfile} to error report")
            for row in reader:
                error, count = row[0], row[1]
                errors[error][textfile] = count
    with open(os.path.join(ERROR_REPORTS_PATH, outfile), "w", newline='') as file:
        writer = csv.writer(file)
        writer.writerow(["errors", *textfiles])
        
        for error in errors:
            row = [error]
            for f in textfiles:
                if f not in errors[error]:
                    row.append(0)
                else:
                    row.append(errors[error][f])
            writer.writerow(row)

            




# 
# FstErrorChecker().run(outfile='C://Users//grace//ELF-Lab//fst shtuff//fst_report.csv')
# print('gichi-baapinodawadwaa,"'.strip(string.punctuation))
# FstErrorChecker().up_analyze_str("enyan")

class FstErrorChecker:
    def __init__(self, path=FST_PATH, existing_file=None):
        self.fst = Fst(path)
        self.errors = defaultdict(int)
        self.found = defaultdict(int)
        if existing_file: # optionally load a list of words already found by the FST to save processing time
            with open(existing_file, "r") as file:
                reader = csv.reader(file)
                self.existing = {row[0] for row in reader}
        else:
            self.existing = {}

    
    def run(self, outfile='fst_output.csv'):
        root = tk.Tk()
        root.withdraw()
        infiles = filedialog.askopenfilenames()
        for f in infiles: 
            textfilename = os.path.splitext(os.path.basename(f))[0]
            self.up_analyze_tagged_file(f)
        if textfilename:
            self.outfile = f"{DATE}_{textfilename}_errors.csv"

        # self.report_to_csv(outfile, textfile=textfilename) # yes, filename is screwy if we selected multiple files

    
    def tag_errors_in_text(self, outfile):
        taggedtext = self.originaltext
        sortederrs = dict(sorted(self.errors.items(), key=lambda x: len(x[0]))) # by word length
        for error in sortederrs:
            pattern = r"(?<![\w\-])" + re.escape(error) + r"(?![\w\-])" # only replace stand-alone words, not substrings
            taggedtext = re.sub(pattern, 
                                lambda match: f"<{flag}>{match.group(0)}</{flag}>", 
                                taggedtext, 
                                flags=re.IGNORECASE)
        
        with open(outfile, "w") as out_file:
            out_file.write(f"Errors: {len(self.errors)}; words successfully parsed: {len(self.found)}; file word count: {len(self.originaltext.split())}\n\n")
            out_file.write("Error report: \n")

            sortederrs = dict(sorted(self.errors.items(), key=lambda x: x[1], reverse=True))
            for key, value in sortederrs.items():
                out_file.write(f"{key}: {value}\n")
            out_file.write("\n\n")
            out_file.write(taggedtext)    


    
    def report_to_csv(self, outfile):

        sortederrs = dict(sorted(self.errors.items(), key=lambda x: x[1], reverse=True)) # by frequency
        outfile = os.path.join(ERROR_REPORTS_PATH, r"single_file_reports", outfile)
        with open(outfile, 'w', newline='') as out_file:
            writer = csv.writer(out_file)
            if self.outfile:
                writer.writerow([self.outfile])
            for key, value in sortederrs.items():
                writer.writerow([key, value])
        print(f"Saved error report to {os.path.realpath(outfile)}")
    
    def write_found_to_csv(self, outfile):
        
        with open(outfile, 'w', newline='') as out_file:
            writer = csv.writer(out_file)
            for key in self.found:
                writer.writerow([key])

    def up_analyze_str(self, str):
        up_analyze_str(str, self.fst)

    def up_analyze_full_text(self, infile):
        with open(infile, "r", encoding='utf-8', errors='replace') as in_file:
            self.originaltext = in_file.read()
            for word in split_text(self.originaltext, replace_pagebreak_marker=True):
                self.up_analyze_word(word)
    
    def up_analyze_tagged_file(self, f):

        with open(f, "r", encoding='utf-8', errors='replace') as in_file:
            taggedtext = in_file.read()
        sections = list(filter(None, re.split(r'(<.*?>)', taggedtext)))  # parantheses () keep the matched text in the results
        is_ojibwe = False
        print("Up-analyzing file:", f)
        
        for section in sections:
            
            if section.startswith("<") and section.endswith(">"): # section tag
                print(f"On section {section}")
                if section.endswith(" O>"):
                    is_ojibwe = True
                elif section.endswith(" E>"):
                    is_ojibwe = False
            else: 
                if is_ojibwe:
                    for word in split_text(section, replace_pagebreak_marker=True):
                        if not (re.match(r"^(\[|\()\d+(\]|\))", word)): # ignore paragraph numbers
                        # logging.warning(f"working on {word}")

                            self.up_analyze_word(word)


    def up_analyze_word(self, word):
        self.found, self.errors = up_analyze_word(word, self.fst, self.found, self.errors, self.existing)