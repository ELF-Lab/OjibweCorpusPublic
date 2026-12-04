import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from ojibwe_corpus.txt_parsing.flookup_process import flookup


def parse_et_from_path(xml_path: Path) -> ET.Element:
    return ET.parse(xml_path).getroot()

def is_word_token(token: str) -> bool:
    # contains letter or digit (can't use FST output because not all words are parsed)
    return any(character.isalnum() for character in token)

def get_original_readings(word_forms: list[str]):
    unique_word_forms = list(dict.fromkeys(word_forms))
    results = flookup(unique_word_forms)

    readings_by_word = {
        result["word_form"]: tuple(result["fst_analyses"])
        for result in results
    }
    
    return readings_by_word


def get_xml_counts(xml_path: Path) -> dict[str, object]:
    root = parse_et_from_path(xml_path)
    tokens = root.findall(".//token")
    sents = root.findall(".//sentence")
        
    word_forms = [
        token.get("word").strip()
        for token in tokens
        if is_word_token(token.get("word").strip())
    ]

    original_readings_by_word = get_original_readings(word_forms)

    token_count = len(tokens)
    sentence_count = len(sents)

    word_count = 0
    non_word_token_count = 0

    parsed_word_count = 0
    unparsed_word_count = 0

    original_reading_count = 0
    disambiguated_reading_count = 0

    pre_ambiguous_word_count = 0
    post_unambiguous_word_count = 0
    post_ambiguous_word_count = 0

    reading_count_distribution = Counter()

    for token in tokens:
        word_form = token.get("word").strip()

        if not is_word_token(word_form):
            non_word_token_count += 1
            continue
        
        word_count += 1

        original_readings = original_readings_by_word[word_form]
        if len(original_readings) > 1:
            pre_ambiguous_word_count += 1
        original_reading_count += len(original_readings)


        valid_readings = []

        for fst_output in token.findall("fst_output"):
            analysis = fst_output.get("analysis")

            if analysis:
                valid_readings.append(analysis)

        valid_reading_count = len(valid_readings)
        reading_count_distribution[valid_reading_count] += 1
        disambiguated_reading_count += valid_reading_count

        if valid_reading_count == 0:
            unparsed_word_count += 1
        else:
            parsed_word_count += 1

            if valid_reading_count == 1:
                post_unambiguous_word_count += 1
            else:
                post_ambiguous_word_count += 1

    return {
        "token_count": token_count,
        "sentence_count": sentence_count,
        "word_count": word_count,
        "non_word_token_count": non_word_token_count,
        "parsed_word_count": parsed_word_count,
        "unparsed_word_count": unparsed_word_count,
        "original_reading_count": original_reading_count,
        "disambiguated_reading_count": disambiguated_reading_count,
        "pre_ambiguous_word_count": pre_ambiguous_word_count,
        "post_unambiguous_word_count": post_unambiguous_word_count,
        "post_ambiguous_word_count": post_ambiguous_word_count,
        "reading_count_distribution": dict(
            sorted(reading_count_distribution.items())
        ),
    }


def get_text_stats(xml_path: Path, print_row_format: bool = False) -> dict[str, object]:
    counts = get_xml_counts(xml_path)

    tokens = counts["token_count"]
    sents = counts["sentence_count"]
    words = counts["word_count"]
    non_words = counts['non_word_token_count']
    parsed_words = counts["parsed_word_count"]
    original_readings = counts["original_reading_count"]
    disambiguated_readings = counts["disambiguated_reading_count"]

    coverage = parsed_words / words if words else 0.0
    average_readings = disambiguated_readings / parsed_words if parsed_words else 0.0
    disambig_diff = (counts['pre_ambiguous_word_count'] - counts['post_ambiguous_word_count']) / counts['pre_ambiguous_word_count']

    if print_row_format:
        print(f"# sents: {sents}, # tokens: {words}, # parsed tokens: {parsed_words}, % {coverage:.1%}")
        print(f"pre-CG: {counts['pre_ambiguous_word_count']}, post-CG: {counts['post_ambiguous_word_count']}, % Diff: {disambig_diff:.1%}")
    else: 
        print(f"\nToken count: {tokens}")
        print(f"Sentence count: {sents}")
        print(f"Word tokens: {words}")
        print(f"Non-word tokens: {non_words}")

        print(f"Parsed word tokens: {parsed_words}")
        print(f"Unparsed word tokens: {counts['unparsed_word_count']}")


        print(f"Pre-disambiguation FST analyses: {original_readings}")
        print(f"Post-disambiguation FST analyses: {disambiguated_readings}")

        print(f"\nFST coverage/recall: {coverage:.2%}")
        print(f"Average valid readings per parsed token: {average_readings:.2f}")

        print(f"\nPre-CG ambiguous parsed tokens: {counts['pre_ambiguous_word_count']}")
        print(f"Post-CG ambiguous parsed tokens: {counts['post_ambiguous_word_count']}")
        print(f"Post-CG unambiguous parsed tokens: {counts['post_unambiguous_word_count']}")
        print(
            "Reading-count distribution: "
            f"{counts['reading_count_distribution']}"
        )

    return {**counts}