import os
import re

ENTRY_PATTERN = re.compile(r"^\d+\.\s")


def read_file_with_weight(category, average, minimum, maximum, filters):
    """Read one category file and return the lists used by the selector."""
    elements, weights, rarities, descriptions = [], [], [], []
    temp_description = []
    weight_sum = 0
    minimum, average, maximum = float(minimum), float(average), float(maximum)
    markers = {
        "(Nsfw)": filters["pgmode"],
        "(Character)": filters["classicfamiliar"],
        "(Tech)": filters["scifi"],
    }

    filename = os.path.join("gachafiles", category + ".txt")
    with open(filename, "r") as file:
        for line in file:
            if ENTRY_PATTERN.match(line):
                element, rarity = line.strip().split(",")[:2]
                rarity = float(rarity)
                weight = 1 / pow(4, abs(average - rarity))
                elements.append(element)
                weights.append(weight)
                rarities.append(rarity)
                if rarity <= maximum and minimum < rarity:
                    weight_sum += weight
                if temp_description:
                    descriptions.append(" ".join(temp_description).strip())
                    temp_description = []
                continue

            excluded = False
            for marker, enabled in markers.items():
                if marker not in line:
                    continue
                if enabled:
                    elements.pop()
                    weights.pop()
                    rarities.pop()
                    excluded = True
                    break
                line = line.replace(marker, "")
            if not excluded:
                temp_description.append(line)

    if temp_description:
        descriptions.append(" ".join(temp_description).strip())

    return elements, weights, rarities, descriptions, weight_sum, category.capitalize()
