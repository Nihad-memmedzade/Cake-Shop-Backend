# Cake House API

FastAPI serves the Cake House React storefront and the administrator dashboard. The application stores customer accounts, reviews, wishlists, carts, orders and a multilingual product catalogue in PostgreSQL. Search and recommendations use pgvector. See [BASLA.md](BASLA.md) for the combined Azerbaijani setup guide.

## Responsibilities

| Path | Responsibility |
| --- | --- |
| `main.py` | Application lifecycle, CORS and route registration |
| `app/core` | Configuration, token handling, password verification and access control |
| `app/db_models` | SQLAlchemy tables and relationships |
| `app/schemas` | Pydantic validation and public response contracts |
| `app/routers` | HTTP endpoints, authentication dependencies and request parameters |
| `app/services` | Stock control, checkout, order history, catalogue filters, ranking, pricing suggestions and analytics |
| `scripts` | Catalogue import and export, embedding generation and evaluation |
| `database` | Multilingual demonstration data |
| `evaluation` | Relevance labels and historical measurements |
| `tests` | Unit, HTTP contract and PostgreSQL integration tests |

## Local setup

Use Python 3.12 and PostgreSQL with the pgvector extension installed. The following PowerShell commands run from the backend directory.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Set `DATABASE_URL` to a PostgreSQL connection URL and copy the generated value into `SECRET_KEY` in the local environment file. URL-encode special characters in database credentials. Keep this file private. The development fallback key changes at each restart. Production requires an explicit database URL and a stable secret. Configure `ORIGINS` with the exact browser origins, separated by commas.

Run the following SQL in the selected database with a role allowed to enable the extension.

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### Existing Cake House database

Back up the database first. Retain the existing multilingual catalogue and embeddings. Skip seeding. The API creates missing tables, including `checkout_requests` and `order_address_extras`. It does not migrate existing columns. The application role needs permission to create missing tables at startup. Check any schema differences on a copy first.

A product-only JSON snapshot can be taken from the configured database. This excludes accounts, transactions and embeddings. It does not replace a database backup.

```powershell
.\.venv\Scripts\python.exe -m scripts.catalog --export catalog.local.json
```

### Empty development database

Choose one catalogue source. The default demo reconstructs 16 products using the supplied evaluation IDs and titles. Descriptions, translations, inventory and some images are illustrative. IDs 11 through 16 reuse example photos. For the original catalogue, use an export that matches the reference product IDs, titles and eight translation fields.

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_products
.\.venv\Scripts\python.exe -m scripts.generate_embeddings
```

To import a compatible export, replace the first command with `.\.venv\Scripts\python.exe -m scripts.seed_products --source catalog.local.json`. Both import modes refuse to modify a populated catalogue. The embedding command replaces product vectors in the selected database. Run it after updating searchable fields. It checks token lengths before writing. The first run downloads the multilingual MiniLM model and requires an internet connection and sufficient disk space.

### Start the server

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open [the API reference](http://127.0.0.1:8000/docs). The companion storefront runs on port 5173. For a local administrator, register a dedicated account and assign it the admin role in the test database. New users have the customer role.

## Behaviour and constraints

- Cart quantities are distinct from available stock. Sizes share the same product inventory. A product with listed sizes requires a valid size.
- Checkout locks the customer and affected products in a stable order. It recalculates prices and 5% VAT, deducts stock when the pending order is saved and removes matching quantities from the cart in one transaction. Repeating a request with the same customer, payload and `Idempotency-Key` returns the existing order. A different payload with that key returns HTTP 409.
- Cash and bank transfer are payment selections. This application does not process a card payment, automate order cancellation or automatically return inventory after a manual status change.
- Optional address data is stored separately so existing order columns are retained. The API rounds amounts with decimal arithmetic before writing to the original floating-point columns.
- Administrator analytics count completed, delivered and paid orders as sales. Pricing suggestions leave stored prices unchanged.
- `/hybrid-search/` combines multilingual keyword matches and selected semantic candidates with reciprocal rank fusion. `/ai-search/` ranks in-stock products by cosine similarity. Both apply filters and sorting to the retrieved candidate set. Standalone semantic search can return weak matches. Text queries must contain 2–300 characters after whitespace normalization.
- The model is loaded on demand. Product vectors have 384 dimensions. Recommendations use product similarity with a category and flavour fallback when an embedding is absent.

## Verification

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
```

The six integration tests require `TEST_DATABASE_URL` pointing to a dedicated PostgreSQL database with pgvector enabled and schema creation privileges. Each test creates and removes its own temporary schema. Without this setting pytest skips those tests. The other 24 tests do not need a running database.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_ai_search --repeat 3
.\.venv\Scripts\python.exe -m scripts.validate_unseen_search
```

Run the evaluations on a separate, fully stocked reference catalogue with current embeddings. The 15 prepared and 9 additional queries measure keyword, semantic and hybrid retrieval. Generated CSV files go to `evaluation/runs/`. Files in `evaluation/archived/` are historical project evidence. New measurements depend on catalogue content, the model and the runtime environment. Latency in these scripts excludes HTTP transit.
