from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OrderBillingDetails(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    companyName: str = Field(default="", max_length=160)
    apartment: str = Field(default="", max_length=120)
    province: str = Field(default="", max_length=100)
    firstName: str = Field(..., min_length=2, max_length=80)
    lastName: str = Field(..., min_length=2, max_length=80)
    country: str = Field(..., min_length=2, max_length=80)
    city: str = Field(..., min_length=2, max_length=80)
    streetAddress: str = Field(..., min_length=3, max_length=180)
    postcode: str = Field(..., min_length=2, max_length=30)
    phone: str = Field(..., min_length=5, max_length=40)
    email: str = Field(max_length=160)


class OrderItemCreate(BaseModel):
    productId: int = Field(gt=0, le=2147483647)
    quantity: int = Field(..., ge=1, le=2147483647)
    size: str | None = Field(default=None, max_length=40)


class OrderCreate(BaseModel):
    billingDetails: OrderBillingDetails
    items: list[OrderItemCreate] | None = None
    paymentMethod: Literal["cash", "bank", "cash_on_delivery"] = "cash_on_delivery"


class OrderItemPublic(BaseModel):
    id: int
    productId: int
    title: str
    image: str | None = None
    price: float
    quantity: int
    size: str | None = Field(default=None, max_length=40)
    subtotal: float


class OrderPublic(BaseModel):
    id: int
    status: str
    companyName: str = Field(default="", max_length=160)
    apartment: str = Field(default="", max_length=120)
    province: str = Field(default="", max_length=100)
    firstName: str
    lastName: str
    country: str
    city: str
    streetAddress: str
    postcode: str
    phone: str
    email: str
    paymentMethod: str
    subtotal: float
    shipping: float
    vat: float
    total: float
    createdAt: str
    items: list[OrderItemPublic]
