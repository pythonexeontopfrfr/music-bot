import discord
from discord.ext import commands
import yt_dlp

import os
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

voice_clients = {}
queues = {}

FFMPEG_OPTIONS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn"
}

YDL_OPTIONS = {
    "format": "bestaudio",
    "noplaylist": True
}

# ---------------- JOIN ----------------
@bot.command()
async def join(ctx):
    if ctx.author.voice is None:
        await ctx.send("❌ Join a voice channel first")
        return

    guild_id = ctx.guild.id

    if guild_id in voice_clients:
        await ctx.send("🎧 Already in voice")
        return

    channel = ctx.author.voice.channel
    vc = await channel.connect()

    voice_clients[guild_id] = vc
    queues[guild_id] = []

    await ctx.send("✅ Joined voice channel")


# ---------------- LEAVE ----------------
@bot.command()
async def leave(ctx):
    vc = voice_clients.get(ctx.guild.id)

    if vc:
        await vc.disconnect()

    voice_clients.pop(ctx.guild.id, None)
    queues.pop(ctx.guild.id, None)

    await ctx.send("👋 Left voice channel")


# ---------------- PLAY ----------------
@bot.command()
async def play(ctx, *, query):
    guild_id = ctx.guild.id

    vc = voice_clients.get(guild_id)

    # AUTO JOIN SAFELY
    if vc is None:
        await join(ctx)
        vc = voice_clients.get(guild_id)

    if vc is None:
        await ctx.send("❌ Failed to connect to voice")
        return

    if guild_id not in queues:
        queues[guild_id] = []

    # YouTube search support
    if not query.startswith("http"):
        query = f"ytsearch:{query}"

    queues[guild_id].append(query)

    await ctx.send("🎶 Added to queue")

    if not vc.is_playing():
        await play_next(ctx)


# ---------------- PLAY NEXT ----------------
async def play_next(ctx):
    guild_id = ctx.guild.id
    vc = voice_clients.get(guild_id)

    if vc is None:
        return

    if len(queues.get(guild_id, [])) == 0:
        return

    query = queues[guild_id].pop(0)

    with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
        info = ydl.extract_info(query, download=False)

        if "entries" in info:
            info = info["entries"][0]

        url = info["url"]
        title = info.get("title", "Unknown")

    def after_play(error):
        bot.loop.create_task(play_next(ctx))

    vc.play(
        discord.FFmpegPCMAudio(url, **FFMPEG_OPTIONS),
        after=after_play
    )

    await ctx.send(f"🎵 Now playing: **{title}**")


# ---------------- CONTROLS ----------------
@bot.command()
async def skip(ctx):
    vc = voice_clients.get(ctx.guild.id)

    if vc and vc.is_playing():
        vc.stop()
        await ctx.send("⏭ Skipped")


@bot.command()
async def pause(ctx):
    vc = voice_clients.get(ctx.guild.id)

    if vc and vc.is_playing():
        vc.pause()
        await ctx.send("⏸ Paused")


@bot.command()
async def resume(ctx):
    vc = voice_clients.get(ctx.guild.id)

    if vc:
        vc.resume()
        await ctx.send("▶ Resumed")


@bot.command()
async def queue(ctx):
    q = queues.get(ctx.guild.id, [])

    if not q:
        await ctx.send("Queue empty")
    else:
        await ctx.send("\n".join(q[:10]))


# ---------------- READY ----------------
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


bot.run(TOKEN)