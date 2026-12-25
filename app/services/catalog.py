from collections.abc import Iterable

from app.db_models.product import Product
from app.schemas.catalog import CatalogFilters
from app.services.inventory import product_sizes


def current_price(product: Product) -> float:
    return product.discountedPrice if product.discountedPrice > 0 else product.price


def apply_filters(products: Iterable[Product], params: CatalogFilters) -> list[Product]:
    flavors = {s.casefold() for s in params.flavors}
    tags = {s.casefold() for s in params.tags}
    sizes = {s.casefold() for s in params.sizes}

    def matches(product: Product) -> bool:
        if params.category and product.category.casefold() != params.category.casefold():
            return False
        if flavors and product.flavor.casefold() not in flavors:
            return False
        if tags and tags.isdisjoint(s.casefold() for s in product.tags or []):
            return False
        if sizes and sizes.isdisjoint(s["label"].casefold() for s in product_sizes(product)):
            return False
        price = current_price(product)
        if params.minPrice is not None and price < params.minPrice:
            return False
        if params.maxPrice is not None and price > params.maxPrice:
            return False
        if params.sort == "newest":
            return product.isNewArrival
        if params.sort == "bestSeller":
            return product.isBestSeller
        return True

    results = [product for product in products if matches(product)]
    if params.sort in {"priceLow", "priceHigh"}:
        results.sort(key=current_price, reverse=params.sort == "priceHigh")
    elif params.sort == "ratingHigh":
        results.sort(key=lambda product: product.rating, reverse=True)
    return results
