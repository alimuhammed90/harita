
import discord
from discord.ext import commands

from config import TOKEN, PREFIX
from logic import DB_Map


intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(
    command_prefix=PREFIX,
    intents=intents
)

manager = DB_Map()


@bot.event
async def on_ready():
    manager.initialize()
    print(f"{bot.user} aktif!")


async def send_city_map(ctx, cities):
    if not cities:
        await ctx.send("Bu filtrelere uygun şehir bulunamadı.")
        return

    await ctx.send(
        f"**{len(cities)} şehir bulundu.** Harita hazırlanıyor..."
    )

    filename = manager.create_graph(cities)

    if filename:
        await ctx.send(
            file=discord.File(filename)
        )
    else:
        await ctx.send("Harita oluşturulamadı.")


@bot.command(name="harita")
async def harita(ctx):
    """Bütün şehirleri haritada gösterir."""
    cities = manager.get_cities()
    await send_city_map(ctx, cities)


@bot.command(name="ulke")
async def ulke(ctx, *, country: str):
    """Belirli bir ülkenin şehirlerini gösterir."""
    cities = manager.get_cities(country=country)
    await send_city_map(ctx, cities)


@bot.command(name="yogunluk")
async def yogunluk(ctx, min_density: float):
    """Belirlenen nüfus yoğunluğundaki şehirleri gösterir."""
    if min_density < 0:
        await ctx.send("Nüfus yoğunluğu negatif olamaz.")
        return

    cities = manager.get_cities(
        min_density=min_density
    )

    await send_city_map(ctx, cities)


@bot.command(name="filtre")
async def filtre(ctx, min_density: float, *, country: str):
    """
    Ülke ve nüfus yoğunluğunu birlikte filtreler.
    Örnek: !filtre 1000 Türkiye
    """
    if min_density < 0:
        await ctx.send("Nüfus yoğunluğu negatif olamaz.")
        return

    cities = manager.get_cities(
        country=country,
        min_density=min_density
    )

    await send_city_map(ctx, cities)


@bot.command(name="sehirler")
async def sehirler(ctx):
    """Veritabanındaki şehirleri listeler."""
    cities = manager.get_cities()

    if not cities:
        await ctx.send("Veritabanında şehir bulunamadı.")
        return

    lines = []

    for city in cities:
        lines.append(
            f'**{city["name"]}** - {city["country"]} '
            f'| Nüfus: {city["population"]:,} '
            f'| Yoğunluk: {city["density"]:.1f} kişi/km²'
        )

    message = "\n".join(lines)

    # Discord mesaj sınırını aşmamak için parçalara ayır.
    for start in range(0, len(message), 1800):
        await ctx.send(message[start:start + 1800])


@bot.command(name="yardim")
async def yardim(ctx):
    help_text = """
**Şehir Haritası Botu**

`!harita`
Bütün şehirleri haritada gösterir.

`!ulke Türkiye`
Sadece Türkiye'deki şehirleri gösterir.

`!yogunluk 1000`
Nüfus yoğunluğu en az 1000 kişi/km² olan şehirleri gösterir.

`!filtre 1000 Türkiye`
Türkiye'de nüfus yoğunluğu en az 1000 kişi/km² olan şehirleri gösterir.

`!sehirler`
Şehirleri ve nüfus yoğunluklarını listeler.

Haritada ayrıca güncel hava durumu ve şehirlerin yerel saatleri gösterilir.
"""
    await ctx.send(help_text)


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(
            "Komut için gerekli bir bilgi eksik. `!yardim` yazabilirsin."
        )
    elif isinstance(error, commands.BadArgument):
        await ctx.send(
            "Geçersiz bir değer girdin. `!yardim` yazabilirsin."
        )
    elif isinstance(error, commands.CommandNotFound):
        return
    else:
        print(f"Komut hatası: {error}")
        await ctx.send("Komut çalıştırılırken bir hata oluştu.")


bot.run(TOKEN)
