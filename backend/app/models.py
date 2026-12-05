from typing import Literal

from pydantic import BaseModel, Field


class SupplierQuoteIn(BaseModel):
    supplier: str = Field(min_length=1)
    price: float = Field(ge=0)
    is_ondc: bool = False
    lead_time_days: int = Field(default=2, ge=0)


class ProductIn(BaseModel):
    sku: str | None = None
    barcode: str = Field(min_length=1)
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    price: float = Field(ge=0, description="Selling price in rupees")
    cost: float = Field(default=0, ge=0, description="Wholesale cost price in rupees")
    stock: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=5, ge=0)
    category: str = "General"
    unit: str = "pc"
    supplier_quotes: list[SupplierQuoteIn] = Field(default_factory=list)


class CheckoutItemIn(BaseModel):
    sku: str = Field(min_length=1, description="SKU id or product barcode")
    qty: int = Field(default=1, ge=1)


class PaymentIn(BaseModel):
    mode: Literal["cash", "upi", "udhaar"] = "cash"
    upi_ref: str | None = None


class CheckoutIn(BaseModel):
    items: list[CheckoutItemIn] = Field(min_length=1)
    payment: PaymentIn = Field(default_factory=PaymentIn)
    customer_id: str | None = None
    idempotency_key: str | None = Field(default=None, min_length=1)
    note: str | None = None


class SaleIn(BaseModel):
    barcode: str = Field(min_length=1)
    qty: int = Field(default=1, ge=1)
    payment: Literal["cash", "upi", "udhaar"] = "cash"
    customer_id: str | None = None
    idempotency_key: str | None = None


class CustomerIn(BaseModel):
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    phone: str | None = None
    credit_limit: float | None = Field(default=None, gt=0)


class SettlementIn(BaseModel):
    amount: float = Field(gt=0)
    note: str | None = "Payment received"
    idempotency_key: str | None = None


class ShopProfileIn(BaseModel):
    name: str = Field(min_length=1)
    upi_vpa: str = Field(min_length=3)
    credit_limit_default: float = Field(default=5000, gt=0)
