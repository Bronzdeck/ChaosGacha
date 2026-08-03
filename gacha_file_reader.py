import os
import re

ENTRY_PATTERN = re.compile(r"^\d+\.\s*[^,]+,\s*-?\d+(?:\.\d+)?")
CONTENT_MARKERS = {"(Nsfw)": "pgmode", "(Character)": "classicfamiliar", "(Tech)": "scifi"}
LEADING_TAGS_PATTERN = re.compile(r"^\s*((?:#?\s*\([^()\r\n]+\)\s*)+)")
Number = str | float
Entry = tuple[str, float, str]
ReadResult = tuple[list[str], list[float], list[float], list[str], float, str]


def category_path(category: str) -> str:
    return os.path.join("gachafiles", category + ".txt")


def read_entries(category: str, filters: dict[str, bool]) -> list[Entry]:
    entries: list[Entry] = []
    element: str | None = None
    rarity = 0.0
    description_lines: list[str] = []
    excluded = False

    with open(category_path(category), "r", encoding="utf-8") as file:
        for line in file:
            if ENTRY_PATTERN.match(line):
                if element is not None and not excluded:
                    entries.append((element, rarity, " ".join(description_lines).strip()))
                element, rarity_text = line.strip().split(",")[:2]
                rarity = float(rarity_text)
                description_lines, excluded = [], False
                continue

            for marker, filter_name in CONTENT_MARKERS.items():
                if marker in line and filters[filter_name]:
                    excluded = True
            if not excluded:
                description_lines.append(line)

    if element is not None and not excluded:
        entries.append((element, rarity, " ".join(description_lines).strip()))
    return entries


def read_description_tags(category: str) -> list[str]:
    """Return parenthesized tags found at the beginning of entry descriptions."""
    tags: set[str] = set()
    for _element, _rarity, description in read_entries(category, {name: False for name in CONTENT_MARKERS.values()}):
        match = LEADING_TAGS_PATTERN.match(description)
        if match:
            tags.update(re.findall(r"\([^()\r\n]+\)", match.group(1)))
    return sorted(tags, key=str.casefold)


def clean_description(description: str) -> str:
    for marker in CONTENT_MARKERS:
        description = description.replace(marker, "")
    return description.strip()


def apply_regex_filter(entries: list[Entry], regex_filter: str, whitelist: bool) -> list[Entry]:
    if not regex_filter:
        return entries
    pattern = re.compile(regex_filter, re.IGNORECASE)
    return [entry for entry in entries if bool(pattern.search(f"{entry[0]}\n{entry[2]}")) == whitelist]


def apply_regex_filters(entries: list[Entry], global_filter: str, global_whitelist: bool, category_filter: str, category_whitelist: bool) -> list[Entry]:
    return apply_regex_filter(apply_regex_filter(entries, global_filter, global_whitelist), category_filter, category_whitelist)


def _empty_filter_reason(entries: list[Entry], global_filter: str, global_whitelist: bool, category_filter: str, category_whitelist: bool) -> str | None:
    global_entries = apply_regex_filter(entries, global_filter, global_whitelist)
    category_entries = apply_regex_filter(entries, category_filter, category_whitelist)
    combined_entries = apply_regex_filter(global_entries, category_filter, category_whitelist)
    if combined_entries:
        return None
    if global_filter and not global_entries and category_filter and not category_entries:
        return "global and category filters"
    if global_filter and not global_entries:
        return "global filter"
    if category_filter and not category_entries:
        return "category filter"
    return "combination of the global and category filters"


def filter_block_status(category: str, filters: dict[str, bool], minimum: Number, maximum: Number, global_filter: str = "", global_whitelist: bool = True, category_filter: str = "", category_whitelist: bool = True) -> tuple[str, str] | None:
    """Return (severity, cause) when regex filters empty a category or its rarity range."""
    entries = read_entries(category, filters)
    if not entries or (not global_filter and not category_filter):
        return None

    reason = _empty_filter_reason(entries, global_filter, global_whitelist, category_filter, category_whitelist)
    if reason:
        return "all", reason

    minimum, maximum = float(minimum), float(maximum)
    range_entries = [entry for entry in entries if minimum < entry[1] <= maximum]
    if not range_entries:
        return None
    reason = _empty_filter_reason(range_entries, global_filter, global_whitelist, category_filter, category_whitelist)
    return ("range", reason) if reason else None


def read_file_with_weight(category: str, average: Number, minimum: Number, maximum: Number, filters: dict[str, bool], global_filter: str = "", global_whitelist: bool = True, category_filter: str = "", category_whitelist: bool = True) -> ReadResult:
    """Read one category file and return the lists used by the selector."""
    minimum, average, maximum = float(minimum), float(average), float(maximum)
    entries = apply_regex_filters(read_entries(category, filters), global_filter, global_whitelist, category_filter, category_whitelist)
    elements = [entry[0] for entry in entries]
    rarities = [entry[1] for entry in entries]
    descriptions = [clean_description(entry[2]) for entry in entries]
    weights = [1 / pow(4, abs(average - rarity)) for rarity in rarities]
    weight_sum = sum(weight for weight, rarity in zip(weights, rarities) if minimum < rarity <= maximum)
    return elements, weights, rarities, descriptions, weight_sum, category.capitalize()
