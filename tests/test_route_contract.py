from main import app


def test_all_routers_are_registered():
    paths = app.openapi()["paths"]
    expected = {
        "/auth/register": {"post"},
        "/auth/login": {"post"},
        "/auth/me": {"get"},
        "/cart": {"get", "post", "delete"},
        "/cart/{product_id}": {"put", "delete"},
        "/orders": {"get", "post"},
        "/orders/{order_id}": {"get"},
        "/products": {"get"},
        "/products/filter": {"get"},
        "/products/{product_id}": {"get"},
        "/products/{product_id}/reviews": {"get", "post"},
        "/products/{product_id}/related": {"get"},
        "/wishlist": {"get"},
        "/wishlist/{product_id}": {"post", "delete"},
        "/ai-search/": {"get"},
        "/hybrid-search/": {"get"},
        "/admin/dynamic-pricing/products": {"get"},
        "/admin/analytics/overview": {"get"},
        "/admin/analytics/sales": {"get"},
    }
    for path, methods in expected.items():
        assert methods <= paths[path].keys(), path


def test_admin_prefixes_not_swapped():
    from app.routers import admin_analytics, dynamic_pricing

    assert dynamic_pricing.router.prefix == "/admin/dynamic-pricing"
    assert admin_analytics.router.prefix == "/admin/analytics"
