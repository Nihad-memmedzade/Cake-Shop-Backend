from pydantic import BaseModel, Field


class CartItemCreate(BaseModel):
    productId: int = Field(gt=0, le=2147483647)
    quantity: int = Field(default=1, ge=1, le=2147483647)
    size: str | None = Field(default=None, max_length=40)


class CartItemUpdate(BaseModel):
    quantity: int = Field(..., ge=1, le=2147483647)
    size: str | None = Field(default=None, max_length=40)


class CartActionResponse(BaseModel):
    message: str
    productId: int | None = None
