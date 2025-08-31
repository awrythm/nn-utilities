import discord
from discord import app_commands, ActivityType, Status # Import ActivityType and Status directly from discord
from discord.ext import commands
import re
import asyncio
from collections import defaultdict, deque
import os # For checking if cog files exist and for accessing environment variables
from typing import Optional
import aiohttp

intents = discord.Intents.default()
intents.message_content = True # Required to read the content of messages
intents.members = True         # Required for some moderation actions or member tracking
intents.guilds = True          # Required for guild-related events and fetching guild info
intents.presences = True       # Required for changing bot's presence/status
intents.integrations = True    # Needed for audit log access for channel/role deletion protection

bot = commands.Bot(command_prefix="!", intents=intents)

SPAM_THRESHOLD = 5 # If a user sends 5 or more messages...
SPAM_TIME_WINDOW = 5 # ...within a 5-second period, it's considered spam.

INVITE_REGEX = r"(discord\.gg/|discordapp\.com/invite/|dsc\.gg/|discord\.com/invite/|dis\.gd/|invite\.gg/|discord\.me/|discord\.io/|discord\.li/|discord\.st/|discord\.ws/|discord\.sh/|discord\.wtf/|discord\.xyz/|discord\.club/|discord\.link/|discord\.pub/|discord\.chat/|discord\.site/)([a-zA-Z0-9]+)"

NSFW_KEYWORDS = ["porn", "sex", "nude", "hentai", "xxx", "erotic", "nsfw", "gore", "explicit",
                 "cum", "ass", "tits", "boobs", "dick", "pussy", "fuck", "shit", "bitch",
                 "anal", "creampie", "gangbang", "orgasm", "threesome", "blowjob", "handjob",
                 "masturbate", "orgies", "incest", "pedo", "child porn", "rape", "molest",
                 "fetish", "kinky", "slut", "whore", "cunt", "faggot", "tranny", "shemale", "trap",
                 "bondage", "domination", "submissive", "sadism", "masochism", "bdsm", "watersports",
                 "scat", "bestiality", "lolicon", "shotacon", "guro", "snuff", "dark web", "deep web",
                 "child abuse", "sexual abuse", "non-consensual", "underage", "zoophilia", "necrophilia",
                 "self-harm", "suicide", "drug abuse", "meth", "cocaine", "heroin", "opioid",
                 "crystal meth", "crack", "LSD", "ecstasy", "ketamine", "fentanyl", "cannibalism",
                 "torture", "mutilation", "dismemberment", "bloody", "violent", "graphic", "disturbing",
                 "genitals", "vagina", "penis", "testicles", "ejaculate", "sperm", "urine", "feces",
                 "vomit", "puke", "guts", "intestines", "decapitation", "dismember", "gruesome",
                 "sexual assault", "sexual harassment", "exploitation", "human trafficking", "prostitution",
                 "slavery", "hate crime", "terrorism", "extremism", "cult", "bomb", "weapon", "gun",
                 "knife", "explosive", "assassination", "massacre", "genocide", "war crime"]

SPAM_KEYWORDS = ["buy now", "free money", "click here", "link in bio", "giveaway", "nitro", "scam",
                 "crypto", "investment", "earn money", "limited offer", "discount code",
                 "urgent", "prize", "winner", "congratulations", "claim now", "verify account",
                 "bitcoin", "ethereum", "blockchain", "wallet", "airdrop", "whitelist", "mint",
                 "NFT", "exclusive offer", "guaranteed", "risk-free", "financial freedom",
                 "get rich quick", "private message", "DM me", "join us", "subscribe",
                 "discount", "promo code", "voucher", "deal", "cashback", "refund", "tax",
                 "loan", "credit", "debt", "mortgage", "insurance", "bank", "account", "password",
                 "security alert", "phishing", "malware", "virus", "exploit", "hack", "data breach",
                 "free trial", "bonus", "cash app", "paypal", "venmo", "gift card", "survey",
                 "clickbait", "viral", "trending", "shocking", "revealed", "secret", "confidential",
                 "unsubscribe", "notification", "update your info", "suspicious activity", "suspension",
                 "termination", "account locked", "fraud alert", "identity theft", "cyber attack",
                 "online casino", "gambling", "betting", "poker", "roulette", "blackjack", "slots",
                 "forex", "stock market", "trading", "binary options", "pyramid scheme", "MLM",
                 "work from home", "make passive income", "easy money", "no experience needed",
                 "get started today", "limited time offer", "act now", "don't miss out", "guaranteed results",
                 "satisfaction guaranteed", "money back guarantee", "customer support", "24/7 support",
                 "official website", "trusted source", "legit", "real", "authentic", "verified", "safe",
                 "secure", "privacy policy", "terms of service", "cookie policy", "GDPR", "compliance"]

N_WORD_KEYWORDS = ["nigger", "nigga", "negro", "niqqa", "niggah", "niggar", "niga", "neega", "nigg",
                   "n!gger", "n!gga", "n-word", "n word", "n1gga", "n1gger", "niglet", "niglette",
                   "nigglet", "chink", "gook", "kike", "spic", "wetback", "paki", "sand nigger",
                   "coon", "darkie", "jigaboo", "sambo", "slope", "zipperhead", "gringo", "honky",
                   "cracker", "white trash", "redneck", "hillbilly", "beaner", "cholo", "dago",
                   "gypsy", "jap", "jew", "kyke", "mick", "raghead", "towelhead", "wop", "yid",
                   "fag", "dyke", "queer", "retard", "cripple", "mongoloid", "spaz", "lunatic",
                   "psycho", "freak", "imbecile", "moron", "idiot", "cretin", "degenerate",
                   "autist", "schizo", "bipolar", "depressed", "anorexic", "bulimic", "addict",
                   "alcoholic", "junkie", "crackhead", "druggie", "pedophile", "rapist", "murderer",
                   "terrorist", "bomber", "extremist", "racist", "sexist", "homophobe", "transphobe",
                   "xenophobe", "antisemite", "islamophobe", "bigot", "supremacist", "fascist", "nazi"]

# --- Kick Settings for Keyword-based Offenses ---
KEYWORD_STRIKE_THRESHOLD = 5 # Number of keyword-flagged messages before kick

# --- Command Specific Settings ---
# 6. Appeal URL for /appeal command
APPEAL_URL = "https://forms.gle/uVLwuxPmbRDzYrpP7"

ADMIN_USER_IDS = [
    1360269455359475862,
    # Add more admin user IDs here
]

# --- Internal Data Storage ---
# This dictionary stores message timestamps for each user in each guild for spam detection (flooding).
# Structure: {guild_id: {user_id: deque(timestamps)}}
message_history = defaultdict(lambda: defaultdict(deque))

# This dictionary stores keyword strike counts for each user in each guild.
# Structure: {guild_id: {user_id: int}}
keyword_strikes = defaultdict(lambda: defaultdict(int))


# --- Custom Check for Admin Commands ---
def is_admin(interaction: discord.Interaction) -> bool:
    """Checks if the user interacting with the command is in the ADMIN_USER_IDS list."""
    return interaction.user.id in ADMIN_USER_IDS


# --- Bot Events ---

@bot.event
async def on_ready():
    """
    This event fires when the bot successfully connects to Discord.
    It loads cogs, registers persistent views, syncs slash commands,
    and prints bot readiness and anti-raid activation messages.
    """
    print(f"✅ Bot ready as {bot.user}")
    print(f"🔗 Invite URL: https://discord.com/oauth2/authorize?client_id={bot.user.id}&permissions=8&scope=bot%20applications.commands")
    print("-" * 30)

    # Load cogs
    await load_cogs()

    # Sync slash commands
    try:
        synced = await bot.tree.sync()
        print(f"✅ Synced {len(synced)} commands")
    except Exception as e:
        print(f"❌ Error syncing commands: {e}")

    print("-" * 30)
    print("Auto-security features are active!")
    if not ADMIN_USER_IDS:
        print("WARNING: ADMIN_USER_IDS is empty. Admin-only commands will not be restricted.")
    print("-" * 30)

async def load_cogs():
    """
    Load all cogs from the 'cogs' directory.
    This function attempts to load all Python files in a 'cogs' subdirectory
    as bot extensions (cogs).
    """
    cogs_dir = './cogs'
    if os.path.exists(cogs_dir) and os.path.isdir(cogs_dir):
        for filename in os.listdir(cogs_dir):
            if filename.endswith('.py'):
                try:
                    await bot.load_extension(f'cogs.{filename[:-3]}')
                    print(f"Loaded cog: {filename[:-3]}")
                except Exception as e:
                    print(f"Failed to load cog {filename[:-3]}: {e}")
    else:
        print(f"No 'cogs' directory found at {cogs_dir}. Skipping cog loading.")


@bot.event
async def on_message(message):
    """
    This event fires every time a message is sent in a channel the bot can see.
    It contains the core logic for anti-spam and security.
    """
    # 1. Ignore messages from the bot itself to prevent infinite loops.
    if message.author.bot:
        return

    # 2. Ignore Direct Messages (DMs). This bot is designed for server channels.
    if message.guild is None:
        return

    # Convert the message content to lowercase for case-insensitive keyword matching.
    content_lower = message.content.lower()
    user_id = message.author.id
    guild_id = message.guild.id
    current_time = message.created_at.timestamp()

    # Helper function to handle keyword violations
    async def handle_keyword_violation(violation_type: str):
        keyword_strikes[guild_id][user_id] += 1
        print(f"Keyword strike for {message.author} ({user_id}) in #{message.channel.name} ({message.channel.id}). Strikes: {keyword_strikes[guild_id][user_id]}")

        try:
            await message.delete()
            print(f"Deleted {violation_type} content from {message.author} ({user_id}) in #{message.channel.name} ({message.channel.id})")
        except discord.Forbidden:
            print(f"ERROR: Bot lacks 'Manage Messages' permission to delete {violation_type} content in #{message.channel.name}.")
            await message.channel.send(
                f"{message.author.mention}, I cannot delete {violation_type} content, but please do not send it.",
                delete_after=10
            )
        except discord.HTTPException as e:
            print(f"ERROR: Failed to delete {violation_type} message from {message.author}: {e}")
            await message.channel.send(
                f"{message.author.mention}, I tried to delete your message but failed. Please do not send {violation_type} content.",
                delete_after=10
            )

        # Check if the user has accumulated enough strikes for a kick
        if keyword_strikes[guild_id][user_id] > KEYWORD_STRIKE_THRESHOLD:
            kick_reason = f"Repeated {violation_type} content detected. You have sent more than {KEYWORD_STRIKE_THRESHOLD} messages containing blacklisted words."
            try:
                # Attempt to DM the user before kicking
                try:
                    await message.author.send(
                        f"You have been kicked from **{message.guild.name}** for repeated violations of server rules.\n"
                        f"Reason: {kick_reason}\n"
                        f"If you believe this was a mistake, you can appeal here: {APPEAL_URL}"
                    )
                    print(f"DM sent to {message.author} ({user_id}) about kick.")
                except discord.Forbidden:
                    print(f"ERROR: Could not DM {message.author} ({user_id}) about kick (user has DMs disabled or bot blocked).")
                except Exception as e:
                    print(f"ERROR: Failed to send DM to {message.author} ({user_id}): {e}")

                # Kick the user
                await message.author.kick(reason=kick_reason)
                await message.channel.send(
                    f"🚨 **SECURITY ALERT!** 🚨\n"
                    f"**{message.author.mention}** has been kicked from the server due to repeated violations of {violation_type} rules.",
                    delete_after=20
                )
                print(f"Kicked {message.author} ({user_id}) due to repeated {violation_type} violations.")
                keyword_strikes[guild_id][user_id] = 0 # Reset strikes after kick
            except discord.Forbidden:
                print(f"ERROR: Bot lacks 'Kick Members' permission to kick {message.author.display_name}.")
                await message.channel.send(
                    f"**SECURITY ALERT:** I tried to kick {message.author.mention} for repeated {violation_type} violations, but I lack permissions. Please address this manually.",
                    delete_after=15
                )
            except Exception as e:
                print(f"ERROR: Failed to kick {message.author.display_name}: {e}")
                await message.channel.send(
                    f"**SECURITY ALERT:** An error occurred while trying to kick {message.author.mention} for repeated {violation_type} violations. Please address this manually.",
                    delete_after=15
                )
        else:
            # Send a warning message if not yet kicked
            await message.channel.send(
                f"{message.author.mention}, please do not send {violation_type} content. You have {keyword_strikes[guild_id][user_id]} strikes.",
                delete_after=10
            )
        return True # Indicate that a violation was handled

    # --- Security Check 1: Invite Link Detection ---
    if re.search(INVITE_REGEX, message.content):
        if await handle_keyword_violation("invite link"):
            return

    # --- Security Check 2: NSFW Content Detection (Keyword-based) ---
    for keyword in NSFW_KEYWORDS:
        if keyword in content_lower:
            if await handle_keyword_violation("NSFW"):
                return
            break # Break after first keyword match to avoid multiple detections for one message

    # --- Security Check 3: Basic Spam Detection (Flooding) ---
    message_history[guild_id][user_id].append(current_time)
    while message_history[guild_id][user_id] and \
          message_history[guild_id][user_id][0] < current_time - SPAM_TIME_WINDOW:
        message_history[guild_id][user_id].popleft()

    if len(message_history[guild_id][user_id]) >= SPAM_THRESHOLD:
        try:
            await message.delete()
            await message.channel.send(
                f"{message.author.mention}, please do not spam (flooding detected).",
                delete_after=10
            )
            print(f"Deleted spam (flooding) from {message.author} ({user_id}) in #{message.channel.name} ({message.channel.id})")
            message_history[guild_id][user_id].clear() # Clear history after warning for flooding
        except discord.Forbidden:
            print(f"ERROR: Bot lacks 'Manage Messages' permission to delete spam in #{message.channel.name}.")
            await message.channel.send(
                f"{message.author.mention}, I cannot delete spam, but please do not spam (flooding detected).",
                delete_after=10
            )
        except discord.HTTPException as e:
            print(f"ERROR: Failed to delete spam message from {message.author}: {e}")
            await message.channel.send(
                f"{message.author.mention}, I tried to delete your message but failed. Please do not spam (flooding detected).",
                delete_after=10
            )
        return

    # --- Security Check 4: Spam Content Detection (Keyword-based) ---
    for keyword in SPAM_KEYWORDS:
        if keyword in content_lower:
            if await handle_keyword_violation("general spam"):
                return
            break # Break after first keyword match

    # --- Security Check 5: N-Word Security (Keyword-based) ---
    for keyword in N_WORD_KEYWORDS:
        if keyword in content_lower:
            if await handle_keyword_violation("prohibited language"):
                return
            break # Break after first keyword match

    # IMPORTANT: This line allows other commands (if you have any) to be processed.
    await bot.process_commands(message)

# --- Status Command ---
@bot.tree.command(name='status', description='Change the bot\'s status and activity (admin only).')
@app_commands.describe(
    type='The activity type (playing, streaming, listening, watching, competing, custom)',
    name='The name of the activity.',
    status='The bot\'s overall status (online, idle, dnd, invisible)',
    url='A URL for streaming activity (Twitch or YouTube).'
)
@app_commands.choices(
    type=[
        app_commands.Choice(name='Playing', value='playing'),
        app_commands.Choice(name='Streaming', value='streaming'),
        app_commands.Choice(name='Listening', value='listening'),
        app_commands.Choice(name='Watching', value='watching'),
        app_commands.Choice(name='Competing', value='competing'),
        app_commands.Choice(name='Custom', value='custom'),
    ],
    status=[
        app_commands.Choice(name='Online', value='online'),
        app_commands.Choice(name='Idle', value='idle'),
        app_commands.Choice(name='Do Not Disturb', value='dnd'),
        app_commands.Choice(name='Invisible', value='invisible'),
    ]
)
@app_commands.check(is_admin) # Restricted to admins
async def status_command(interaction: discord.Interaction, type: str, name: str, status: str = 'online', url: str = None):
    """
    Changes the bot's status and activity. Restricted to admins.
    """
    activity_type_map = {
        'playing': ActivityType.playing,
        'streaming': ActivityType.streaming,
        'listening': ActivityType.listening,
        'watching': ActivityType.watching,
        'competing': ActivityType.competing,
        'custom': ActivityType.custom,
    }

    presence_status_map = {
        'online': Status.online,
        'idle': Status.idle,
        'dnd': Status.dnd,
        'invisible': Status.invisible,
    }

    selected_activity_type = activity_type_map.get(type)
    if selected_activity_type is None:
        return await interaction.response.send_message('Invalid activity type.', ephemeral=True)

    if type == 'streaming' and not url:
        return await interaction.response.send_message('Streaming activity requires a URL (Twitch or YouTube).', ephemeral=True)

    selected_presence_status = presence_status_map.get(status)
    if selected_presence_status is None:
        return await interaction.response.send_message('Invalid status type.', ephemeral=True)

    activity = None
    if type == 'streaming':
        activity = discord.Activity(type=selected_activity_type, name=name, url=url)
    elif type == 'custom':
        # For custom status, the name is the custom status text
        activity = discord.CustomActivity(name=name)
    else:
        activity = discord.Activity(type=selected_activity_type, name=name)

    await bot.change_presence(activity=activity, status=selected_presence_status)
    await interaction.response.send_message(f'Bot status updated to **{status}** with activity: **{type.capitalize()} {name}**', ephemeral=True)

# --- End Status Command ---

# --- Purge Command ---
@bot.tree.command(name='purge', description='Deletes a specified number of messages from the channel (admin only).')
@app_commands.describe(
    amount='The number of messages to delete (1-100).',
    member='(Optional) Only delete messages from this specific user.'
)
@app_commands.check(is_admin) # Restricted to admins
@app_commands.checks.has_permissions(manage_messages=True)
async def purge_command(interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100], member: discord.Member = None):
    """
    Deletes a specified number of messages from the channel. Restricted to admins.
    Optionally, deletes messages only from a specific member.
    """
    await interaction.response.defer(ephemeral=True) # Defer the response as purge can take time

    def check(message):
        return message.author == member if member else True

    try:
        deleted_messages = await interaction.channel.purge(limit=amount, check=check)
        await interaction.followup.send(f"✅ Successfully deleted {len(deleted_messages)} messages.", ephemeral=True)
    except discord.Forbidden:
        await interaction.followup.send("🚫 I don't have the necessary permissions (`Manage Messages`) to delete messages in this channel.", ephemeral=True)
    except discord.HTTPException as e:
        await interaction.followup.send(f"❌ An error occurred while purging messages: {e}", ephemeral=True)

# --- End Purge Command ---

# --- Appeal Command ---
@bot.tree.command(name='appeal', description='Sends a link to appeal a moderation action (anyone can use).')
# No specific checks here, so anyone can use it as requested.
async def appeal_command(interaction: discord.Interaction):
    """
    Sends a link to appeal a moderation action. Anyone can use this.
    """
    await interaction.response.send_message(f"You can appeal moderation actions here: {APPEAL_URL}", ephemeral=True)

# --- End Appeal Command ---

# --- Modified: GBLR Command (Global Ban) ---
@bot.tree.command(name='gblr', description='Globally bans a member from all servers the bot is in (admin only).')
@app_commands.describe(
    user='The user to globally ban.',
    reason='The reason for the global ban (optional).'
)
@app_commands.check(is_admin) # Custom check for admin users
async def gblr_command(interaction: discord.Interaction, user: discord.User, reason: str = None):
    """
    Globally bans a specified user from all guilds the bot is a member of.
    This command is restricted to admins.
    """
    await interaction.response.defer(ephemeral=True)

    banned_from_guilds = []
    failed_guilds = []

    # Determine the ban reason
    ban_reason = reason if reason else f"Global ban by admin {interaction.user.name}"

    for guild in bot.guilds:
        try:
            # Check if the bot has ban permissions in this guild
            if guild.me.guild_permissions.ban_members:
                # Attempt to get the member object if the user is in the guild
                member_to_ban = guild.get_member(user.id)
                if member_to_ban:
                    # Check if the bot's role is higher than the target member's highest role
                    if guild.me.top_role > member_to_ban.top_role:
                        await guild.ban(user, reason=ban_reason)
                        banned_from_guilds.append(guild.name)
                    else:
                        failed_guilds.append(f"{guild.name} (Bot's role is not high enough)")
                else:
                    # If the user is not a member, try to ban by ID (useful for users who left)
                    await guild.ban(user, reason=ban_reason)
                    banned_from_guilds.append(guild.name)
            else:
                failed_guilds.append(f"{guild.name} (Missing 'Ban Members' permission)")
        except discord.Forbidden:
            failed_guilds.append(f"{guild.name} (Forbidden: Bot lacks permissions)")
        except discord.HTTPException as e:
            failed_guilds.append(f"{guild.name} (HTTP Error: {e})")
        except Exception as e:
            failed_guilds.append(f"{guild.name} (Error: {e})")

    # Attempt to DM the user after processing all guilds
    if banned_from_guilds:
        dm_message = (
            f"You have been globally banned from all servers managed by this bot.\n"
            f"Reason: {ban_reason}\n"
            f"If you believe this was a mistake, you can appeal here: {APPEAL_URL}"
        )
        try:
            await user.send(dm_message)
            print(f"DM sent to {user} ({user.id}) about global ban.")
        except discord.Forbidden:
            print(f"ERROR: Could not DM {user} ({user.id}) about global ban (user has DMs disabled or bot blocked).")
        except Exception as e:
            print(f"ERROR: Failed to send DM to {user} ({user.id}) for global ban: {e}")

    response_message = f"Attempted to globally ban **{user.display_name}** ({user.id}):\n"
    if banned_from_guilds:
        response_message += "✅ **Successfully banned from:**\n" + "\n".join(banned_from_guilds)
    if failed_guilds:
        response_message += "\n\n❌ **Failed to ban from:**\n" + "\n".join(failed_guilds)

    await interaction.followup.send(response_message, ephemeral=True)

# --- Modified: UNGBLR Command (Global Unban) ---
@bot.tree.command(name='ungblr', description='Globally unbans a member from all servers the bot is in (admin only).')
@app_commands.describe(
    user='The user to globally unban.',
    reason='The reason for the global unban (optional).'
)
@app_commands.check(is_admin) # Custom check for admin users
async def ungblr_command(interaction: discord.Interaction, user: discord.User, reason: str = None):
    """
    Globally unbans a specified user from all guilds the bot is a member of.
    This command is restricted to admins.
    """
    await interaction.response.defer(ephemeral=True)

    unbanned_from_guilds = []
    failed_guilds = []

    # Determine the unban reason
    unban_reason = reason if reason else f"Global unban by admin {interaction.user.name}"

    for guild in bot.guilds:
        try:
            # Check if the bot has ban permissions in this guild (needed for unban)
            if guild.me.guild_permissions.ban_members:
                # Get the ban entry to ensure the user is actually banned
                try:
                    banned_user = await guild.fetch_ban(user)
                    await guild.unban(user, reason=unban_reason)
                    unbanned_from_guilds.append(guild.name)
                except discord.NotFound:
                    # User is not banned in this guild, skip
                    pass
            else:
                failed_guilds.append(f"{guild.name} (Missing 'Ban Members' permission)")
        except discord.Forbidden:
            failed_guilds.append(f"{guild.name} (Forbidden: Bot lacks permissions)")
        except discord.HTTPException as e:
            failed_guilds.append(f"{guild.name} (HTTP Error: {e})")
        except Exception as e:
            failed_guilds.append(f"{guild.name} (Error: {e})")

    # Attempt to DM the user after processing all guilds
    if unbanned_from_guilds:
        dm_message = (
            f"You have been globally unbanned from servers managed by this bot.\n"
            f"Reason: {unban_reason}\n"
            f"If you have any questions, please contact server administrators."
        )
        try:
            await user.send(dm_message)
            print(f"DM sent to {user} ({user.id}) about global unban.")
        except discord.Forbidden:
            print(f"ERROR: Could not DM {user} ({user.id}) about global unban (user has DMs disabled or bot blocked).")
        except Exception as e:
            print(f"ERROR: Failed to send DM to {user} ({user.id}) for global unban: {e}")

    response_message = f"Attempted to globally unban **{user.display_name}** ({user.id}):\n"
    if unbanned_from_guilds:
        response_message += "✅ **Successfully unbanned from:**\n" + "\n".join(unbanned_from_guilds)
    if failed_guilds:
        response_message += "\n\n❌ **Failed to unban from:**\n" + "\n".join(failed_guilds)
    if not unbanned_from_guilds and not failed_guilds:
        response_message = f"**{user.display_name}** ({user.id}) was not found banned in any server the bot is in, or bot lacks permissions everywhere."


    await interaction.followup.send(response_message, ephemeral=True)

# --- New: Reload Command ---
@bot.tree.command(name='reload', description='Reloads all bot commands (admin only).')
@app_commands.check(is_admin) # Custom check for admin users
async def reload_command(interaction: discord.Interaction):
    """
    Reloads all bot commands by re-syncing the command tree.
    This command is restricted to admins.
    """
    await interaction.response.defer(ephemeral=True)

    try:
        # Re-sync all commands
        synced = await bot.tree.sync()
        await interaction.followup.send(f"✅ Successfully reloaded and synced {len(synced)} commands.", ephemeral=True)
        print(f"Commands reloaded by {interaction.user.name}: Synced {len(synced)} commands.")
    except Exception as e:
        await interaction.followup.send(f"❌ An error occurred while reloading commands: {e}", ephemeral=True)
        print(f"Error reloading commands by {interaction.user.name}: {e}")

# --- Modified: NNSERVERS Command (List Servers) ---
@bot.tree.command(name='nnservers', description='Lists all servers the bot is currently in (anyone can use).')
async def lxnservers_command(interaction: discord.Interaction):
    """
    Lists all the Discord servers the bot is currently a member of,
    including their member count and icon. Anyone can use this command.
    """
    # Defer the response to give the bot more time to process,
    # especially if it's in many guilds. This makes the command feel more responsive.
    await interaction.response.defer(ephemeral=True)

    # Check if the bot is in any guilds.
    if not bot.guilds:
        await interaction.followup.send("I am not currently in any servers.", ephemeral=True)
        return

    # Prepare a list to hold all the embeds we will generate.
    # Each guild will get its own embed to properly display its icon as a thumbnail.
    all_guild_embeds = []

    # Iterate through each guild the bot is a member of.
    for guild in bot.guilds:
        # Create a new embed for each guild.
        guild_embed = discord.Embed(
            title=f"{guild.name}",  # Set the title to the guild's name
            description=f"Members: {guild.member_count}", # Show member count in the description
            color=discord.Color.blue() # Set a consistent color for the embeds
        )

        # Set the thumbnail for the embed.
        # If the guild has an icon, use its URL.
        # Otherwise, use a placeholder image.
        if guild.icon:
            guild_embed.set_thumbnail(url=guild.icon.url)
        else:
            # Placeholder image for guilds without an icon.
            # This ensures every embed has a visual element.
            guild_embed.set_thumbnail(url="https://placehold.co/128x128/000000/FFFFFF?text=No+Icon")

        # Add the created embed to our list.
        all_guild_embeds.append(guild_embed)

    # Discord's API limits sending up to 10 embeds per message.
    # We need to send our collected embeds in batches.
    # Calculate the number of batches needed.
    # The `range` function will handle the stepping for us.
    for i in range(0, len(all_guild_embeds), 10):
        # Slice the list to get a batch of up to 10 embeds.
        # The slice `[i:i+10]` will automatically handle the end of the list
        # without going out of bounds.
        batch = all_guild_embeds[i:i+10]
        
        # Send the current batch of embeds.
        # 'ephemeral=True' means only the user who invoked the command can see it.
        await interaction.followup.send(embeds=batch, ephemeral=True)

    # Optional: Add a final message if desired, e.g., to confirm all servers were listed.
    # await interaction.followup.send("All servers have been listed.", ephemeral=True)

# --- New: DM Command ---
@bot.tree.command(name='dm', description='Sends a direct message to a specified user (admin only).')
@app_commands.describe(
    user='The user to send the direct message to.',
    message='The content of the message to send.'
)
@app_commands.check(is_admin) # Restricted to admins
async def dm_command(interaction: discord.Interaction, user: discord.User, message: str):
    """
    Sends a direct message to a specified user. This command is restricted to admins.
    """
    await interaction.response.defer(ephemeral=True)

    try:
        await user.send(message)
        await interaction.followup.send(f"✅ Successfully sent DM to {user.mention}.", ephemeral=True)
        print(f"DM sent by {interaction.user.name} to {user.name} ({user.id}): {message}")
    except discord.Forbidden:
        await interaction.followup.send(f"🚫 I could not send a DM to {user.mention}. They might have DMs disabled or blocked me.", ephemeral=True)
        print(f"Failed to send DM to {user.name} ({user.id}): Forbidden (DMs disabled/blocked).")
    except discord.HTTPException as e:
        await interaction.followup.send(f"❌ An error occurred while sending the DM to {user.mention}: {e}", ephemeral=True)
        print(f"Failed to send DM to {user.name} ({user.id}): HTTP Error: {e}")
    except Exception as e:
        await interaction.followup.send(f"❌ An unexpected error occurred while sending the DM: {e}", ephemeral=True)
        print(f"Failed to send DM to {user.name} ({user.id}): Unexpected Error: {e}")

# --- Run the Bot ---
# It's highly recommended to use environment variables for your bot token
# for security reasons, especially in production environments.
# Example: BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN")
# If you're running locally for testing, you can directly paste your token here,
# but be careful not to share it.
BOT_TOKEN = " token yuh " # <<< REPLACE WITH YOUR ACTUAL BOT TOKEN

if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
    print("\n\nWARNING: Please replace 'YOUR_BOT_TOKEN_HERE' with your actual Discord bot token before running the bot.")
    print("You can get your bot token from the Discord Developer Portal: https://discord.com/developers/applications\n\n")
else:
    bot.run(BOT_TOKEN)