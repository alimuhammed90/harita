
import sqlite3
import requests
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature

from datetime import datetime
from zoneinfo import ZoneInfo
from timezonefinder import TimezoneFinder


DATABASE = "database.db"

# Örnek şehirler: nüfus ve yüzölçümü yaklaşık değerlerdir.
SAMPLE_CITIES = [
    ("İstanbul", "Türkiye", 15600000, 5461, 41.0082, 28.9784),
    ("Ankara", "Türkiye", 5800000, 25632, 39.9334, 32.8597),
    ("İzmir", "Türkiye", 4500000, 11891, 38.4237, 27.1428),
    ("Londra", "Birleşik Krallık", 8900000, 1572, 51.5072, -0.1276),
    ("Paris", "Fransa", 2100000, 105, 48.8566, 2.3522),
    ("Berlin", "Almanya", 3700000, 891, 52.5200, 13.4050),
    ("Tokyo", "Japonya", 14000000, 2194, 35.6762, 139.6503),
    ("New York", "ABD", 8800000, 783, 40.7128, -74.0060),
    ("Roma", "İtalya", 2800000, 1285, 41.9028, 12.4964),
    ("Madrid", "İspanya", 3300000, 604, 40.4168, -3.7038),
]


class DB_Map:
    def __init__(self, database=DATABASE):
        self.database = database
        self.timezone_finder = TimezoneFinder()

    def connect(self):
        return sqlite3.connect(self.database)

    def initialize(self):
        with self.connect() as connection:
            cursor = connection.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS cities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    country TEXT NOT NULL,
                    population INTEGER NOT NULL,
                    area REAL NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users_cities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    city_id INTEGER NOT NULL,
                    FOREIGN KEY(city_id) REFERENCES cities(id)
                )
            """)

            cursor.execute("""
                SELECT COUNT(*) FROM cities
            """)

            if cursor.fetchone()[0] == 0:
                cursor.executemany("""
                    INSERT INTO cities
                    (name, country, population, area, latitude, longitude)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, SAMPLE_CITIES)

            connection.commit()

    def get_cities(self, country=None, min_density=None):
        query = """
            SELECT id, name, country, population, area,
                   latitude, longitude
            FROM cities
            WHERE 1=1
        """
        parameters = []

        if country:
            query += " AND LOWER(country) LIKE LOWER(?)"
            parameters.append(f"%{country}%")

        if min_density is not None:
            query += " AND (CAST(population AS REAL) / area) >= ?"
            parameters.append(min_density)

        query += " ORDER BY population DESC"

        with self.connect() as connection:
            cursor = connection.cursor()
            cursor.execute(query, parameters)
            rows = cursor.fetchall()

        return [
            {
                "id": row[0],
                "name": row[1],
                "country": row[2],
                "population": row[3],
                "area": row[4],
                "latitude": row[5],
                "longitude": row[6],
                "density": row[3] / row[4] if row[4] else 0
            }
            for row in rows
        ]

    def get_weather(self, latitude, longitude):
        url = "https://api.open-meteo.com/v1/forecast"

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "precipitation,"
                "weather_code,"
                "wind_speed_10m"
            ),
            "timezone": "auto"
        }

        try:
            response = requests.get(
                url,
                params=params,
                timeout=10
            )
            response.raise_for_status()

            data = response.json()
            current = data.get("current", {})

            return {
                "temperature": current.get("temperature_2m"),
                "humidity": current.get("relative_humidity_2m"),
                "precipitation": current.get("precipitation"),
                "weather_code": current.get("weather_code"),
                "wind": current.get("wind_speed_10m")
            }

        except (requests.RequestException, ValueError):
            return None

    def get_local_time(self, latitude, longitude):
        try:
            timezone_name = self.timezone_finder.timezone_at(
                lng=longitude,
                lat=latitude
            )

            if not timezone_name:
                return "Saat dilimi bulunamadı"

            local_time = datetime.now(ZoneInfo(timezone_name))
            return local_time.strftime("%H:%M")

        except Exception:
            return "Saat alınamadı"

    def weather_description(self, code):
        descriptions = {
            0: "Açık",
            1: "Az bulutlu",
            2: "Parçalı bulutlu",
            3: "Kapalı",
            45: "Sisli",
            48: "Yoğun sis",
            51: "Hafif çisenti",
            53: "Çisenti",
            55: "Yoğun çisenti",
            61: "Hafif yağmur",
            63: "Yağmur",
            65: "Kuvvetli yağmur",
            71: "Hafif kar",
            73: "Kar",
            75: "Yoğun kar",
            80: "Sağanak",
            81: "Kuvvetli sağanak",
            82: "Çok kuvvetli sağanak",
            95: "Gök gürültülü fırtına",
            96: "Dolu ihtimalli fırtına",
            99: "Kuvvetli dolulu fırtına"
        }

        return descriptions.get(code, "Bilinmeyen hava durumu")

    def create_graph(self, cities, filename="city_map.png"):
        if not cities:
            return None

        fig = plt.figure(figsize=(16, 10))
        ax = plt.axes(projection=ccrs.PlateCarree())

        longitudes = [city["longitude"] for city in cities]
        latitudes = [city["latitude"] for city in cities]

        min_lon = min(longitudes)
        max_lon = max(longitudes)
        min_lat = min(latitudes)
        max_lat = max(latitudes)

        lon_padding = max(10, (max_lon - min_lon) * 0.2)
        lat_padding = max(8, (max_lat - min_lat) * 0.2)

        ax.set_extent([
            max(-180, min_lon - lon_padding),
            min(180, max_lon + lon_padding),
            max(-85, min_lat - lat_padding),
            min(85, max_lat + lat_padding)
        ])

        ax.add_feature(
            cfeature.OCEAN,
            facecolor="#a9d6e5"
        )
        ax.add_feature(
            cfeature.LAND,
            facecolor="#d8e6c3"
        )
        ax.add_feature(
            cfeature.COASTLINE,
            linewidth=0.7
        )
        ax.add_feature(
            cfeature.BORDERS,
            linestyle=":",
            linewidth=0.6
        )
        ax.add_feature(
            cfeature.RIVERS,
            edgecolor="#4a90c2",
            linewidth=0.5
        )
        ax.add_feature(
            cfeature.LAKES,
            facecolor="#a9d6e5",
            edgecolor="#4a90c2"
        )

        ax.gridlines(
            draw_labels=True,
            linewidth=0.3,
            alpha=0.5,
            linestyle="--"
        )

        for city in cities:
            x = city["longitude"]
            y = city["latitude"]

            weather = self.get_weather(y, x)
            local_time = self.get_local_time(y, x)

            ax.scatter(
                x,
                y,
                color="red",
                s=55,
                edgecolors="black",
                linewidths=0.5,
                transform=ccrs.PlateCarree(),
                zorder=5
            )

            if weather and weather["temperature"] is not None:
                weather_text = (
                    f'{weather["temperature"]}°C, '
                    f'{self.weather_description(weather["weather_code"])}'
                )
            else:
                weather_text = "Hava bilgisi yok"

            label = (
                f'{city["name"]}\n'
                f'{city["country"]}\n'
                f'Saat: {local_time}\n'
                f'{weather_text}'
            )

            ax.text(
                x + 0.3,
                y + 0.3,
                label,
                fontsize=7,
                transform=ccrs.PlateCarree(),
                zorder=6,
                bbox={
                    "facecolor": "white",
                    "alpha": 0.8,
                    "edgecolor": "gray",
                    "boxstyle": "round,pad=0.3"
                }
            )

        plt.title(
            "Şehir Haritası - Hava Durumu ve Yerel Saat",
            fontsize=15
        )

        plt.savefig(
            filename,
            dpi=180,
            bbox_inches="tight"
        )

        plt.close(fig)
        return filename
