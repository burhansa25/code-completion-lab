"""Language registry for the HJ nine-language candidate resources.

Declaring a language does not mean its grammar, native parser and reports exist.
"""

LANGUAGES = {
    "c": {"extension": ".c", "label": "C"},
    "cpp": {"extension": ".cpp", "label": "C++"},
    "haskell": {"extension": ".hs", "label": "Haskell"},
    "java": {"extension": ".java", "label": "Java"},
    "javascript": {"extension": ".js", "label": "JavaScript"},
    "php": {"extension": ".php", "label": "PHP"},
    "python": {"extension": ".py", "label": "Python"},
    "ruby": {"extension": ".rb", "label": "Ruby"},
    "smallbasic": {"extension": ".sb", "label": "Microsoft Small Basic"},
}


def label_for(language):
    return LANGUAGES[language]["label"]


def extension_for(language):
    return LANGUAGES[language]["extension"]


def extensions_for(language):
    """All source suffixes supported by HJ; keep extension_for for legacy callers."""
    return (".cpp", ".cc", ".cxx") if language == "cpp" else (extension_for(language),)
