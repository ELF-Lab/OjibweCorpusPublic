import subprocess, os, string, platform, re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PKG_ROOT = Path(__file__).resolve().parents[1]
FOMABIN_PATH = PKG_ROOT / "fst" / "OjibweMorph-v1_2_2_BETA.fomabin"

_FST_CACHE: dict[str, tuple[str, ...]] = {}

def _run_flookup(input_words):
    if not input_words:
        return []

    input_str = "\n".join(input_words) + "\n"

    proc = subprocess.run(
        ["flookup", FOMABIN_PATH, "-x"],
        input=input_str,
        text=True,
        capture_output=True,
        encoding="utf-8",
    )

    if proc.returncode != 0:
        raise RuntimeError(
            "flookup failed:\n"
            f"{proc.stderr.strip()}"
        )

    parsed = proc.stdout.strip()
    blocks = parsed.split("\n\n") if parsed else []

    results = []

    for block in blocks:
        analyses = []

        for line in block.splitlines():
            if "\t" in line:
                _, rhs = line.split("\t", 1)
            else:
                rhs = line

            rhs = rhs.strip()
            if rhs and rhs != "+?":
                analyses.append(rhs)

        results.append(analyses)

    return results

def flookup(input_words):
    """returns a list of dicts {"word_form": str, "fst_analyses": [RHS strings]}"""
    words = list(input_words)
    if not words:
        return []

    missing_words = list(dict.fromkeys(word for word in words if word not in _FST_CACHE))

    if missing_words:
        missing_analyses = _run_flookup(missing_words)
        for word, analyses in zip(missing_words, missing_analyses, strict=True):
            _FST_CACHE[word] = tuple(analyses)

    return [{"word_form": word, "fst_analyses": list(_FST_CACHE[word])} for word in words]
    
def clear_fst_cache():
    _FST_CACHE.clear()

def is_flookup_available() -> bool:
    """
    Check if flookup is installed in the system.

    Returns
    -------
    bool
        True if flookup is installed and accessible, otherwise False.

    True
    """
    print(f"FST file is {FOMABIN_PATH}")
    command = ['flookup', FOMABIN_PATH, "-h"]  
    output = subprocess.run(command, input='', capture_output=True, text=True)
    
    sep = os.sep
    # extract fst version from filepath 
    fst_version = re.search(f'fst{sep}.*fomabin', str(FOMABIN_PATH)).group().strip("fst").strip(".fomabin").strip(sep) # to use in multichapter_to_xml 
    
    return output.returncode == 0, fst_version # return code = 0 means calling flookup successfully  