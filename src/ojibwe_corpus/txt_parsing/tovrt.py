from pathlib import Path
from os import listdir

import xmltodict

TO_STRIP = '!"#$%&()*+,-.…/:;<=>?@[\\]^`{|}~«»—1234567890[]'  # note _ underscore has been removed

def ensure_dict (data:str|dict) -> dict:
    if isinstance(data, dict):
        return data
    return {'#text':data}

def generate_chapters(chapters_list: list):
    chapters = []
    for chapter in chapters_list:
        paragraphs = []
        for paragraph in as_list(chapter["paragraph"]):
            text_eng = paragraph["text_eng"]
            text_ojb = paragraph["text_ojb"]
            if text_ojb == None:
                print(
                    f">>> NO OJIBWE TEXT chapter {chapter} paragraph {paragraph}"
                )
                continue
            sentences = []
            for sentence in as_list(text_ojb["sentence"]):
                tokens = []
                for token in as_list(sentence["token"]):
                    tokens.append(
                        {
                            "word": token["@word"],
                            "fst_outputs": [
                                {
                                    "lemma": f["@lemma"],
                                    "analysis": f["@analysis"],
                                }
                                for f in as_list(token["fst_output"])
                            ],
                        }
                    )
                sentences.append(
                    {
                        "num": sentence.get("@num",""),
                        "text": sentence.get("sent_text", ""),
                        "tokens": tokens,
                    }
                )
                print(sentence)
            paragraphs.append(
                {
                    "num": paragraph.get("@num", ""),
                    "page_ojb": paragraph.get("@page_ojb", ""),
                    "page_eng": paragraph.get("@page_eng", ""),
                    "sentences": [rebuild_sentence(s) for s in sentences],
                    "text_eng": text_eng,
                }
            )
        chapters.append(
            {
                "num": chapter.get("@num", ""),
                "ojb_title": chapter.get("@ojb_title", ""),
                "eng_title": chapter.get("@eng_title", ""),
                "transcriber": chapter.get("@transcriber", ""),
                "retranscriber": chapter.get("@retranscriber", ""),
                "paragraphs": paragraphs,
                "speakers": [ {
                    "name1" : s.get("@name1", ""),
                    "name2" : s.get("@name2", ""),
                    "affiliation": s.get("@affiliation", ""),
                    "birthdate": s.get("@birthdate", ""),
                    "gender": s.get("@gender", "")
                } for s in as_list(chapter.get("chapter_speaker", []))]
            }
        )
    return chapters


class Div:
    def __init__(self, data):
        self.title = ensure_dict(data["title"])
        self.speaker = ensure_dict(data["speaker"])
        self.transcriber = ensure_dict(data["transcriber"])
        self.editor = ensure_dict(data["editor"])
        self.year = data["year"]
        self.fst_version = data["fst_version"]
        self.date_generated = data["date_generated"]
        self.sections = []
        # handle when there are no sections
        self.chapters = []
        if "section" in data:
            for section in as_list(data["section"]):
                chapters = []
                self.sections.append(
                    {
                        "num": section["@num"],
                        "ojb_title": section["@ojb_title"],
                        "eng_title": section["@eng_title"],
                        "chapters": generate_chapters(as_list(section["chapter"])),
                    }
                )
        else:
            self.chapters = generate_chapters(as_list(data["chapter"]))

    def check_integrity(self):
        for section in self.sections:
            for chapter in section["chapters"]:
                for paragraph in chapter["paragraphs"]:
                    for sentence in paragraph["sentences"]:
                        rebuild_sentence(sentence)

        # additional check for when there are no sections
        for chapter in self.chapters:
            for paragraph in chapter["paragraphs"]:
                for sentence in paragraph["sentences"]:
                    rebuild_sentence(sentence)
        return True

    def generate_vrt(self):
        # adjust to handle no sections
        return "\n".join(
            [
                '<text title="{}" title_en="{}" speaker_name1="{}" speaker_name2="{}" speaker_affiliation="{}" speaker_birthdate="{}" speaker_gender="{}" transcriber="{}" transcriber_en="{}" editors="{}" editors_en="{}" year="{}" fst_version="{}" date_generated="{}">'.format(*(
                    attr_escape(x)
                    for x in (
                        self.title.get("#text",""),
                        self.title.get("@en",""),
                        self.speaker.get("@name1",""),
                        self.speaker.get("@name2",""),
                        self.speaker.get("@affiliation",""),
                        self.speaker.get("@birthdate",""),
                        self.speaker.get("@gender",""),
                        self.transcriber.get("#text",""),
                        self.transcriber.get("@en",""),
                        self.editor.get("#text",""),
                        self.editor.get("en",""),
                        self.year,
                        self.fst_version,
                        self.date_generated
                    )
                ))
            ]
            + (
                [section_vrt(section) for section in self.sections]
                if self.sections
                else [chapter_vrt(chapter) for chapter in self.chapters]
            )
            + ["</text>"]
        )


def section_vrt(section):
    return "\n".join(
        [
            '<section num="{}" ojb_title="{}" eng_title="{}">'.format(
                attr_escape(section["num"]),
                attr_escape(section["ojb_title"]),
                attr_escape(section["eng_title"]),
            ),
        ]
        + [chapter_vrt(chapter) for chapter in section["chapters"]]
        + ["</section>"]
    )


def chapter_vrt(chapter):
    return "\n".join(
        [
            '<chapter num="{}" ojb_title="{}" eng_title="{}">'.format(
                attr_escape(chapter["num"]),
                attr_escape(chapter["ojb_title"]),
                attr_escape(chapter["eng_title"]),
            ),
        ]
        + [paragraph_vrt(paragraph) for paragraph in chapter["paragraphs"]]
        + ["</chapter>"]
    )


def paragraph_vrt(paragraph):
    if paragraph["text_eng"]:
        escape_eng = attr_escape(paragraph["text_eng"])
    else:
        escape_eng = ""
    return "\n".join(
        [
            '<paragraph num="{}" page_ojb="{}" page_eng="{}" text_eng="{}">'.format(
                attr_escape(paragraph["num"]),
                attr_escape(paragraph["page_ojb"]),
                attr_escape(paragraph["page_eng"]),
                escape_eng,
            )
        ]
        + [sentence_vrt(sentence) for sentence in paragraph["sentences"]]
        + ["</paragraph>"]
    )


def sentence_vrt(sentence):
    return "\n".join(
        ['<sentence num="{}">'.format(attr_escape(sentence["num"]))]
        + [token_vrt(token) for token in sentence["rebuilt_tokens"]]
        + ["</sentence>"]
    )


def token_vrt(token):
    metadata = token["token"]
    return "\t".join(
        [
            token["original"],
            "|" + (collect_lemmas(metadata["fst_outputs"]) if metadata else "") + "|",
            "|" + (collect_analyses(metadata["fst_outputs"]) if metadata else "") + "|",
        ]
    )


def collect_set(list, key):
    set = {vrt_escape(x[key]) for x in list}
    return "|".join(set)


def collect_lemmas(l):
    return collect_set(l, "lemma")


def collect_analyses(l):
    return collect_set(l, "analysis")


def vrt_escape(str):
    return (
        str.replace("&", "&amp;")
        .replace(" ", "&#x20;")
        .replace("/", "&sol;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("|", "&vert;")
    )


def attr_escape(str):
    return str.replace('"', "&quot;")


def strip_split(text):
    lstrip_end = len(text) - len(text.lstrip(TO_STRIP))
    rstrip_start = len(text.rstrip(TO_STRIP))
    if lstrip_end >= rstrip_start:
        return "standalone"  # punctuation surrounded by space

    return [text[0:lstrip_end], text[lstrip_end:rstrip_start], text[rstrip_start:]]


def as_list(elements):
    return elements if isinstance(elements, list) else [elements]


def rebuild_sentence(sentence_structure):
    original_words = sentence_structure["text"].split()
    indexed_words = []
    word_count = 0
    for original_word in original_words:
        try:
            stripped_word = original_word.strip(TO_STRIP).lower()

            if not stripped_word:
                # for example, original_word was a standalone " -- ".
                # This won't be present in sentence_structure['tokens'], so indexing will be off.
                indexed_words.append((word_count, original_word))
                continue

            original_token = sentence_structure["tokens"][word_count]["word"]

            if stripped_word != original_token.lower():
                raise ValueError(
                    f"Sentence {original_words} does not match its data structure. \nStripped: {stripped_word} \nOriginal: {original_token}"
                )

            indexed_words.append((word_count, original_word))
            word_count += 1

        except IndexError as e:
            msg = f"! Index mismatch ! << CHECK FOR MISPLACED PUNCTUATION >> \n Original words: {original_words} \n Original token: {original_token} \n Indexed words: {indexed_words} \n Sentence structure: {sentence_structure}"
            raise IndexError(msg).with_traceback(e.__traceback__)

    # indexed_words = [(i, original_words[i]) for (i, word) in enumerate(stripped_words) if word]
    # if [word for word in stripped_words if word] != [token ['word'] for token in sentence_structure['tokens']]:
    #     raise ValueError(f"Sentence {original_words} does not match its data structure")
    sentence = []

    def next_indexed():
        if len(indexed_words) > 0:
            return indexed_words[0][0]
        else:
            return -1

    i = 0
    for original in original_words:
        split = strip_split(original)
        if split == "standalone":
            sentence.append({"original": original, "token": None})
            indexed_words.pop(0)
        elif next_indexed() == i:
            sentence.extend(
                [
                    {"original": split[0], "token": None},
                    {
                        "original": split[1],
                        # 'token': stripped_words[i]
                        "token": sentence_structure["tokens"][i],
                    },
                    {"original": split[2], "token": None},
                ]
            )
            indexed_words.pop(0)
            i += 1

        else:
            sentence.extend(
                [
                    {"original": split[0], "token": None},
                    {"original": split[1], "token": None},
                    {"original": split[2], "token": None},
                ]
            )
            if indexed_words:
                indexed_words.pop(0)
            i += 1

    sentence_structure["rebuilt_tokens"] = [t for t in sentence if t["original"]]
    return sentence_structure


def get_divs(xml_path: Path):
    with open(xml_path, "r", encoding="utf-8") as f:
        doc = xmltodict.parse(f.read(), encoding="utf-8")
        divs = doc["root"]["div"]
    return as_list(divs)

def xml_to_vrt_string(xml_in_path: Path):
    return "\n".join(Div(div).generate_vrt() for div in get_divs(xml_in_path))

def xml_to_vrt(xml_in_path: Path, vrt_out_path: Path):
    with open(vrt_out_path, "w") as f:
        f.write(
            '<corpus lang="ciw" title="Ojibwe Texts" editor="Christopher Hammerly et al.">\n'
        )
        f.write(xml_to_vrt_string(xml_in_path))
        f.write("\n</corpus>\n")

def xml_folder_to_vrt(folder: Path, vrt_out_path: Path):
    vrts = []
    for x in listdir(folder):
        if x.endswith(".xml"):
            print(f"Processing {x}...")
            vrts.append(xml_to_vrt_string(folder+x))
    with open(vrt_out_path, "w") as f:
        f.write(
            '<corpus lang="ciw" title="Ojibwe Texts" editor="Christopher Hammerly et al.">\n'
        )
        f.write("\n".join(vrts))
        f.write("\n</corpus>\n")