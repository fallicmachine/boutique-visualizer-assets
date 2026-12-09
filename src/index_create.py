import json
import re
import sys
import time
from collections import defaultdict
from dataclasses import asdict

import requests

from src import schema

### FETCH DATA ###

try:
    r = requests.post(
        "https://fashion.storm8.com/api.php",
        params={
            "cv": "fallicmachine",
            "method": "login"
        },
        data={
            "p": json.dumps({
                "osName": "Android",
                "systemDataVersion": ""
            })
        },
        timeout=15
    )
    r.raise_for_status()
except requests.exceptions.RequestException as e:
    sys.exit(f"Error: request failed: {e}")

try:
    r_json = r.json()
except requests.exceptions.JSONDecodeError:
    sys.exit("Error: failed to decode JSON response.")

if not isinstance(r_json, dict):
    sys.exit("Error: unexpected response structure.")

game_data = r_json.get("gameData")

if game_data is None:
    sys.exit("Error: 'gameData' not found in response.")

app_constants = game_data.get("appConstants")

if app_constants is None:
    sys.exit("Error: 'appConstants' not found in 'gameData'.")

avatar_market_tabs = game_data.get("avatarMarketTabs")

if avatar_market_tabs is None:
    sys.exit("Error: 'avatarMarketTabs' not found in 'gameData'.")

content_cdn_version = game_data.get("contentCdnVersion")

if content_cdn_version is None:
    sys.exit("Error: 'contentCdnVersion' not found in 'gameData'.")

items = game_data.get("items")

if items is None:
    sys.exit("Error: 'items' not found in 'gameData'.")

### POPULATE CONSTANTS ###

thumbnail_path = app_constants.get("itemThumbnailImagePath") 
preview_path = app_constants.get("itemPreviewImagePath")
category_path = app_constants.get("itemCategoryImagePath")

if not all(isinstance(path, str) for path in [thumbnail_path, preview_path, category_path]):
    sys.exit("Error: one or more image paths are missing or not strings.")

try:
    cache_version = int(content_cdn_version)
except (ValueError, TypeError):
    sys.exit("Error: 'contentCdnVersion' is not a valid integer.")

constants = schema.Constants(
    thumbnail_path=thumbnail_path,
    preview_path=preview_path,
    category_path=category_path,
    cache_version=cache_version
)

### POPULATE ITEMS ###

item_map = defaultdict(list)

for _, data in list(items.items()):
    category = data.get("category")

    if category is None:
        continue
    
    subcategory = data.get("subcategory")

    if subcategory is None:
        continue

    id = data.get("id")

    if id is None:
        continue

    name = data.get("name")

    if name is None:
        continue

    image_path = data.get("imagePath")

    if image_path is None:
        continue

    slot = schema.Slot.from_pair(category, subcategory)

    if slot is None:
        continue

    preview_path = f"{slot.name}/{image_path}"
    cropped_image_info = data.get("croppedImageInfo")

    if cropped_image_info is None:
        continue

    nested = "offsetX" not in cropped_image_info and "offsetY" not in cropped_image_info and "width" not in cropped_image_info and "height" not in cropped_image_info
    layers_map = cropped_image_info if nested else {"frame0": cropped_image_info}

    layers = []

    for key, value in layers_map.items():
        m = re.fullmatch(r"frame(\d+)", key)

        if not m or not isinstance(value, dict):
            layers = None
            break

        n = m.group(1)
        offset_x = value.get("offsetX", 0)
        offset_y = value.get("offsetY", 0)

        if not isinstance(offset_x, (int, float)) or not isinstance(offset_y, (int, float)):
            layers = None
            break

        width = value.get("width", 0)
        height = value.get("height", 0)

        if not isinstance(width, (int, float)) or not isinstance(height, (int, float)):
            layers = None
            break

        layers.append(
            schema.Layer(
                int(n),
                f"{slot.name}/item{id}{'-' + n if nested else ''}_{offset_x}x{offset_y}.png",
                offset_x,
                offset_y,
                width,
                height
            )
        )

    if layers is None:
        continue

    layers.sort(key=lambda x: x.layer_number)

    item_map[slot.name].append(
        schema.Item(
            id,
            name,
            preview_path,
            layers
        )
    )

for value in item_map.values():
    value.sort(key=lambda x: x.id)

### POPULATE CATEGORIES ###

categories = []

for curr_category in avatar_market_tabs:
    if not isinstance(curr_category, dict):
        continue

    category = curr_category.get("category")
    image_path = curr_category.get("imagePath")
    subcategories = curr_category.get("subcategories")

    if category is None or image_path is None or subcategories is None or not isinstance(subcategories, list):
        continue

    tabs = []

    for curr_subcategory in subcategories:
        if not isinstance(curr_subcategory, dict):
            continue

        subcategory = curr_subcategory.get("subcategory")

        if subcategory is None:
            continue

        slot = schema.Slot.from_pair(category, subcategory)

        if slot is None:
            continue

        subdirectory_image_path = curr_subcategory.get("imagePath")

        if subdirectory_image_path is None:
            continue

        items = item_map.get(slot.name)

        if items is None:
            continue
        
        tabs.append(
            schema.CatalogTab(
                subcategory,
                slot.name,
                f"ui/{subdirectory_image_path}",
                items
            )
        )

    tabs.sort(key=lambda x: x.subcategory)

    category = schema.CategoryTab(
        category,
        f"ui/{image_path}",
        tabs
    )
    categories.append(category)

categories.sort(key=lambda x: x.category)

### POPULATE INDEX ###

index = schema.Index(
    constants,
    schema.Z_ORDER,
    [0, 11],
    {"eyes": [55, 18], "mouth": [55, 18]},
    categories,
    generated_at=int(time.time())
)

### WRITE FILE ###

with open("index_raw.json", "w") as f:
    json.dump(asdict(index), f, indent=2)