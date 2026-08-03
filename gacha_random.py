import random

from gacha_file_reader import ReadResult, read_file_with_weight

Number = str | float
RegexFilter = tuple[str, bool]
GachaResult = tuple[str, float, str, float, str, str, str]
TIERS: list[tuple[float, str, str]] = [
    (1.0, "Trash", "#a39589"),
    (2.0, "Common", "#9c7e5a"),
    (3.0, "Uncommon", "#aed1d1"),
    (4.0, "Rare", "#11d939"),
    (5.0, "Elite", "#1172d9"),
    (6.0, "Epic", "#6811d9"),
    (7.0, "Legendary", "#f7d40a"),
    (8.0, "Mythical", "#fc61ff"),
    (9.0, "Divine", "#ff8c00"),
    (float("inf"), "Transcendent", "#ff0000"),
]


def choose_category(active_modes: set[str]) -> str:
    return random.choice(tuple(active_modes))


def randomize_rarity(minimum: Number, maximum: Number, average: Number, exponent: float = 4) -> float:
    minimum, maximum, average = float(minimum), float(maximum), float(average)
    values, weights = [], []
    value = minimum
    while value < maximum:
        values.append(value)
        weights.append(1 / pow(exponent, abs(average - value)))
        value += 0.1
    return float(random.choices(values, weights)[0] + 0.1)


def get_tier(rarity: float) -> tuple[str, str]:
    return next((name, color) for upper, name, color in TIERS if rarity < upper)


def run_gacha(active_modes: set[str], minimum: Number, average: Number, maximum: Number, filters: dict[str, bool], global_filter: str = "", global_whitelist: bool = True, category_filters: dict[str, RegexFilter] | None = None) -> GachaResult:
    category_filters = category_filters or {}
    available: list[ReadResult] = []
    for category in active_modes:
        category_filter, category_whitelist = category_filters.get(category, ("", True))
        data = read_file_with_weight(category, average, minimum, maximum, filters, global_filter, global_whitelist, category_filter, category_whitelist)
        if data[4] > 0:
            available.append(data)
    if not available:
        raise ValueError("No entries match the active categories, rarity range, and regex filters.")

    elements, weights, rarities, descriptions, weight_sum, chosen_type = random.choice(available)
    while True:
        rarity_pull = randomize_rarity(minimum, maximum, average)
        choices = [(element, weight, rarity, description) for element, weight, rarity, description in zip(elements, weights, rarities, descriptions) if abs(rarity - rarity_pull) <= 0.2]
        if choices:
            break

    element, weight, rarity, description = random.choices(choices, weights=[choice[1] for choice in choices])[0]
    odds = 100 * weight / weight_sum
    tier, color = get_tier(rarity)
    description = description.replace("#", "")
    print(f"Selected element: {element} with rarity: {rarity} and {round(odds, 2)}% odds")
    return element, rarity, description, odds, tier, color, chosen_type
