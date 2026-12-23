import csv
import sqlite3
from pathlib import Path

CSV_PATH = Path("bins.csv")
DB_PATH = Path("bin_database.db")
BATCH_SIZE = 5000


def main() -> None:
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Файл не найден: {CSV_PATH.resolve()}")

    size_mb = CSV_PATH.stat().st_size / 1024 / 1024
    print(f"📂 Читаю {CSV_PATH} ({size_mb:.1f} МБ)")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # 1. Таблица
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bins (
            bin          TEXT PRIMARY KEY,
            brand        TEXT,
            type         TEXT,
            category     TEXT,
            issuer       TEXT,
            issuer_phone TEXT,
            issuer_url   TEXT,
            alpha_2      TEXT,
            alpha_3      TEXT,
            country      TEXT,
            source       TEXT,
            seen         TEXT
        )
    """)

    # 2. Индексы для быстрого поиска
    cur.execute("CREATE INDEX IF NOT EXISTS idx_bins_brand   ON bins (brand)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_bins_country ON bins (country)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_bins_issuer  ON bins (issuer)")
    conn.commit()
    print("✅ Таблица и индексы готовы")

    # 3. Импорт
    insert_sql = """
        INSERT OR REPLACE INTO bins
            (bin, brand, type, category, issuer, issuer_phone,
             issuer_url, alpha_2, alpha_3, country, source, seen)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    total = 0
    batch = []

    with CSV_PATH.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)

        expected = {
            "bin", "brand", "type", "category", "issuer",
            "issuer_phone", "issuer_url", "alpha_2", "alpha_3",
            "country", "source", "seen",
        }
        if not expected.issubset(set(reader.fieldnames or [])):
            raise ValueError(f"Неожиданные столбцы: {reader.fieldnames}")

        for row in reader:
            batch.append((
                row["bin"].strip(),
                row["brand"].strip() or None,
                row["type"].strip() or None,
                row["category"].strip() or None,
                row["issuer"].strip() or None,
                row["issuer_phone"].strip() or None,
                row["issuer_url"].strip() or None,
                row["alpha_2"].strip() or None,
                row["alpha_3"].strip() or None,
                row["country"].strip() or None,
                row["source"].strip() or None,
                row["seen"].strip() or None,
            ))

            if len(batch) >= BATCH_SIZE:
                cur.executemany(insert_sql, batch)
                conn.commit()
                total += len(batch)
                print(f"   ... {total:,} строк")
                batch.clear()

        if batch:
            cur.executemany(insert_sql, batch)
            conn.commit()
            total += len(batch)

    # 4. Финальная проверка
    cur.execute("SELECT COUNT(*) FROM bins")
    count = cur.fetchone()[0]

    print(f"\n✅ Готово!")
    print(f"   Импортировано за сессию: {total:,}")
    print(f"   Всего в базе:            {count:,}")
    print(f"   Файл БД:                 {DB_PATH.resolve()}")
    print(f"   Размер БД:               {DB_PATH.stat().st_size / 1024 / 1024:.1f} МБ")

    conn.close()


if __name__ == "__main__":
    main()