import discord
from discord import app_commands
from discord.ext import commands
import sqlite3
from datetime import datetime, timedelta
import random
import asyncio
import traceback
import logging
import time
import math

# Enable the presence intent
intents = discord.Intents.default()
intents.presences = True
intents.message_content = True
intents.guilds = True     # Enable guilds intent if needed

client = discord.Client(intents=intents)

# Cooldown storage (user_id: timestamp)
rob_cooldowns = {}
# Dictionary to track jailed users
jailed_users = {}
# Cooldown time in seconds (1 hour)
COOLDOWN_TIME = 60
# Initialize the bot with intents
intents = discord.Intents.default()
bot = commands.Bot(command_prefix='!', intents=intents)
# Cooldown storage
cooldowns = {
    "daily": {},
    "weekly": {}
}

DAILY_COOLDOWN = timedelta(days=1)
WEEKLY_COOLDOWN = timedelta(weeks=1)

# Cooldown storage
beg_cooldowns = {}
BEG_COOLDOWN = 30  # Cooldown in seconds (30 seconds)

work_cooldowns = {}
WORK_COOLDOWN = 30  # Cooldown in seconds (30 seconds)

cooldowns = {"daily": {}}
DAILY_COOLDOWN = timedelta(hours=24)  # 24-hour cooldown

cooldowns = {"weekly": {}}
WEEKLY_COOLDOWN = timedelta(days=7)  # 7-day cooldown

cooldowns = {"daily": {}, "weekly": {}}

# Cooldown and jail tracking
rob_bank_cooldowns = {}
jailed_users = {}

# List of funny AFK messages
funny_afk_messages = [
    "Off to save the world! 🌍",
    "Taking a nap... Do not disturb! 😴",
    "Out searching for the meaning of life. Be back soon! 🤔",
    "Currently in a battle with my fridge. 🍕",
    "Gone to Hogwarts, brb. 🧙‍♂️",
    "Exploring the upside down. 🕵️‍♂️",
    "Running away from responsibilities. 🏃",
    "Lost in another dimension, send help! 🚀"
]

global afk_users
afk_users = {}

# bot needed
ERROR_LOG_CHANNEL_ID = 123456789012345678

BOT_OWNER_ID = 1000964742690652180  # Replace with your Discord I

intents = discord.Intents.default()
intents.presences = True
intents.message_content = True

conn = sqlite3.connect("economy.db")
cursor = conn.cursor()

# Set up the SQLite3 database
def setup_database():
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            balance INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cooldowns (
            user_id INTEGER,
            command TEXT,
            last_used TIMESTAMP,
            PRIMARY KEY (user_id, command),
            last_daily INTEGER DEFAULT 0,
            last_weekly INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

# Helper functions for interacting with the database
def get_balance(user_id):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('SELECT balance FROM users WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else 0

def update_balance(user_id, amount):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO users (user_id, balance) VALUES (?, ?)', (user_id, amount))
    conn.commit()
    conn.close()

def is_on_cooldown(user_id, command):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('SELECT last_used FROM cooldowns WHERE user_id = ? AND command = ?', (user_id, command))
    result = cursor.fetchone()
    conn.close()
    if result:
        last_used = datetime.strptime(result[0], '%Y-%m-%d %H:%M:%S')
        cooldown = DAILY_COOLDOWN if command == 'daily' else WEEKLY_COOLDOWN
        if datetime.utcnow() - last_used < timedelta(seconds=cooldown):
            return True
    return False

def update_cooldown(user_id, command):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO cooldowns (user_id, command, last_used) VALUES (?, ?, ?)',
                   (user_id, command, datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')))
    conn.commit()
    conn.close()
    
def get_bank_balance(user_id: str) -> int:
    """Fetch the bank balance of a user from the database."""
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    
    cursor.execute("SELECT balance FROM bank WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    
    conn.close()
    
    return row[0] if row else 0

def update_bank_balance(user_id: str, new_balance: int):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO bank (user_id, balance) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET balance = ?",
        (user_id, new_balance, new_balance)
    )
    conn.commit()
    conn.close()

# Function to add credits to a user
def add_credits(user_id, amount):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR IGNORE INTO users (user_id) VALUES (?)', (user_id,))
    cursor.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (amount, user_id))
    conn.commit()
    conn.close()

# Function to get user credits
def get_credits(user_id):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('SELECT credits FROM users WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else 0

def get_leaderboard():
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, balance FROM users ORDER BY balance DESC LIMIT 10')
    results = cursor.fetchall()
    conn.close()
    return results

def create_embed(title, description, color=discord.Color.blue()):
    embed = discord.Embed(title=title, description=description, color=color)
    return embed

def create_connection():
    conn = sqlite3.connect('economy.db')  # Connect to economy.db
    return conn

def get_last_use(user_id, command_type):
    """Retrieve the last use timestamp for a command (daily/weekly)."""
    cursor.execute(f"SELECT {command_type} FROM users WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    return result[0] if result and result[0] is not None else 0

def update_last_use(user_id, command_type):
    """Update the last use timestamp for a command (daily/weekly)."""
    timestamp = int(time.time())
    cursor.execute(f"""
        INSERT INTO users (user_id, {command_type}) 
        VALUES (?, ?) 
        ON CONFLICT(user_id) 
        DO UPDATE SET {command_type} = ?""", 
        (user_id, timestamp, timestamp)
    )
    conn.commit()

def get_user(user_id: int):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('SELECT balance, last_daily, last_weekly FROM users WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result

def update_user(user_id: int, balance: int, last_daily=None, last_weekly=None):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (user_id,))
    if cursor.fetchone():
        cursor.execute('''
            UPDATE users
            SET balance = ?, last_daily = ?, last_weekly = ?
            WHERE user_id = ?
        ''', (balance, last_daily, last_weekly, user_id))
    else:
        cursor.execute('''
            INSERT INTO users (user_id, balance, last_daily, last_weekly)
            VALUES (?, ?, ?, ?)
        ''', (user_id, balance, last_daily, last_weekly))
    conn.commit()
    conn.close()

@bot.tree.command(name="rob_bank", description="Attempt to rob another user's bank balance!")
async def rob_bank(interaction: discord.Interaction, target: discord.Member):
    user_id = interaction.user.id
    now = datetime.utcnow()

    # Check cooldown
    if user_id in rob_cooldowns and rob_cooldowns[user_id] > now:
        remaining = rob_cooldowns[user_id] - now
        minutes, seconds = divmod(int(remaining.total_seconds()), 60)
        embed = discord.Embed(
            title="⏳ Cooldown Active!",
            description=f"You must wait {minutes}m {seconds}s before robbing again!",
            color=discord.Color.orange()
        )
        return await interaction.response.send_message(embed=embed, ephemeral=True)

    if target == interaction.user:
        embed = discord.Embed(
            title="❌ You can't rob yourself!",
            description="Stealing from yourself is... well, pointless.",
            color=discord.Color.red()
        )
        return await interaction.response.send_message(embed=embed, ephemeral=True)

    if target.bot:
        embed = discord.Embed(
            title="❌ You can't rob a bot!",
            description="Nice try, but bots don't have a bank account.",
            color=discord.Color.red()
        )
        return await interaction.response.send_message(embed=embed, ephemeral=True)

    target_bank_balance = get_bank_balance(target.id)

    if target_bank_balance is None:
        embed = discord.Embed(
            title="❌ Target has no bank account!",
            description="This user hasn't started using the economy system yet.",
            color=discord.Color.red()
        )
        return await interaction.response.send_message(embed=embed, ephemeral=True)

    if target_bank_balance < 100:
        embed = discord.Embed(
            title="💰 Not enough money to rob!",
            description="This user has less than 100 credits in the bank.",
            color=discord.Color.orange()
        )
        return await interaction.response.send_message(embed=embed, ephemeral=True)

    success_chance = random.randint(1, 100)

    if success_chance <= 40:  # 50% success rate
        steal_amount = random.randint(100, int(target_bank_balance * 0.4))  # Steal up to 30%
        update_bank_balance(target.id, -steal_amount)  # Deduct from target
        update_balance(interaction.user.id, steal_amount)  # Add to robber

        embed = discord.Embed(
            title="💰 Bank Heist Successful!",
            description=f"You robbed **{steal_amount}** credits from {target.mention}'s bank! 🏦💸",
            color=discord.Color.green()
        )
        embed.set_footer(text="Better run before the cops arrive! 🚔")
    else:
        fine = random.randint(500, 1500)
        update_balance(interaction.user.id, -fine)  # Deduct fine from the robber

        embed = discord.Embed(
            title="🚨 Robbery Failed!",
            description=f"You got caught trying to rob {target.mention}! You were fined **{fine}** credits. 💀",
            color=discord.Color.red()
        )
        embed.set_footer(text="Better luck next time... or try being stealthier. 🕵️")

    # Set cooldown (5 minutes)
    rob_cooldowns[user_id] = now + timedelta(minutes=5)

    await interaction.response.send_message(embed=embed)
    
#crime command
@bot.tree.command(name='crime', description='Commit a crime and see if you succeed or fail!')
@commands.cooldown(1, 30, commands.BucketType.user)
async def crime(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    now = datetime.utcnow()

    # Check if user is in jail
    if user_id in jailed_users and now < jailed_users[user_id]:
        remaining_time = (jailed_users[user_id] - now).seconds // 60  # Minutes remaining
        embed = discord.Embed(
            title="🚔 You're in Jail!",
            description=f"You can't commit crimes for another **{remaining_time} minutes**. Try bailing out!",
            color=discord.Color.red()
        )
        embed.set_footer(text="Use /bail to get out early.")
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Crime success or failure
    crimes = [
        {"event": "Robbed a bank and got away!", "amount": random.randint(500, 2000), "success": True},
        {"event": "Hacked into a secure system and stole crypto!", "amount": random.randint(800, 2500), "success": True},
        {"event": "Tried to pickpocket someone but got caught!", "amount": random.randint(300, 800), "success": False},
        {"event": "Attempted a heist but got arrested!", "amount": random.randint(400, 1500), "success": False}
    ]
    crime_event = random.choice(crimes)

    if crime_event["success"]:
        update_balance(user_id, get_balance(user_id) + crime_event["amount"])
        embed = discord.Embed(
            title="💰 Crime Successful!",
            description=f"{crime_event['event']} You earned **{crime_event['amount']:,} coins**!",
            color=discord.Color.green()
        )
    else:
        fine = crime_event["amount"]
        update_balance(user_id, max(0, get_balance(user_id) - fine))
        embed = discord.Embed(
            title="🚨 Crime Failed!",
            description=f"{crime_event['event']} You lost **{fine:,} coins**.",
            color=discord.Color.red()
        )
        
        # 50% chance to be jailed for 1 hour
        if random.random() < 0.5:
            jailed_users[user_id] = now + timedelta(hours=1)
            embed.add_field(name="⛓️ Jailed!", value="You were caught and jailed for **1 hour**! Use `/bail` to get out early.", inline=False)
    
    embed.set_footer(text=f"Requested by {interaction.user.name}")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name='bail', description='Pay to get out of jail early')
async def bail(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    now = datetime.utcnow()
    bail_cost = 1000

    if user_id not in jailed_users or now >= jailed_users[user_id]:
        embed = discord.Embed(
            title="❌ Not in Jail",
            description="You are not currently in jail!",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    if get_balance(user_id) < bail_cost:
        embed = discord.Embed(
            title="❌ Not Enough Money",
            description=f"You need **{bail_cost:,} coins** to bail out.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # Deduct bail money and release user
    update_balance(user_id, get_balance(user_id) - bail_cost)
    del jailed_users[user_id]
    embed = discord.Embed(
        title="✅ Bail Paid",
        description=f"You paid **{bail_cost:,} coins** and got out of jail early!",
        color=discord.Color.green()
    )
    await interaction.response.send_message(embed=embed)

# Balance command
@bot.tree.command(name="balance", description="Check your balance")
async def balance(interaction: discord.Interaction):
    user = interaction.user
    balance = get_balance(user.id)

    embed = discord.Embed(
        title="💰 Balance",
        description=f"**{user.name}**, you have **{balance:,} coins**!",
        color=discord.Color.green()
    )
    embed.set_thumbnail(url=user.avatar.url if user.avatar else discord.Embed.Empty)
    embed.set_footer(text="Keep earning and growing your wealth!")

    await interaction.response.send_message(embed=embed)
    
# Daily command
@bot.tree.command(name="daily", description="Claim your daily reward!")
async def daily(interaction: discord.Interaction):
    user_id = interaction.user.id
    now = datetime.now()

    # Check if user is on cooldown
    expiration_time = cooldowns["daily"].get(user_id)
    if expiration_time and now < expiration_time:
        remaining_time = expiration_time - now
        hours, remainder = divmod(remaining_time.total_seconds(), 3600)
        minutes = remainder // 60

        embed = discord.Embed(
            title="⏳ Daily Cooldown",
            description=f"You can claim your daily reward again in **{int(hours)} hours and {int(minutes)} minutes**.",
            color=discord.Color.orange()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Reward the user
    add_credits(user_id, 100)  # Give 100 credits for daily reward
    cooldowns["daily"][user_id] = now + DAILY_COOLDOWN

    embed = discord.Embed(
        title="🎁 Daily Reward",
        description="You have received your daily reward of **100 coins**! Come back tomorrow for more!",
        color=discord.Color.green()
    )
    embed.set_footer(text="Use this command once every 24 hours!")
    
    await interaction.response.send_message(embed=embed)
    
# weekly command
@bot.tree.command(name="weekly", description="Claim your weekly reward!")
async def weekly(interaction: discord.Interaction):
    user_id = interaction.user.id
    now = datetime.now()

    # Check if user is on cooldown
    expiration_time = cooldowns["weekly"].get(user_id)
    if expiration_time and now < expiration_time:
        remaining_time = expiration_time - now
        days, remainder = divmod(remaining_time.total_seconds(), 86400)  # 86400 seconds in a day
        hours, remainder = divmod(remainder, 3600)
        minutes = remainder // 60

        embed = discord.Embed(
            title="⏳ Weekly Cooldown",
            description=f"You can claim your weekly reward again in **{int(days)} days, {int(hours)} hours, and {int(minutes)} minutes**.",
            color=discord.Color.orange()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Reward the user
    add_credits(user_id, 500)  # Give 500 credits for weekly reward
    cooldowns["weekly"][user_id] = now + WEEKLY_COOLDOWN

    embed = discord.Embed(
        title="🎊 Weekly Reward",
        description="You have received your **weekly reward of 500 coins**! Come back next week for more!",
        color=discord.Color.gold()
    )
    embed.set_footer(text="Use this command once every 7 days!")

    await interaction.response.send_message(embed=embed)
    
# Work command
@bot.tree.command(name="work", description="Earn coins by working")
async def work(interaction: discord.Interaction):
    user_id = interaction.user.id
    current_time = time.time()

    # Check if user is on cooldown
    if user_id in work_cooldowns:
        time_passed = current_time - work_cooldowns[user_id]
        if time_passed < WORK_COOLDOWN:
            remaining_time = math.ceil((WORK_COOLDOWN - time_passed))  # Show in minutes
            embed = create_embed("Work", f"You're tired! Try working again in {remaining_time} seconds.", discord.Color.orange())
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

    # 15% chance to fail
    if random.randint(1, 100) <= 15:
        embed = create_embed("Work", "You showed up to work but got fired before earning anything... 😢", discord.Color.red())
        await interaction.response.send_message(embed=embed)
    else:
        earnings = random.randint(10, 50)
        update_balance(user_id, get_balance(user_id) + earnings)

        job_messages = [
            f"You worked as a cashier and earned {earnings} coins! 💵",
            f"You fixed someone's computer and got paid {earnings} coins! 🖥️",
            f"You delivered pizzas and made {earnings} coins in tips! 🍕",
            f"You mowed a lawn and got {earnings} coins! 🌱",
            f"You washed cars and earned {earnings} coins! 🚗"
        ]

        embed = create_embed("Work", random.choice(job_messages), discord.Color.green())
        await interaction.response.send_message(embed=embed)

    # Set cooldown
    work_cooldowns[user_id] = current_time

# Beg command
@bot.tree.command(name="beg", description="Beg for coins")
async def beg(interaction: discord.Interaction):
    user_id = interaction.user.id
    current_time = time.time()

    # Check if user is on cooldown
    if user_id in beg_cooldowns:
        time_passed = current_time - beg_cooldowns[user_id]
        if time_passed < BEG_COOLDOWN:
            remaining_time = math.ceil((BEG_COOLDOWN - time_passed))
            embed = create_embed("Beg", f"You're begging too much! Try again in {remaining_time} seconds.", discord.Color.orange())
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

    # 20% chance to fail
    if random.randint(1, 5) == 1:  
        embed = create_embed("Beg", "You begged, but nobody gave you anything... 😢", discord.Color.red())
        await interaction.response.send_message(embed=embed)
    else:
        earnings = random.randint(5, 20)
        update_balance(user_id, get_balance(user_id) + earnings)
        
        beg_messages = [
            f"A kind stranger gave you {earnings} coins! 😊",
            f"You found {earnings} coins on the ground! 🍀",
            f"A rich person felt generous and handed you {earnings} coins! 💰",
            f"Someone threw {earnings} coins at you... hey, free money! 🪙",
            f"A passerby took pity on you and gave you {earnings} coins. 😌"
        ]

        embed = create_embed("Beg", random.choice(beg_messages), discord.Color.green())
        await interaction.response.send_message(embed=embed)

    # Set cooldown
    beg_cooldowns[user_id] = current_time

# rob command
@bot.tree.command(name="rob", description="Rob another user")
async def rob(interaction: discord.Interaction, user: discord.User):
    user_id = interaction.user.id
    target_id = user.id
    current_time = time.time()

    # Check if user is on cooldown
    if user_id in rob_cooldowns:
        time_passed = current_time - rob_cooldowns[user_id]
        if time_passed < COOLDOWN_TIME:
            remaining_time = math.ceil((COOLDOWN_TIME - time_passed))  # Round up to nearest minute
            embed = create_embed("Rob", f"You're on cooldown! Try again in {remaining_time} minute(s).", discord.Color.orange())
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

    if user_id == target_id:
        embed = create_embed("Rob", "You can't rob yourself!", discord.Color.red())
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    target_balance = get_balance(target_id)

    if target_balance <= 0:
        embed = create_embed("Rob", f"{user.name} has no coins to rob!", discord.Color.red())
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # 50% chance to succeed
    if random.choice([True, False]):
        amount_stolen = random.randint(1, min(500, target_balance))
        update_balance(user_id, get_balance(user_id) + amount_stolen)
        update_balance(target_id, target_balance - amount_stolen)
        
        embed = create_embed("Rob", f"You robbed {user.name} and stole {amount_stolen} coins! 💰", discord.Color.green())
        await interaction.response.send_message(embed=embed)
    else:
        embed = create_embed("Rob", f"You got caught trying to rob {user.name} and failed! 🚔", discord.Color.red())
        await interaction.response.send_message(embed=embed)

    # Set cooldown
    rob_cooldowns[user_id] = current_time
    
# Slots command
@bot.tree.command(name="slots", description="Play slots to win or lose coins")
async def slots(interaction: discord.Interaction, bet: int):
    user = interaction.user
    user_id = user.id
    balance = get_balance(user_id)

    # Check for valid bet
    if bet <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Bet",
            description="You must bet at least **1 coin**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    if balance < bet:
        embed = discord.Embed(
            title="❌ Insufficient Funds",
            description=f"You don't have enough coins to bet **{bet:,}**!",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Simulated slot spin animation
    rolling_slots = ["🎰", "🎰", "🎰"]
    rolling_embed = discord.Embed(
        title="🎰 Spinning the Slots...",
        description=f"`{' | '.join(rolling_slots)}`\nSpinning...",
        color=discord.Color.gold()
    )
    await interaction.response.send_message(embed=rolling_embed)

    await asyncio.sleep(2)  # Simulated spin delay

    # Final slot results
    slot_symbols = ['🍒', '🍋', '🍉', '🔔', '⭐', '7']
    slots = [random.choice(slot_symbols) for _ in range(3)]

    # Determine outcome
    if slots[0] == slots[1] == slots[2]:  # Triple Match (Jackpot)
        winnings = bet * 3
        update_balance(user_id, balance + winnings)
        result_text = f"🎉 **JACKPOT!** 🎉\nYou won **{winnings:,} coins**!"
        result_color = discord.Color.green()
    elif slots[0] == slots[1] or slots[1] == slots[2] or slots[0] == slots[2]:  # Two Match (Small Win)
        winnings = int(bet * 1.5)
        update_balance(user_id, balance + winnings)
        result_text = f"⭐ **You matched two symbols!** ⭐\nYou won **{winnings:,} coins**!"
        result_color = discord.Color.blue()
    else:  # Loss
        update_balance(user_id, balance - bet)
        result_text = f"❌ **You lost {bet:,} coins.** Better luck next time!"
        result_color = discord.Color.red()

    # Final result embed
    result_embed = discord.Embed(
        title="🎰 Slot Machine Results",
        description=f"`{' | '.join(slots)}`\n{result_text}\nYour new balance: **{get_balance(user_id):,} coins**.",
        color=result_color
    )
    result_embed.set_thumbnail(url=user.avatar.url if user.avatar else discord.Embed.Empty)
    await interaction.edit_original_response(embed=result_embed)

# Gamble command
@bot.tree.command(name="gamble", description="Gamble your coins")
async def gamble(interaction: discord.Interaction, bet: int):
    user = interaction.user
    user_id = user.id
    balance = get_balance(user_id)

    # Check for valid bet
    if bet <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Bet",
            description="You must bet at least **1 coin**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    if balance < bet:
        embed = discord.Embed(
            title="❌ Insufficient Funds",
            description=f"You don't have enough coins to bet **{bet:,}**!",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Simulated suspense effect
    rolling_embed = discord.Embed(
        title="🎲 Rolling the Dice...",
        description=f"Betting **{bet:,} coins**... Let's see if you win!",
        color=discord.Color.gold()
    )
    await interaction.response.send_message(embed=rolling_embed)

    await asyncio.sleep(2)  # Simulated suspense delay

    # Gamble outcome (50/50 chance)
    if random.choice([True, False]):  
        winnings = bet * 2
        update_balance(user_id, balance + winnings)
        result_text = f"🎉 **You won!** 🎉\nYou won **{winnings:,} coins**!"
        result_color = discord.Color.green()
    else:
        update_balance(user_id, balance - bet)
        result_text = f"❌ **You lost {bet:,} coins.** Better luck next time!"
        result_color = discord.Color.red()

    # Final result embed
    result_embed = discord.Embed(
        title="🎲 Gambling Results",
        description=f"{result_text}\nYour new balance: **{get_balance(user_id):,} coins**.",
        color=result_color
    )
    result_embed.set_thumbnail(url=user.avatar.url if user.avatar else discord.Embed.Empty)

    await interaction.edit_original_response(embed=result_embed)

# Coinflip commamd
@bot.tree.command(name="coinflip", description="Flip a coin to win or lose coins")
async def coinflip(interaction: discord.Interaction, bet: int, choice: str):
    user = interaction.user
    user_id = user.id
    balance = get_balance(user_id)

    # Check for valid bet
    if bet <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Bet",
            description="You must bet at least **1 coin**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    if balance < bet:
        embed = discord.Embed(
            title="❌ Insufficient Funds",
            description=f"You don't have enough coins to bet **{bet:,}**!",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Normalize user input
    choice = choice.lower()
    if choice in ['h', 'heads']:
        choice = 'heads'
    elif choice in ['t', 'tails']:
        choice = 'tails'
    else:
        embed = discord.Embed(
            title="❌ Invalid Choice",
            description="Please choose either **heads** or **tails**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Simulated suspense effect
    rolling_embed = discord.Embed(
        title="🪙 Flipping the Coin...",
        description="The coin is in the air...",
        color=discord.Color.gold()
    )
    await interaction.response.send_message(embed=rolling_embed)

    await asyncio.sleep(2)  # Simulated suspense delay

    # Flip the coin
    flip = random.choice(['heads', 'tails'])

    # Determine outcome
    if flip == choice:
        winnings = bet * 2
        update_balance(user_id, balance + winnings)
        result_text = f"🎉 **It's {flip}! You won {winnings:,} coins!**"
        result_color = discord.Color.green()
    else:
        update_balance(user_id, balance - bet)
        result_text = f"❌ **It's {flip}! You lost {bet:,} coins.** Better luck next time!"
        result_color = discord.Color.red()

    # Final result embed
    result_embed = discord.Embed(
        title="🪙 Coinflip Results",
        description=f"{result_text}\nYour new balance: **{get_balance(user_id):,} coins**.",
        color=result_color
    )
    result_embed.set_thumbnail(url=user.avatar.url if user.avatar else discord.Embed.Empty)

    await interaction.edit_original_response(embed=result_embed)

# Transfer command
@bot.tree.command(name='transfer', description='Transfer coins to another user from your bank')
@app_commands.describe(user='User to transfer coins to', amount='Amount to transfer')
async def transfer(interaction: discord.Interaction, user: discord.User, amount: int):
    sender = interaction.user
    sender_id = str(sender.id)
    receiver_id = str(user.id)

    # Prevent self-transfer
    if sender_id == receiver_id:
        embed = discord.Embed(
            title="🚫 Invalid Transfer",
            description="You **cannot** transfer coins to yourself.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Validate amount
    if amount <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Amount",
            description="Please enter a valid amount **greater than 0**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()

    try:
        # Ensure both users have a bank account
        cursor.execute('CREATE TABLE IF NOT EXISTS bank (user_id TEXT PRIMARY KEY, balance INTEGER DEFAULT 0)')
        conn.commit()

        # Check sender's balance
        cursor.execute('SELECT balance FROM bank WHERE user_id = ?', (sender_id,))
        sender_row = cursor.fetchone()

        # Ensure sender has an account
        if sender_row is None:
            cursor.execute('INSERT INTO bank (user_id, balance) VALUES (?, ?)', (sender_id, 0))
            conn.commit()
            sender_balance = 0
        else:
            sender_balance = sender_row[0]

        # Check if sender has enough coins
        if sender_balance < amount:
            embed = discord.Embed(
                title="❌ Transfer Failed",
                description=f"You **do not** have enough coins in your **bank** to transfer.\n\n💰 **Your Balance:** `{sender_balance:,} coins`",
                color=discord.Color.red()
            )
        else:
            # Ensure receiver has an account
            cursor.execute('SELECT balance FROM bank WHERE user_id = ?', (receiver_id,))
            receiver_row = cursor.fetchone()

            if receiver_row is None:
                cursor.execute('INSERT INTO bank (user_id, balance) VALUES (?, ?)', (receiver_id, 0))
                conn.commit()

            # Deduct from sender & add to receiver
            cursor.execute('UPDATE bank SET balance = balance - ? WHERE user_id = ?', (amount, sender_id))
            cursor.execute('UPDATE bank SET balance = balance + ? WHERE user_id = ?', (amount, receiver_id))
            conn.commit()

            # Success Embed
            embed = discord.Embed(
                title="✅ Transfer Successful",
                description=f"You have transferred **{amount:,} coins** to **{user.name}**.",
                color=discord.Color.green()
            )

            # Notify the receiver
            try:
                dm_embed = discord.Embed(
                    title="💰 You Received Coins!",
                    description=f"**{sender.name}** sent you **{amount:,} coins**!",
                    color=discord.Color.blue()
                )
                await user.send(embed=dm_embed)
            except discord.Forbidden:
                embed.set_footer(text="⚠️ User has DMs disabled. They were not notified.")

    except Exception as e:
        embed = discord.Embed(
            title="⚠️ Error",
            description="An error occurred while processing your transfer.",
            color=discord.Color.red()
        )
        print(f"[ERROR] Transfer command failed: {e}")
    finally:
        conn.close()

    await interaction.response.send_message(embed=embed)

# Leaderboard command
@bot.tree.command(name="leaderboard", description="View the top 10 richest users")
async def leaderboard(interaction: discord.Interaction):
    leaderboard_data = get_leaderboard()

    if not leaderboard_data:
        embed = discord.Embed(
            title="🏆 Leaderboard",
            description="No data available yet. Start earning coins to be on the leaderboard!",
            color=discord.Color.gold()
        )
        await interaction.response.send_message(embed=embed)
        return

    embed = discord.Embed(
        title="🏆 Top 10 Richest Players",
        description="Here are the top **10** users with the most coins!",
        color=discord.Color.gold()
    )
    embed.set_thumbnail(url="https://cdn-icons-png.flaticon.com/512/3135/3135715.png")  # Stylish icon

    medals = ["🥇", "🥈", "🥉"]  # Medals for top 3
    leaderboard_text = ""

    # Display only the top 10 users
    for index, (user_id, balance) in enumerate(leaderboard_data[:10], start=1):
        user = bot.get_user(user_id) or await bot.fetch_user(user_id)
        username = user.name if user else f"Unknown User ({user_id})"

        medal = medals[index - 1] if index <= 3 else f"**#{index}**"
        leaderboard_text += f"{medal} **{username}** — `{balance:,} coins`\n"

    embed.add_field(name="🏅 Top Players", value=leaderboard_text, inline=False)
    embed.set_footer(text="Keep earning coins to climb the ranks! 💰")

    await interaction.response.send_message(embed=embed)

# Define the ping command
@bot.tree.command(name='ping', description='Displays the bot latency')
async def ping_command(interaction: discord.Interaction):
    latency = round(bot.latency * 1000)  # Convert latency to milliseconds

    # Determine color based on latency
    if latency < 100:
        color = discord.Color.green()
        status = "🚀 Super Fast!"
    elif latency < 200:
        color = discord.Color.gold()
        status = "⚡ Good Speed!"
    else:
        color = discord.Color.red()
        status = "🐢 A bit slow..."

    ping_embed = discord.Embed(
        title="🏓 Pong!",
        description=f"📡 **Latency:** `{latency} ms`\n{status}",
        color=color
    )
    ping_embed.set_footer(text="Bot Latency Check • Stay connected!")

    await interaction.response.send_message(embed=ping_embed)

    # Bank command   
@bot.tree.command(name='bank', description='Check your bank balance and manage your account')
async def bank(interaction: discord.Interaction):
    await interaction.response.defer()  # Defers response to avoid timeout

    user_id = str(interaction.user.id)
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()

    try:
        # Ensure the bank table exists
        cursor.execute('CREATE TABLE IF NOT EXISTS bank (user_id TEXT PRIMARY KEY, balance INTEGER DEFAULT 0)')
        conn.commit()

        # Check if user exists in bank, if not, create an account with 0 balance
        cursor.execute('SELECT balance FROM bank WHERE user_id = ?', (user_id,))
        row = cursor.fetchone()

        if row is None:
            cursor.execute('INSERT INTO bank (user_id, balance) VALUES (?, ?)', (user_id, 0))
            conn.commit()
            balance = 0
        else:
            balance = row[0]

        # Create embed with formatted balance
        embed = discord.Embed(
            title="🏦 Bank Account",
            description=f"💰 **Balance:** `{balance:,} coins`",
            color=discord.Color.blue()
        )
        embed.add_field(name="📌 Actions", value="➜ `/deposit <amount>` to deposit coins\n➜ `/withdraw <amount>` to withdraw coins", inline=False)

    except Exception as e:
        embed = discord.Embed(title="⚠️ Error", description="An error occurred while retrieving your balance.", color=discord.Color.red())
        print(f"[ERROR] Bank command failed: {e}")

    finally:
        conn.close()

    await interaction.followup.send(embed=embed)  # Use followup instead of response.send_messag
    
# Deposit command 
@bot.tree.command(name='deposit', description='Deposit money into your bank')
@app_commands.describe(amount='Amount to deposit')
async def deposit(interaction: discord.Interaction, amount: int):
    user_id = str(interaction.user.id)

    if amount <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Amount",
            description="Please enter a **valid amount greater than 0**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()

    try:
        # Ensure the bank table exists
        cursor.execute('CREATE TABLE IF NOT EXISTS bank (user_id TEXT PRIMARY KEY, balance INTEGER DEFAULT 0)')
        conn.commit()

        # Check if user exists in bank
        cursor.execute('SELECT balance FROM bank WHERE user_id = ?', (user_id,))
        row = cursor.fetchone()

        if row is None:
            # If user doesn't exist, create an entry with a balance of 0
            cursor.execute('INSERT INTO bank (user_id, balance) VALUES (?, ?)', (user_id, 0))
            conn.commit()
            current_balance = 0
        else:
            current_balance = row[0]

        # Deposit amount into bank
        new_balance = current_balance + amount
        cursor.execute('UPDATE bank SET balance = ? WHERE user_id = ?', (new_balance, user_id))
        conn.commit()

        embed = discord.Embed(
            title="✅ Deposit Successful",
            description=f"You have deposited **{amount:,} coins**.\n\n💰 **New Balance:** `{new_balance:,} coins`",
            color=discord.Color.green()
        )

    except Exception as e:
        embed = discord.Embed(
            title="⚠️ Error",
            description="An error occurred while processing your deposit.",
            color=discord.Color.red()
        )
        print(f"[ERROR] Deposit command failed: {e}")
    finally:
        conn.close()

    await interaction.response.send_message(embed=embed)    

# Withdraw command
@bot.tree.command(name='withdraw', description='Withdraw money from your bank')
@app_commands.describe(amount='Amount to withdraw')
async def withdraw(interaction: discord.Interaction, amount: int):
    user_id = str(interaction.user.id)

    if amount <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Amount",
            description="Please enter a **valid amount greater than 0**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()

    try:
        # Ensure the bank table exists
        cursor.execute('CREATE TABLE IF NOT EXISTS bank (user_id TEXT PRIMARY KEY, balance INTEGER DEFAULT 0)')
        cursor.execute('CREATE TABLE IF NOT EXISTS wallet (user_id TEXT PRIMARY KEY, balance INTEGER DEFAULT 0)')
        conn.commit()

        # Fetch user's bank balance
        cursor.execute('SELECT balance FROM bank WHERE user_id = ?', (user_id,))
        bank_row = cursor.fetchone()
        bank_balance = bank_row[0] if bank_row else 0

        # Check if user has enough in the bank
        if bank_balance < amount:
            embed = discord.Embed(
                title="❌ Withdrawal Failed",
                description=f"You **do not** have enough coins in your **bank** to withdraw.\n\n🏦 **Bank Balance:** `{bank_balance:,} coins`",
                color=discord.Color.red()
            )
        else:
            # Deduct from bank
            cursor.execute('UPDATE bank SET balance = balance - ? WHERE user_id = ?', (amount, user_id))

            # Add to wallet (if user doesn't exist, create entry)
            cursor.execute('INSERT INTO wallet (user_id, balance) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET balance = balance + ?',
                           (user_id, amount, amount))
            conn.commit()

            embed = discord.Embed(
                title="✅ Withdrawal Successful",
                description=f"🏦 You have withdrawn **{amount:,} coins** from your **bank**.",
                color=discord.Color.green()
            )

    except Exception as e:
        embed = discord.Embed(
            title="⚠️ Error",
            description="An error occurred while processing your withdrawal.",
            color=discord.Color.red()
        )
        print(f"[ERROR] Withdrawal command failed: {e}")
    finally:
        conn.close()

    await interaction.response.send_message(embed=embed) 
    

# --- USERINFO COMMAND ---
@bot.tree.command(name="userinfo", description="Get information about a user")
async def userinfo(interaction: discord.Interaction, member: discord.Member = None):
    try:
        member = member or interaction.user  # Defaults to the command sender

        embed = discord.Embed(
            title=f"👤 User Info - {member.name}",
            color=discord.Color.blue(),
            timestamp=interaction.created_at
        )

        embed.set_thumbnail(url=member.avatar.url if member.avatar else member.default_avatar.url)
        embed.add_field(name="🆔 User ID", value=f"`{member.id}`", inline=True)
        embed.add_field(name="📛 Nickname", value=f"`{member.nick}`" if member.nick else "None", inline=True)
        embed.add_field(name="📅 Account Created", value=f"<t:{int(member.created_at.timestamp())}:F>", inline=False)
        embed.add_field(name="📥 Joined Server", value=f"<t:{int(member.joined_at.timestamp())}:F>", inline=False)

        roles = ", ".join([role.mention for role in member.roles if role.name != "@everyone"])
        embed.add_field(name="🎭 Roles", value=roles if roles else "No roles", inline=False)

        embed.set_footer(text=f"Requested by {interaction.user.name}", icon_url=interaction.user.avatar.url)

        await interaction.response.send_message(embed=embed)

    except Exception as e:
        await interaction.response.send_message(f"⚠ An error occurred: `{str(e)}`", ephemeral=True)

# ssrver info command
@bot.tree.command(name="serverinfo", description="Get information about the server")
async def serverinfo(interaction: discord.Interaction):
    try:
        guild = interaction.guild

        # Ensure we fetch the full owner data
        owner = await guild.fetch_member(guild.owner_id)
        owner_display = f"{owner.mention}" if owner else "Unknown"

        embed = discord.Embed(
            title=f"🏰 Server Info - {guild.name}",
            color=discord.Color.green(),
            timestamp=interaction.created_at
        )

        embed.set_thumbnail(url=guild.icon.url if guild.icon else None)
        embed.add_field(name="🆔 Server ID", value=f"`{guild.id}`", inline=True)
        embed.add_field(name="👑 Owner", value=owner_display, inline=True)
        embed.add_field(name="📅 Created At", value=f"<t:{int(guild.created_at.timestamp())}:F>", inline=False)
        embed.add_field(name="👥 Total Members", value=f"`{guild.member_count}`", inline=True)
        embed.add_field(name="🎭 Roles", value=f"`{len(guild.roles)}`", inline=True)
        embed.add_field(name="📢 Channels", value=f"`{len(guild.channels)}`", inline=True)
        embed.add_field(name="🚀 Boost Level", value=f"`{guild.premium_tier}`", inline=True)
        embed.add_field(name="💎 Boosters", value=f"`{guild.premium_subscription_count}`", inline=True)

        embed.set_footer(text=f"Requested by {interaction.user.name}", icon_url=interaction.user.avatar.url)

        await interaction.response.send_message(embed=embed)

    except Exception as e:
        await interaction.response.send_message(f"⚠ An error occurred: `{str(e)}`", ephemeral=True)

# Add-coins command (owner only)
@bot.tree.command(name="add-coins", description="Add coins to a user's balance (Owner only)")
async def add_coins(interaction: discord.Interaction, user: discord.User, amount: int):
    # Check if the command user is the bot owner
    if interaction.user.id != BOT_OWNER_ID:
        embed = discord.Embed(
            title="🚫 Access Denied",
            description="Only the **bot owner** can use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    user_id = str(user.id)

    if amount <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Amount",
            description="Please enter an amount **greater than 0**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    try:
        # Ensure user has an account
        balance = get_balance(user_id)  
        if balance is None:
            balance = 0  # Default to 0 if user is not in the database

        update_balance(user_id, balance + amount)  # Update balance

        # Success embed
        embed = discord.Embed(
            title="✅ Coins Added",
            description=(
                f"💰 **{amount:,} coins** have been added to **{user.mention}**.\n"
                f"🆕 **New Balance:** `{balance + amount:,} coins`"
            ),
            color=discord.Color.green()
        )
        embed.set_footer(text=f"Added by {interaction.user.name}")

    except Exception as e:
        embed = discord.Embed(
            title="⚠️ Error",
            description="An error occurred while adding coins.",
            color=discord.Color.red()
        )
        print(f"[ERROR] Add Coins Command Failed: {e}")

    await interaction.response.send_message(embed=embed)

# Remove-coins command (owner only)

@bot.tree.command(name="remove-coins", description="Remove coins from a user's balance (Owner only)")
async def remove_coins(interaction: discord.Interaction, user: discord.User, amount: int):
    # Check if the command user is the bot owner
    if interaction.user.id != BOT_OWNER_ID:
        embed = discord.Embed(
            title="🚫 Access Denied",
            description="Only the **bot owner** can use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    user_id = str(user.id)

    if amount <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Amount",
            description="Please enter an amount **greater than 0**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    try:
        # Ensure user has an account
        balance = get_balance(user_id)  
        if balance is None:
            balance = 0  # Default to 0 if user is not in the database

        if balance < amount:
            embed = discord.Embed(
                title="⚠️ Insufficient Funds",
                description=f"**{user.mention}** does not have enough coins to remove.",
                color=discord.Color.red()
            )
        else:
            update_balance(user_id, balance - amount)  # Deduct coins
            embed = discord.Embed(
                title="✅ Coins Removed",
                description=(
                    f"💰 **{amount:,} coins** have been removed from **{user.mention}**.\n"
                    f"🆕 **New Balance:** `{balance - amount:,} coins`"
                ),
                color=discord.Color.orange()
            )
            embed.set_footer(text=f"Removed by {interaction.user.name}")

    except Exception as e:
        embed = discord.Embed(
            title="⚠️ Error",
            description="An error occurred while removing coins.",
            color=discord.Color.red()
        )
        print(f"[ERROR] Remove Coins Command Failed: {e}")

    await interaction.response.send_message(embed=embed)
    
# reset-balance command
@bot.tree.command(name="reset-balance", description="Reset a user's balance or bank balance (Owner only)")
@app_commands.describe(
    user="User whose balance will be reset",
    reset_type="Choose what to reset: balance, bank, or both"
)
@app_commands.choices(reset_type=[
    app_commands.Choice(name="Balance", value="balance"),
    app_commands.Choice(name="Bank Balance", value="bank"),
    app_commands.Choice(name="Both", value="both")
])
async def reset_balance(interaction: discord.Interaction, user: discord.User, reset_type: app_commands.Choice[str]):
    # Check if the command user is the bot owner
    if interaction.user.id != BOT_OWNER_ID:
        embed = discord.Embed(
            title="🚫 Access Denied",
            description="Only the **bot owner** can use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    user_id = str(user.id)

    try:
        # Check if user exists in database
        balance_exists = get_balance(user_id) is not None
        bank_exists = get_bank_balance(user_id) is not None
        
        if not balance_exists and not bank_exists:
            embed = discord.Embed(
                title="❌ User Not Found",
                description=f"{user.mention} does not have an economy account.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # Reset based on selection
        if reset_type.value in ["balance", "both"]:
            update_balance(user_id, 0)
        if reset_type.value in ["bank", "both"]:
            update_bank_balance(user_id, 0)

        # Success embed
        embed = discord.Embed(
            title="✅ Balance Reset",
            description=(
                f"🔄 **{reset_type.name}** has been reset for **{user.mention}**."
            ),
            color=discord.Color.green()
        )
        embed.set_footer(text=f"Reset by {interaction.user.name}")

    except Exception as e:
        embed = discord.Embed(
            title="⚠️ Error",
            description=f"An error occurred while resetting balance: `{str(e)}`",
            color=discord.Color.red()
        )
        print(f"[ERROR] Reset Balance Command Failed: {e}")

    await interaction.response.send_message(embed=embed)

# Kick command
@bot.tree.command(name='kick', description='Kick a user from the server')
@app_commands.describe(user='User to kick', reason='Reason for kicking the user')
async def kick(interaction: discord.Interaction, user: discord.Member, reason: str = "No reason provided"):
    # Check if the command user has permission
    if not interaction.user.guild_permissions.kick_members:
        embed = discord.Embed(
            title="🚫 Permission Denied",
            description="You do not have permission to kick members.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Check if the bot has permission to kick
    if not interaction.guild.me.guild_permissions.kick_members:
        embed = discord.Embed(
            title="⚠️ Missing Permissions",
            description="I do not have permission to kick members.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Prevent kicking the server owner or a higher-ranked user
    if user == interaction.guild.owner:
        embed = discord.Embed(
            title="❌ Cannot Kick",
            description="You cannot kick the server owner.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    if user.top_role >= interaction.user.top_role:
        embed = discord.Embed(
            title="⚠️ Cannot Kick",
            description="You cannot kick a member with an equal or higher role than yours.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    if user.top_role >= interaction.guild.me.top_role:
        embed = discord.Embed(
            title="⚠️ Cannot Kick",
            description="I cannot kick a member with a higher role than mine.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Attempt to kick the user
    try:
        await user.kick(reason=reason)
        embed = discord.Embed(
            title="✅ Kick Successful",
            description=f"👢 **{user.name}** has been kicked from the server.\n📌 **Reason:** {reason}",
            color=discord.Color.green()
        )
    except Exception as e:
        embed = discord.Embed(
            title="⚠️ Error",
            description=f"An error occurred while trying to kick **{user.name}**.\n```{str(e)}```",
            color=discord.Color.red()
        )

    await interaction.response.send_message(embed=embed)

# Ban command
@bot.tree.command(name='ban', description='Ban a user from the server')
@app_commands.describe(user='User to ban', reason='Reason for banning the user')
async def ban(interaction: discord.Interaction, user: discord.Member, reason: str = "No reason provided"):
    # Check if the command user has permission to ban
    if not interaction.user.guild_permissions.ban_members:
        embed = discord.Embed(
            title="🚫 Permission Denied",
            description="You do not have permission to ban members.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Check if the bot has permission to ban
    if not interaction.guild.me.guild_permissions.ban_members:
        embed = discord.Embed(
            title="⚠️ Missing Permissions",
            description="I do not have permission to ban members.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Prevent banning the server owner or a higher-ranked user
    if user == interaction.guild.owner:
        embed = discord.Embed(
            title="❌ Cannot Ban",
            description="You cannot ban the server owner.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    if user.top_role >= interaction.user.top_role:
        embed = discord.Embed(
            title="⚠️ Cannot Ban",
            description="You cannot ban a member with an equal or higher role than yours.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    if user.top_role >= interaction.guild.me.top_role:
        embed = discord.Embed(
            title="⚠️ Cannot Ban",
            description="I cannot ban a member with a higher role than mine.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Attempt to ban the user
    try:
        await user.ban(reason=reason)
        embed = discord.Embed(
            title="✅ Ban Successful",
            description=f"🔨 **{user.name}** has been banned from the server.\n📌 **Reason:** {reason}",
            color=discord.Color.dark_red()
        )
    except Exception as e:
        embed = discord.Embed(
            title="⚠️ Error",
            description=f"An error occurred while trying to ban **{user.name}**.\n```{str(e)}```",
            color=discord.Color.red()
        )

    await interaction.response.send_message(embed=embed)


# Define the help command using the command tree
@bot.tree.command(name='help', description='Displays the help information')
async def help_command(interaction: discord.Interaction):
    help_embed = discord.Embed(
        title="Help Command",
        description="Here are the available commands:",
        color=0x0099ff
    )
    
    help_embed.add_field(name='/help', value='Displays this help message', inline=False)
    help_embed.add_field(name='/ping', value='Check the bot\'s latency', inline=False)
    help_embed.add_field(name='/add-coins', value='Add coins to a user\'s balance', inline=False)
    help_embed.add_field(name='/balance', value='Check your balance', inline=False)
    help_embed.add_field(name='/ban', value='Ban a user from the server(Owner only)', inline=False)
    help_embed.add_field(name='/bank', value='Check your bank balance and manage your account', inline=False)
    help_embed.add_field(name='/beg', value='Beg for coins', inline=False)
    help_embed.add_field(name='/coinflip', value='Flip a coin to win or lose coins', inline=False)
    help_embed.add_field(name='/daily', value='Claim your daily reward', inline=False)
    help_embed.add_field(name='/deposit', value='Deposit money into your bank', inline=False)
    help_embed.add_field(name='/gamble', value='Gamble your coins', inline=False)
    help_embed.add_field(name='/kick', value='Kick a user from the server', inline=False)
    help_embed.add_field(name='/leaderboard', value='View the leaderboard', inline=False)
    help_embed.add_field(name='/ping', value='Displays the bot latency', inline=False)
    help_embed.add_field(name='/remove-coins', value='Remove coins from a user\'s balance(owner only)', inline=False)
    help_embed.add_field(name='/rob', value='Rob another user', inline=False)
    help_embed.add_field(name='/slots', value='Play slots to or lose coins', inline=False)
    help_embed.add_field(name='/transfer', value='Transfer coins to another user', inline=False)
    help_embed.add_field(name='/weekly', value='Claim your weekly reward', inline=False)
    help_embed.add_field(name='/withdraw', value='Withdraw money from your bank', inline=False)
    help_embed.add_field(name='/work', value='Earn money by working', inline=False)

    # Add more commands as needed

    help_embed.set_footer(text='Use these commands wisely!')

    await interaction.response.send_message(embed=help_embed)
    

# --- SYNC COMMAND (Only for you) ---
@bot.tree.command(name="sync", description="Sync bot commands dynamically")
async def sync(interaction: discord.Interaction):
    if interaction.user.id != 1000964742690652180:  # Replace with your Discord ID
        await interaction.response.send_message("❌ You do not have permission to use this command!", ephemeral=True)
        return
    try:
        synced = await bot.tree.sync()
        embed = discord.Embed(
            title="🔄 Command Sync",
            description=f"Successfully synced `{len(synced)}` commands!",
            color=discord.Color.green(),
            timestamp=interaction.created_at
        )
        embed.set_footer(text=f"Requested by {interaction.user.name}", icon_url=interaction.user.avatar.url)
        await interaction.response.send_message(embed=embed)
    except Exception as e:
        embed = discord.Embed(
            title="⚠ Error",
            description=f"An error occurred while syncing: `{str(e)}`",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

# --- AFK COMMAND ---
@bot.tree.command(name="afk", description="Set yourself as AFK")
async def afk(interaction: discord.Interaction, reason: str = None):
    global afk_users
    try:
        user = interaction.user
        afk_message = reason if reason else random.choice(funny_afk_messages)
        afk_users[user.id] = afk_message

        embed = discord.Embed(
            title="💤 AFK Mode Activated",
            description=f"{user.mention} is now AFK!",
            color=discord.Color.blue(),
            timestamp=interaction.created_at
        )
        embed.add_field(name="Reason", value=afk_message, inline=False)
        embed.set_footer(text="I'll let others know you're away!", icon_url=user.avatar.url)

        await interaction.response.send_message(embed=embed)
    except Exception as e:
        embed = discord.Embed(
            title="⚠ Error",
            description=f"An error occurred: `{str(e)}`",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)    
        
# Error handling for commands
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("You don't have the required permissions to use this command.")
    elif isinstance(error, commands.CommandNotFound):
        await ctx.send("Command not found.")
    else:
        await ctx.send("An error occurred while processing your command.")

@bot.event
async def on_ready():
    try:
        guild = discord.Object(id=1334506426760040549)  # Replace with your test server ID
        await bot.tree.sync(guild=guild)
        print(f"Synced commands for {guild.id}")
    except Exception as e:
        print(f"Error syncing commands: {e}")

@bot.event
async def on_command_error(ctx, error):
    """Handles command errors and logs them in a specific channel with an embed."""

    # Ignore command not found errors
    if isinstance(error, commands.CommandNotFound):
        return

    # Handle missing permissions
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You don't have the required permissions to use this command!", delete_after=5)
        return

    # Handle cooldown errors
    if isinstance(error, commands.CommandOnCooldown):
        await ctx.send(f"⏳ This command is on cooldown! Try again in {error.retry_after:.2f} seconds.", delete_after=5)
        return

    # Handle missing arguments
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("⚠️ Missing required arguments! Please check the command usage.", delete_after=5)
        return

    # Generate detailed traceback for unexpected errors
    error_traceback = "".join(traceback.format_exception(type(error), error, error.__traceback__))

    # Create an embed for the error log
    embed = discord.Embed(title="⚠️ Command Error Logged", color=discord.Color.red())
    embed.add_field(name="User", value=ctx.author.mention, inline=True)
    embed.add_field(name="Command", value=ctx.command.name if ctx.command else "Unknown", inline=True)
    embed.add_field(name="Error", value=f"`{error}`", inline=False)
    embed.add_field(name="Channel", value=ctx.channel.mention, inline=True)
    embed.add_field(name="Guild", value=ctx.guild.name, inline=True)
    embed.timestamp = discord.utils.utcnow()

    # Send error to the log channel
    log_channel = bot.get_channel(ERROR_LOG_CHANNEL_ID)
    if log_channel:
        await log_channel.send(embed=embed)

    # Log error details to a file for debugging
    logging.error(f"Command Error: {error_traceback}")

    # Inform the user about the error
    await ctx.send("❌ An unexpected error occurred! The issue has been logged.", delete_after=5)
    
@bot.event
async def on_ready():
    await bot.change_presence(
        status=discord.Status.idle
    )# Change to idle, dnd, or invisible if neede
    
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if message.mentions:
        for mention in message.mentions:
            if mention.id in afk_users:
                embed = discord.Embed(
                    title="💤 AFK Alert",
                    description=f"{mention.mention} is currently AFK!",
                    color=discord.Color.orange()
                )
                embed.add_field(name="Reason", value=afk_users[mention.id], inline=False)
                await message.channel.send(embed=embed)
    
    if message.author.id in afk_users:
        embed = discord.Embed(
            title="👋 Welcome Back!",
            description=f"{message.author.mention}, you are no longer AFK!",
            color=discord.Color.green()
        )
        del afk_users[message.author.id]
        await message.channel.send(embed=embed)
    
    await bot.process_commands(message)

# Sync slash commands on bot startup
@bot.event
async def on_ready():
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.streaming, name="watching awsome live", url="https://www.youtube.com/live/Qo01cVeaLFw?si=H0-H9C4q8hMInjCK"))
    print(f'Logged in as {bot.user}')
    try:
        synced = await bot.tree.sync()
        print(f'Synced {len(synced)} commands')
    except Exception as e:
        print(e)

# Run the bot with your token
bot.run('MTM0NDU5NTY0MDk4NTg0OTg3Nw.G-kTDq.jjyqUSvkEVaEqbZVuTruiyYnO5GyTX2aDFl-pU')

