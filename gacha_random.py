import random

from gacha_file_reader import read_file_with_weight

TIERS = [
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


def choose_category(active_modes):
    return random.choice(tuple(active_modes))


def randomize_rarity(minimum, maximum, average, exponent=4):
    minimum, maximum, average = float(minimum), float(maximum), float(average)
    values, weights = [], []
    value = minimum
    while value < maximum:
        values.append(value)
        weights.append(1 / pow(float(exponent), abs(average - value)))
        value += 0.1
    return float(random.choices(values, weights)[0] + 0.1)


def get_tier(rarity):
    return next((name, color) for upper, name, color in TIERS if rarity < upper)


def run_gacha(active_modes, minimum, average, maximum, filters):
    category = choose_category(active_modes)
    elements, weights, rarities, descriptions, weight_sum, chosen_type = read_file_with_weight(category, average, minimum, maximum, filters)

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
