import os
import sqlite3


def main() -> None:
    # Run idempotently: recreate the DB each time.
    if os.path.exists("nifty100.db"):
        os.remove("nifty100.db")

    conn = sqlite3.connect("nifty100.db")
    conn.execute("PRAGMA foreign_keys = ON")

    with open("db/schema.sql", "r", encoding="utf-8") as f:
        schema = f.read()

    conn.executescript(schema)

    conn.commit()
    conn.close()

    print("Database created successfully")


if __name__ == "__main__":
    main()


