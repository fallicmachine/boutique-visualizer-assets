from dataclasses import dataclass, field
from enum import Enum, IntEnum

SCHEMA_VERSION = 1
Z_ORDER = ["hairBack", "body", "eyes", "mouth", "bottom", "top", "shoes", "upperAccessory", "hairFront", "leftAccessory", "rightAccessory", "faceAccessory"]

class Category(IntEnum):
    BODY = 30
    CLOTHING = 31
    ACCESSORIES = 32

class Slot(Enum):
    HAIR = (Category.BODY, 1)
    EYES = (Category.BODY, 2)
    MOUTH = (Category.BODY, 3)
    BODY = (Category.BODY, 4)

    TOP = (Category.CLOTHING, 1)
    BOTTOM = (Category.CLOTHING, 2)
    SHOES = (Category.CLOTHING, 3)

    LEFT_ACCESSORY = (Category.ACCESSORIES, 4)
    RIGHT_ACCESSORY = (Category.ACCESSORIES, 5)
    UPPER_ACCESSORY = (Category.ACCESSORIES, 6)
    FACE_ACCESSORY = (Category.ACCESSORIES, 7)

    @property
    def name(self) -> str:
        first, *rest = super().name.lower().split("_")
        return first + "".join(word.capitalize() for word in rest)

    @classmethod
    def from_pair(cls, category, subcategory):
        try:
            return cls((Category(category), subcategory))
        except ValueError:
            return None
    
@dataclass
class Constants:
    thumbnail_path: str
    preview_path: str
    category_path: str
    cache_version: int

@dataclass
class Layer:
    layer_number: int
    file_path: str
    offset_x: int; offset_y: int; width: int; height: int

@dataclass
class Item:
    id: int
    name: str
    preview_path: str
    layers: list[Layer]

    available: bool = field(default=True,  compare=False)
    first_seen: int | None = field(default=None, compare=False)
    last_seen:  int | None = field(default=None, compare=False)
    status: str = field(default="pending", compare=False)

@dataclass
class CatalogTab:
    subcategory: int
    slot: str
    tab_icon: str
    items: list[Item] = field(default_factory=list)

@dataclass
class CategoryTab:
    category: int
    icon: str
    tabs: list[CatalogTab] = field(default_factory=list)

@dataclass
class Index:
    constants: Constants
    z_order: list[str]
    base_origin_default: list[int]
    base_origin_by_slot: dict[str, list[int]]
    categories: list[CategoryTab] = field(default_factory=list)
    schema_version: int = SCHEMA_VERSION
    generated_at: int | None = None