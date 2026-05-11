from math import ceil
from typing import Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from db import execute, fetch_all, fetch_one

router = APIRouter()


def require_market_rep(_token: str):
    # Full MySQL auth can be migrated next. For now, keep product reads public
    # and accept any bearer token for admin product changes.
    if not _token:
        raise HTTPException(status_code=401, detail="Unauthorized")


class ProductBody(BaseModel):
    name: str
    price: float
    category: str
    unit: str = "Pcs"
    image: Optional[str] = None
    in_stock: bool = True


def normalize_product(row):
    if not row:
        return row
    row["price"] = float(row["price"])
    row["in_stock"] = bool(row["in_stock"])
    return row


def get_next_product_id() -> int:
    row = fetch_one("SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM products")
    return int(row["next_id"])


@router.get("")
def list_products(
    category: str = None,
    search: str = None,
    page: int = 1,
    limit: int = 20,
    sort: str = None,
    price_min: Optional[float] = None,
    price_max: Optional[float] = None,
):
    page = max(page, 1)
    limit = min(max(limit, 1), 200)

    filters = []
    params = []

    if category:
        filters.append("category = %s")
        params.append(category)
    if search:
        filters.append("name LIKE %s")
        params.append(f"%{search}%")
    if price_min is not None:
        filters.append("price >= %s")
        params.append(price_min)
    if price_max is not None:
        filters.append("price <= %s")
        params.append(price_max)

    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    count_row = fetch_one(f"SELECT COUNT(*) AS total FROM products {where_sql}", tuple(params))
    total = int(count_row["total"])

    order_sql = {
        "price_asc": "price ASC",
        "price_desc": "price DESC",
        "name_asc": "name ASC",
    }.get(sort, "id ASC")

    offset = (page - 1) * limit
    rows = fetch_all(
        f"""
        SELECT id, name, price, category, subcategory_id, in_stock, image, unit, created_at
        FROM products
        {where_sql}
        ORDER BY {order_sql}
        LIMIT %s OFFSET %s
        """,
        tuple(params + [limit, offset]),
    )

    return {
        "products": [normalize_product(row) for row in rows],
        "total": total,
        "page": page,
        "limit": limit,
        "pages": ceil(total / limit) if total else 0,
    }


@router.get("/categories")
def get_categories():
    rows = fetch_all(
        """
        SELECT category AS name, COUNT(*) AS count
        FROM products
        GROUP BY category
        ORDER BY category ASC
        """
    )
    return [{"name": row["name"], "count": int(row["count"])} for row in rows]


@router.get("/{product_id}")
def get_product(product_id: int):
    row = fetch_one(
        """
        SELECT id, name, price, category, subcategory_id, in_stock, image, unit, created_at
        FROM products
        WHERE id = %s
        """,
        (product_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="Product not found")
    return normalize_product(row)


@router.post("")
def create_product(body: ProductBody, authorization: str = Header(...)):
    token = authorization.replace("Bearer ", "")
    require_market_rep(token)
    product_id = get_next_product_id()
    execute(
        """
        INSERT INTO products (id, name, price, category, unit, image, in_stock)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (
            product_id,
            body.name.strip(),
            body.price,
            body.category.strip(),
            body.unit.strip() or "Pcs",
            body.image or "",
            body.in_stock,
        ),
    )
    return get_product(product_id)


@router.put("/{product_id}")
def update_product(product_id: int, body: ProductBody, authorization: str = Header(...)):
    token = authorization.replace("Bearer ", "")
    require_market_rep(token)
    execute(
        """
        UPDATE products
        SET name = %s, price = %s, category = %s, unit = %s, image = %s, in_stock = %s
        WHERE id = %s
        """,
        (
            body.name.strip(),
            body.price,
            body.category.strip(),
            body.unit.strip() or "Pcs",
            body.image or "",
            body.in_stock,
            product_id,
        ),
    )
    return get_product(product_id)


@router.delete("/{product_id}")
def delete_product(product_id: int, authorization: str = Header(...)):
    token = authorization.replace("Bearer ", "")
    require_market_rep(token)
    execute("DELETE FROM products WHERE id = %s", (product_id,))
    return {"ok": True}
