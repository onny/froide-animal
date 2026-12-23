ANIMAL_TOPICS = {
    "animal": [
        ["landuse", "farmyard"],
        ["landuse", "farm"],
        ["place", "farm"],
        ["building", "farm"],
        ["building", "barn"],
        ["building", "cowshed"],
        ["building", "stable"],
        ["building", "sty"],
        ["building", "livestock"],
        ["amenity", "animal_shelter"],
        ["amenity", "animal_boarding"],
    ],
}

ANIMAL_CATEGORIES = {
    "farmyard": "farmyard",
    "farm": "farm",
    "farmland": "farmland",
    "barn": "barn",
    "cowshed": "cowshed",
    "stable": "stable",
    "sty": "sty",
    "livestock": "livestock",
    "animal_shelter": "animal_shelter",
    "animal_boarding": "animal_boarding",
}


def category_func(tags):
    for key in ("landuse", "place", "building", "amenity", "shop"):
        value = tags.get(key)
        if value in ANIMAL_CATEGORIES:
            return ANIMAL_CATEGORIES[value]
    return tags.get("amenity") or tags.get("shop") or tags.get("tourism") or tags.get("government") or ""


def configure(settings_module):
    from configurations import pristinemethod

    if not hasattr(settings_module, "AMENITY_TOPICS"):
        settings_module.AMENITY_TOPICS = ANIMAL_TOPICS
    if not hasattr(settings_module, "AMENITY_CATEGORY_FUNC"):
        settings_module.AMENITY_CATEGORY_FUNC = pristinemethod(category_func)
