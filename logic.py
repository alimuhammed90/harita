
import sqlite3
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from matplotlib.colors import is_color_like


class DB_Map:

    def __init__(self, database):
        self.database = database

    def connect(self):
        return sqlite3.connect(self.database)

    def initialize(self):
        with self.connect() as conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS cities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    city TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    lat REAL NOT NULL,
                    lng REAL NOT NULL
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS users_cities (
                    user_id INTEGER NOT NULL,
                    city_id INTEGER NOT NULL,
                    UNIQUE(user_id, city_id),
                    FOREIGN KEY(city_id) REFERENCES cities(id)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS map_preferences (
                    user_id INTEGER PRIMARY KEY,
                    marker_color TEXT DEFAULT 'red',
                    land_color TEXT DEFAULT 'lightgreen',
                    ocean_color TEXT DEFAULT 'lightblue'
                )
            """)

            sample_cities = [
                ("Istanbul", 41.0082, 28.9784),
                ("Ankara", 39.9334, 32.8597),
                ("Izmir", 38.4237, 27.1428),
                ("Antalya", 36.8969, 30.7133),
                ("Bursa", 40.1885, 29.0610),
                ("Adana", 37.0000, 35.3213),
                ("London", 51.5072, -0.1276),
                ("Paris", 48.8566, 2.3522),
                ("Tokyo", 35.6762, 139.6503),
                ("New York", 40.7128, -74.0060)
            ]

            conn.executemany(
                """
                INSERT OR IGNORE INTO cities(city, lat, lng)
                VALUES (?, ?, ?)
                """,
                sample_cities
            )

    def city_exists(self, city_name):
        with self.connect() as conn:
            result = conn.execute(
                "SELECT 1 FROM cities WHERE city = ? COLLATE NOCASE",
                (city_name.strip(),)
            ).fetchone()

            return result is not None

    def insert_city(self, city_name, lat, lng):
        with self.connect() as conn:
            conn.execute("""
                INSERT INTO cities(city, lat, lng)
                VALUES (?, ?, ?)
                ON CONFLICT(city)
                DO UPDATE SET lat=excluded.lat, lng=excluded.lng
            """, (city_name.strip(), lat, lng))

    def add_city(self, user_id, city_name):
        with self.connect() as conn:
            result = conn.execute(
                "SELECT id FROM cities WHERE city = ? COLLATE NOCASE",
                (city_name.strip(),)
            ).fetchone()

            if not result:
                return False

            conn.execute(
                """
                INSERT OR IGNORE INTO users_cities(user_id, city_id)
                VALUES (?, ?)
                """,
                (user_id, result[0])
            )

            return True

    def remove_city(self, user_id, city_name):
        with self.connect() as conn:
            cursor = conn.execute("""
                DELETE FROM users_cities
                WHERE user_id = ?
                AND city_id = (
                    SELECT id FROM cities
                    WHERE city = ? COLLATE NOCASE
                )
            """, (user_id, city_name.strip()))

            return cursor.rowcount > 0

    def select_cities(self, user_id):
        with self.connect() as conn:
            rows = conn.execute("""
                SELECT cities.city
                FROM users_cities
                JOIN cities ON users_cities.city_id = cities.id
                WHERE users_cities.user_id = ?
                ORDER BY cities.city
            """, (user_id,)).fetchall()

            return [row[0] for row in rows]

    def get_coordinates(self, city_name):
        with self.connect() as conn:
            return conn.execute(
                """
                SELECT lat, lng FROM cities
                WHERE city = ? COLLATE NOCASE
                """,
                (city_name.strip(),)
            ).fetchone()

    def get_preferences(self, user_id):
        with self.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO map_preferences(user_id) VALUES (?)",
                (user_id,)
            )

            row = conn.execute("""
                SELECT marker_color, land_color, ocean_color
                FROM map_preferences
                WHERE user_id = ?
            """, (user_id,)).fetchone()

            return {
                "marker_color": row[0],
                "land_color": row[1],
                "ocean_color": row[2]
            }

    def set_preference(self, user_id, key, color):
        allowed = {
            "marker_color",
            "land_color",
            "ocean_color"
        }

        if key not in allowed or not is_color_like(color):
            return False

        with self.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO map_preferences(user_id) VALUES (?)",
                (user_id,)
            )

            conn.execute(
                f"UPDATE map_preferences SET {key} = ? WHERE user_id = ?",
                (color, user_id)
            )

        return True

    def set_map_colors(self, user_id, land_color, ocean_color):
        if not is_color_like(land_color):
            return False

        if not is_color_like(ocean_color):
            return False

        with self.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO map_preferences(user_id) VALUES (?)",
                (user_id,)
            )

            conn.execute("""
                UPDATE map_preferences
                SET land_color = ?, ocean_color = ?
                WHERE user_id = ?
            """, (land_color, ocean_color, user_id))

        return True


# Dağ sıralarının yaklaşık konumları
MOUNTAIN_RANGES = [
    ("Rocky Mountains", -110, 43),
    ("Andes", -70, -20),
    ("Alps", 10, 46),
    ("Himalayas", 85, 28),
    ("Atlas Mountains", 0, 32),
    ("Taurus Mountains", 33, 37)
]


def create_graph(
    path,
    cities,
    marker_color="red",
    land_color="lightgreen",
    ocean_color="lightblue"
):

    if not is_color_like(marker_color):
        raise ValueError("Geçersiz işaretçi rengi.")

    if not is_color_like(land_color):
        raise ValueError("Geçersiz kara rengi.")

    if not is_color_like(ocean_color):
        raise ValueError("Geçersiz okyanus rengi.")

    fig = plt.figure(figsize=(14, 8))

    ax = plt.axes(
        projection=ccrs.PlateCarree()
    )

    ax.set_global()
    ax.set_facecolor(ocean_color)

    # Kara ve okyanuslar
    ax.add_feature(
        cfeature.OCEAN,
        facecolor=ocean_color,
        zorder=0
    )

    ax.add_feature(
        cfeature.LAND,
        facecolor=land_color,
        zorder=1
    )

    # Ülke sınırları
    ax.add_feature(
        cfeature.BORDERS,
        linestyle=":",
        edgecolor="gray",
        linewidth=0.5
    )

    # Kıyılar
    ax.add_feature(
        cfeature.COASTLINE,
        linewidth=0.7
    )

    # Nehirler
    ax.add_feature(
        cfeature.RIVERS,
        edgecolor="royalblue",
        linewidth=0.8
    )

    # Göller
    ax.add_feature(
        cfeature.LAKES,
        facecolor=ocean_color,
        edgecolor="royalblue"
    )

    # Dağ işaretçileri
    for name, lng, lat in MOUNTAIN_RANGES:

        ax.scatter(
            lng,
            lat,
            marker="^",
            s=35,
            color="saddlebrown",
            edgecolors="black",
            transform=ccrs.PlateCarree(),
            zorder=4
        )

        ax.text(
            lng + 3,
            lat + 2,
            name,
            fontsize=6,
            color="saddlebrown",
            transform=ccrs.PlateCarree()
        )

    # Şehirler
    db = DB_Map("database.db")

    for city in cities:

        coordinates = db.get_coordinates(city)

        if coordinates:
            lat, lng = coordinates

            ax.scatter(
                lng,
                lat,
                color=marker_color,
                marker="o",
                s=55,
                edgecolors="white",
                transform=ccrs.PlateCarree(),
                zorder=5
            )

            ax.text(
                lng + 2,
                lat + 1.5,
                city,
                fontsize=8,
                color="black",
                transform=ccrs.PlateCarree(),
                zorder=5
            )

    ax.set_title(
        "Kaydedilen Şehirler ve Coğrafi Özellikler",
        fontsize=14
    )

    plt.savefig(
        path,
        dpi=160,
        bbox_inches="tight"
    )

    plt.close(fig)
