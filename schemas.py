from typing_extensions import TypedDict, NotRequired
from typing import Literal


class Restaurant(TypedDict):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    open_hours: str
    price_band: int
    lat: float
    lng: float


class Search(TypedDict):
    restaurants: list[Restaurant]


class Dish(TypedDict):
    id: str
    restaurant_id: str
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    allergens: list[str]
    jain_friendly: bool
    prep_minutes: int
    spice_level: int
    price: int
    rating: float
    eta: int


class Menu(TypedDict):
    restaurant: Restaurant
    dishes: list[Dish]


class Item(Dish):
    quantity: int
    restaurant: str


class Cart(TypedDict):
    items: list[Item]
    total: int
    eta: int
    city: str
    address: str


class Preview(Cart):
    confirmation_id: str
    stage: int
    requires_confirmation: bool


class Order(Cart):
    order_id: str
    placed: float
    status: Literal[
        "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"
    ]


from pydantic import BaseModel, model_serializer


class Checkout(BaseModel):
    items: list[Item]
    total: int
    eta: int
    city: str
    address: str
    order_id: str | None = None
    placed: float | None = None
    status: str | None = None
    confirmation_id: str | None = None
    stage: int | None = None
    requires_confirmation: bool | None = None

    @model_serializer(mode="wrap")
    def omit_absent(self, handler):
        return {k: v for k, v in handler(self).items() if v is not None}
