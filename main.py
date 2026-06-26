import discord
from discord.ext import commands
import os
from dotenv import load_dotenv

# 1. Load your secret tokens from the .env file
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

# 2. Configure Bot Intents (CRITICAL for your verification cog!)
intents = discord.Intents.default()
intents.message_content = True  # Allows bot to read message content
intents.members = True          # CRITICAL: Triggers on_member_join for auto-roles

# 3. Initialize the Bot
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

# 4. Define the Cogs to load (Make sure the names match your files exactly)
INITIAL_EXTENSIONS = [
    "cogs.verification",
    "cogs.blocs",
    "cogs.controls"
]

@bot.event
async def setup_hook():
    """This runs once when the bot starts to load all your cogs."""
    print("🔄 Loading Cogs...")
    for ext in INITIAL_EXTENSIONS:
        try:
            await bot.load_extension(ext)
            print(f"✅ Loaded: {ext}")
        except Exception as e:
            print(f"❌ Failed to load {ext}: {e}")
            import traceback
            traceback.print_exc()
            
    print("🚀 All systems operational! Synchronizing slash commands if any...")

@bot.event
async def on_ready():
    """Fires when the bot successfully connects to Discord."""
    print(f"\n=================================")
    print(f"🤖 LOGGED IN AS: {bot.user.name} (ID: {bot.user.id})")
    print(f"🌍 SERVER COUNT: {len(bot.guilds)}")
    print(f"=================================\n")
    
    # Optional: Set a cool custom status for the bot
    activity = discord.Activity(type=discord.ActivityType.watching, name="over the Secretariat")
    await bot.change_presence(status=discord.Status.online, activity=activity)

# 5. Run the Bot
if __name__ == "__main__":
    if not TOKEN:
        print("🚨 ERROR: DISCORD_TOKEN not found! Check your .env file.")
    else:
        bot.run(TOKEN)