from typing import Literal

from pydantic import BaseModel, Field


class ProductIn(BaseModel):
    barcode: str = Field(min_length=1)
    name: str
    price: float = Field(ge=0, description="Selling price in rupees")
    stock: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=5, ge=0)
    unit: str = "pc"
    aliases: list[str] = Field(default_factory=list, description="Other names the shopkeeper may say")


class SaleIn(BaseModel):
    barcode: str
    qty: int = Field(default=1, ge=1)
    payment: Literal["cash", "upi", "udhaar"] = "cash"
    customer_id: str | None = None


class CustomerIn(BaseModel):
    name: str
    phone: str | None = None
