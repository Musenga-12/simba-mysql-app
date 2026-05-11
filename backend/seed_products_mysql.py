import json
from pathlib import Path

from dotenv import load_dotenv

from db import get_db

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent
PRODUCTS_FILE = ROOT_DIR / "simba_products.json"


UPSERT_PRODUCT = """
INSERT INTO products (
  id, name, price, category, subcategory_id, in_stock, image, unit
) VALUES (
  %s, %s, %s, %s, %s, %s, %s, %s
)
ON DUPLICATE KEY UPDATE
  name = VALUES(name),
  price = VALUES(price),
  category = VALUES(category),
  subcategory_id = VALUES(subcategory_id),
  in_stock = VALUES(in_stock),
  image = VALUES(image),
  unit = VALUES(unit)
"""


def main():
    data = json.loads(PRODUCTS_FILE.read_text(encoding="utf-8"))
    products = data["products"]

    rows = [
        (
            product["id"],
            product["name"],
            product["price"],
            product["category"],
            product.get("subcategoryId"),
            product.get("inStock", True),
            product.get("image", ""),
            product.get("unit", "Pcs"),
        )
        for product in products
    ]

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.executemany(UPSERT_PRODUCT, rows)
        cursor.close()

    print(f"Seeded {len(rows)} products into MySQL.")


if __name__ == "__main__":
    main()
