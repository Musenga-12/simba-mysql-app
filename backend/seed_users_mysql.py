from dotenv import load_dotenv

from auth_utils import hash_password
from db import get_db

load_dotenv()

USERS = [
    {
        "id": "11111111-1111-4111-8111-111111111111",
        "email": "buyer@test.com",
        "password": "password123",
        "full_name": "Demo Buyer",
        "role": "buyer",
        "phone": "+250 700 000 001",
    },
    {
        "id": "22222222-2222-4222-8222-222222222222",
        "email": "admin@test.com",
        "password": "admin123",
        "full_name": "Demo Admin",
        "role": "market_rep",
        "phone": "+250 700 000 002",
    },
]

UPSERT_USER = """
INSERT INTO users (
  id, email, password_hash, full_name, role, phone, city
) VALUES (
  %s, %s, %s, %s, %s, %s, 'Kigali'
)
ON DUPLICATE KEY UPDATE
  password_hash = VALUES(password_hash),
  full_name = VALUES(full_name),
  role = VALUES(role),
  phone = VALUES(phone),
  city = VALUES(city)
"""


def main():
    rows = [
        (
            user["id"],
            user["email"],
            hash_password(user["password"]),
            user["full_name"],
            user["role"],
            user["phone"],
        )
        for user in USERS
    ]

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.executemany(UPSERT_USER, rows)
        cursor.close()

    print("Seeded demo users:")
    print("buyer@test.com / password123")
    print("admin@test.com / admin123")


if __name__ == "__main__":
    main()
