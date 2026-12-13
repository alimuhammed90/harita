
import os
import discord
from discord.ext import commands

from config import TOKEN, PREFIX
from logic import DB_Map, create_graph

manager = DB_Map("database.db")
manager.initialize()

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents)


@bot.event
async def on_ready():
    print(f"Bot başlatıldı: {bot.user}")


@bot.command()
async def start(ctx):
    await ctx.send(
        f"Merhaba {ctx.author.display_name}! Komutlar için !help_me yaz."
    )


@bot.command(name="help_me")
async def help_me(ctx):
    await ctx.send(
        """
**Harita Botu Komutları**

!start - Botu başlatır.
!help_me - Komutları gösterir.
!show_city Istanbul - Şehir haritasını gösterir.
!remember_city Istanbul - Şehri kaydeder.
!show_my_cities - Kayıtlı şehirleri gösterir.
!forget_city Istanbul - Şehri siler.
!marker red - İşaretçi rengini değiştirir.
!mapcolors lightgreen lightblue - Kara ve okyanus rengini değiştirir.
!mapstyle - Mevcut renkleri gösterir.
!add_city Istanbul 41.0082 28.9784 - Şehir ekler (Yönetici).
"""
    )


async def send_map(ctx, cities, filename):
    if not cities:
        await ctx.send("Gösterilecek şehir bulunamadı.")
        return

    prefs = manager.get_preferences(ctx.author.id)

    try:
        create_graph(
            filename,
            cities,
            marker_color=prefs["marker_color"],
            land_color=prefs["land_color"],
            ocean_color=prefs["ocean_color"]
        )

        await ctx.send(file=discord.File(filename))

    except Exception as exc:
        await ctx.send(
            f"Harita oluşturma hatası: {type(exc).__name__}: {exc}"
        )

    finally:
        if os.path.exists(filename):
            os.remove(filename)


@bot.command()
async def show_city(ctx, *, city_name=""):
    if not city_name.strip():
        await ctx.send("Örnek: !show_city Istanbul")
        return

    if not manager.city_exists(city_name):
        await ctx.send("Bu şehir veritabanında bulunamadı.")
        return

    await send_map(
        ctx,
        [city_name],
        f"city_{ctx.author.id}.png"
    )


@bot.command()
async def remember_city(ctx, *, city_name=""):
    if not city_name.strip():
        await ctx.send("Örnek: !remember_city Istanbul")
        return

    if manager.add_city(ctx.author.id, city_name):
        await ctx.send(f"📍 {city_name} başarıyla kaydedildi!")
    else:
        await ctx.send("Şehir bulunamadı.")


@bot.command()
async def show_my_cities(ctx):
    cities = manager.select_cities(ctx.author.id)

    await send_map(
        ctx,
        cities,
        f"cities_{ctx.author.id}.png"
    )


@bot.command()
async def forget_city(ctx, *, city_name=""):
    if manager.remove_city(ctx.author.id, city_name):
        await ctx.send(f"🗑️ {city_name} listenizden kaldırıldı.")
    else:
        await ctx.send("Bu şehir kayıtlı değil.")


@bot.command()
async def marker(ctx, color=""):
    if not color:
        await ctx.send("Örnek: !marker purple")
        return

    if manager.set_preference(
        ctx.author.id,
        "marker_color",
        color
    ):
        await ctx.send(f"İşaretçi renginiz {color} oldu.")
    else:
        await ctx.send("Geçersiz renk!")


@bot.command()
async def mapcolors(ctx, land_color="", ocean_color=""):
    if not land_color or not ocean_color:
        await ctx.send("Örnek: !mapcolors beige lightblue")
        return

    if manager.set_map_colors(
        ctx.author.id,
        land_color,
        ocean_color
    ):
        await ctx.send(
            f"Kara: {land_color}\nOkyanus: {ocean_color}"
        )
    else:
        await ctx.send("Geçersiz renk girdiniz.")


@bot.command()
async def mapstyle(ctx):
    prefs = manager.get_preferences(ctx.author.id)

    await ctx.send(
        f"📍 İşaretçi: {prefs['marker_color']}\n"
        f"🌿 Kara: {prefs['land_color']}\n"
        f"🌊 Okyanus: {prefs['ocean_color']}"
    )


@bot.command()
@commands.has_permissions(administrator=True)
async def add_city(ctx, city_name="", lat: float = None, lng: float = None):
    if not city_name or lat is None or lng is None:
        await ctx.send(
            "Örnek: !add_city Istanbul 41.0082 28.9784"
        )
        return

    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        await ctx.send("Geçersiz koordinatlar.")
        return

    manager.insert_city(city_name, lat, lng)

    await ctx.send(f"✅ {city_name} eklendi!")


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("Bu komut için yönetici olmalısınız.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("Komut parametrelerini kontrol edin.")
    elif isinstance(error, commands.CommandNotFound):
        return
    else:
        await ctx.send(f"Hata: {type(error).__name__}")


if __name__ == "__main__":
    bot.run(TOKEN)
