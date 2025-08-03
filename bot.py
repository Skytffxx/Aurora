import discord
from discord import app_commands
from discord.ext import commands
import sqlite3
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv
import random
import asyncio
import logging
import time
import math
import requests
import traceback
import time

# Intents setup
intents = discord.Intents.default()
intents.presences = True
intents.message_content = True
intents.guilds = True

bot = commands.Bot(command_prefix='!', intents=intents)

# --- uptime ---

start_time = time.time()

# --- load .env ---

load_dotenv()

# --- Global Variables and Cooldowns ---

COOLDOWN_TIME = 60  # rob command (seconds)
BEG_COOLDOWN = 30
WORK_COOLDOWN = 30
CRIME_COOLDOWN = 30
crime_cooldowns = {}
rob_cooldowns = {}
beg_cooldowns = {}
work_cooldowns = {}
cooldowns = {"daily": {}, "weekly": {}}
jailed_users = {}
afk_users = {}

DAILY_COOLDOWN = timedelta(days=1)
WEEKLY_COOLDOWN = timedelta(weeks=1)

ERROR_LOG_CHANNEL_ID = int(os.getenv("ERROR_LOG_CHANNEL_ID"))
BOT_OWNER_ID = int(os.getenv("BOT_OWNER_ID"))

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

# ---------- DATABASE SETUP & HELPERS ----------
def setup_database():
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            balance INTEGER DEFAULT 0,
            last_daily INTEGER DEFAULT 0,
            last_weekly INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bank (
            user_id TEXT PRIMARY KEY,
            balance INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS wallet (
            user_id TEXT PRIMARY KEY,
            balance INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cooldowns (
            user_id INTEGER,
            command TEXT,
            last_used TIMESTAMP,
            PRIMARY KEY (user_id, command)
        )
    ''')
    conn.commit()
    conn.close()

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

def get_bank_balance(user_id):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute("SELECT balance FROM bank WHERE user_id = ?", (str(user_id),))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else 0

def update_bank_balance(user_id, new_balance):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO bank (user_id, balance) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET balance = ?",
        (str(user_id), new_balance, new_balance))
    conn.commit()
    conn.close()

def add_credits(user_id, amount):
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR IGNORE INTO users (user_id) VALUES (?)', (user_id,))
    cursor.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (amount, user_id))
    conn.commit()
    conn.close()

def get_leaderboard():
    conn = sqlite3.connect('economy.db')
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, balance FROM users ORDER BY balance DESC LIMIT 10')
    results = cursor.fetchall()
    conn.close()
    return results

def create_embed(title, description, color=discord.Color.blue()):
    return discord.Embed(title=title, description=description, color=color)

# ---------- ECONOMY/GAME COMMANDS ----------

@bot.tree.command(name="bank", description="Check your bank balance and manage your account")
async def bank(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    bank_balance = get_bank_balance(user_id)
    wallet_balance = get_balance(user_id)
    embed = discord.Embed(
        title="🏦 Your Bank Account",
        color=discord.Color.teal()
    )
    embed.add_field(name="Bank Balance", value=f"💰 `{bank_balance:,} coins`", inline=True)
    embed.add_field(name="Wallet Balance", value=f"👜 `{wallet_balance:,} coins`", inline=True)
    embed.set_footer(text="Use /deposit or /withdraw to move coins between wallet and bank.")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="deposit", description="Deposit coins from your wallet into your bank")
async def deposit(interaction: discord.Interaction, amount: int):
    user_id = str(interaction.user.id)
    wallet_balance = get_balance(user_id)
    if amount <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Amount",
            description="Enter an amount greater than 0.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    if wallet_balance < amount:
        embed = discord.Embed(
            title="❌ Not Enough Coins",
            description=f"You only have `{wallet_balance:,} coins` in your wallet.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    # Move coins from wallet to bank
    update_balance(user_id, wallet_balance - amount)
    bank_balance = get_bank_balance(user_id)
    update_bank_balance(user_id, bank_balance + amount)
    embed = discord.Embed(
        title="🏦 Deposit Successful",
        description=f"Deposited `{amount:,} coins` to your bank account.",
        color=discord.Color.green()
    )
    embed.add_field(name="New Bank Balance", value=f"`{get_bank_balance(user_id):,} coins`", inline=True)
    embed.add_field(name="New Wallet Balance", value=f"`{get_balance(user_id):,} coins`", inline=True)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="withdraw", description="Withdraw coins from your bank into your wallet")
async def withdraw(interaction: discord.Interaction, amount: int):
    user_id = str(interaction.user.id)
    bank_balance = get_bank_balance(user_id)
    if amount <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Amount",
            description="Enter an amount greater than 0.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    if bank_balance < amount:
        embed = discord.Embed(
            title="❌ Not Enough Coins",
            description=f"You only have `{bank_balance:,} coins` in your bank.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    # Move coins from bank to wallet
    update_bank_balance(user_id, bank_balance - amount)
    wallet_balance = get_balance(user_id)
    update_balance(user_id, wallet_balance + amount)
    embed = discord.Embed(
        title="🏧 Withdrawal Successful",
        description=f"Withdrew `{amount:,} coins` from your bank into your wallet.",
        color=discord.Color.green()
    )
    embed.add_field(name="New Bank Balance", value=f"`{get_bank_balance(user_id):,} coins`", inline=True)
    embed.add_field(name="New Wallet Balance", value=f"`{get_balance(user_id):,} coins`", inline=True)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="rob_bank", description="Attempt to rob another user's bank balance!")
async def rob_bank(interaction: discord.Interaction, target: discord.Member):
    user_id = interaction.user.id
    now = datetime.utcnow()
    if user_id in rob_cooldowns and rob_cooldowns[user_id] > now.timestamp():
        remaining = rob_cooldowns[user_id] - now.timestamp()
        minutes, seconds = divmod(int(remaining), 60)
        embed = create_embed("⏳ Cooldown Active!", f"You must wait {minutes}m {seconds}s before robbing again!", discord.Color.orange())
        return await interaction.response.send_message(embed=embed, ephemeral=True)
    if target == interaction.user or target.bot:
        embed = create_embed("❌ Invalid Target!", "You can't rob yourself or a bot.", discord.Color.red())
        return await interaction.response.send_message(embed=embed, ephemeral=True)
    target_bank_balance = get_bank_balance(target.id)
    if target_bank_balance < 100:
        embed = create_embed("💰 Not enough money to rob!", "This user has less than 100 credits in the bank.", discord.Color.orange())
        return await interaction.response.send_message(embed=embed, ephemeral=True)
    success_chance = random.randint(1, 100)
    if success_chance <= 40:
        steal_amount = random.randint(100, int(target_bank_balance * 0.4))
        update_bank_balance(target.id, target_bank_balance - steal_amount)
        update_balance(user_id, get_balance(user_id) + steal_amount)
        embed = create_embed(
            "💰 Bank Heist Successful!",
            f"You robbed **{steal_amount}** credits from {target.mention}'s bank! 🏦💸",
            discord.Color.green()
        )
        embed.set_footer(text="Better run before the cops arrive! 🚔")
    else:
        fine = random.randint(500, 1500)
        update_balance(user_id, max(0, get_balance(user_id) - fine))
        embed = create_embed(
            "🚨 Robbery Failed!",
            f"You got caught trying to rob {target.mention}! You were fined **{fine}** credits. 💀",
            discord.Color.red()
        )
        embed.set_footer(text="Better luck next time... or try being stealthier. 🕵️")
    rob_cooldowns[user_id] = (now + timedelta(minutes=5)).timestamp()
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name='crime', description='Commit a crime and see if you succeed or fail!')
async def crime(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    now = time.time()

    # Cooldown check
    if user_id in crime_cooldowns:
        time_passed = now - crime_cooldowns[user_id]
        if time_passed < CRIME_COOLDOWN:
            remaining = int(CRIME_COOLDOWN - time_passed)
            embed = discord.Embed(
                title="⏳ Crime Cooldown",
                description=f"Try again in **{remaining}** seconds.",
                color=discord.Color.orange()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

    # Check if user is in jail
    if user_id in jailed_users and datetime.utcnow() < jailed_users[user_id]:
        remaining_time = (jailed_users[user_id] - datetime.utcnow()).seconds // 60
        embed = discord.Embed(
            title="🚔 You're in Jail!",
            description=f"You can't commit crimes for another **{remaining_time}** minutes. Try bailing out!",
            color=discord.Color.red()
        )
        embed.set_footer(text="Use /bail to get out early.")
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    # Main crime logic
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
        if random.random() < 0.5:
            jailed_users[user_id] = datetime.utcnow() + timedelta(hours=1)
            embed.add_field(name="⛓️ Jailed!", value="You were caught and jailed for **1 hour**! Use `/bail` to get out early.", inline=False)

    embed.set_footer(text=f"Requested by {interaction.user.name}")
    await interaction.response.send_message(embed=embed)

    # Set cooldown after execution
    crime_cooldowns[user_id] = now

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
    update_balance(user_id, get_balance(user_id) - bail_cost)
    del jailed_users[user_id]
    embed = discord.Embed(
        title="✅ Bail Paid",
        description=f"You paid **{bail_cost:,} coins** and got out of jail early!",
        color=discord.Color.green()
    )
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="balance", description="Check your balance")
async def balance(interaction: discord.Interaction):
    user = interaction.user
    bal = get_balance(user.id)
    embed = discord.Embed(
        title="💰 Balance",
        description=f"**{user.name}**, you have **{bal:,} coins**!",
        color=discord.Color.green()
    )
    embed.set_thumbnail(url=user.avatar.url if user.avatar else discord.Embed.Empty)
    embed.set_footer(text="Keep earning and growing your wealth!")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="daily", description="Claim your daily reward!")
async def daily(interaction: discord.Interaction):
    user_id = interaction.user.id
    now = datetime.now()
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
    add_credits(user_id, 100)
    cooldowns["daily"][user_id] = now + DAILY_COOLDOWN
    embed = discord.Embed(
        title="🎁 Daily Reward",
        description="You have received your daily reward of **100 coins**! Come back tomorrow for more!",
        color=discord.Color.green()
    )
    embed.set_footer(text="Use this command once every 24 hours!")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="weekly", description="Claim your weekly reward!")
async def weekly(interaction: discord.Interaction):
    user_id = interaction.user.id
    now = datetime.now()
    expiration_time = cooldowns["weekly"].get(user_id)
    if expiration_time and now < expiration_time:
        remaining_time = expiration_time - now
        days, remainder = divmod(remaining_time.total_seconds(), 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes = remainder // 60
        embed = discord.Embed(
            title="⏳ Weekly Cooldown",
            description=f"You can claim your weekly reward again in **{int(days)} days, {int(hours)} hours, and {int(minutes)} minutes**.",
            color=discord.Color.orange()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    add_credits(user_id, 500)
    cooldowns["weekly"][user_id] = now + WEEKLY_COOLDOWN
    embed = discord.Embed(
        title="🎊 Weekly Reward",
        description="You have received your **weekly reward of 500 coins**! Come back next week for more!",
        color=discord.Color.gold()
    )
    embed.set_footer(text="Use this command once every 7 days!")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="work", description="Earn coins by working")
async def work(interaction: discord.Interaction):
    user_id = interaction.user.id
    current_time = time.time()
    if user_id in work_cooldowns:
        time_passed = current_time - work_cooldowns[user_id]
        if time_passed < WORK_COOLDOWN:
            remaining_time = math.ceil((WORK_COOLDOWN - time_passed))
            embed = create_embed("Work", f"You're tired! Try working again in **{remaining_time}** seconds.", discord.Color.orange())
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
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
    work_cooldowns[user_id] = current_time

@bot.tree.command(name="beg", description="Beg for coins")
async def beg(interaction: discord.Interaction):
    user_id = interaction.user.id
    current_time = time.time()
    if user_id in beg_cooldowns:
        time_passed = current_time - beg_cooldowns[user_id]
        if time_passed < BEG_COOLDOWN:
            remaining_time = math.ceil((BEG_COOLDOWN - time_passed))
            embed = create_embed("Beg", f"You're begging too much! Try again in **{remaining_time}** seconds.", discord.Color.orange())
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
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
    beg_cooldowns[user_id] = current_time

@bot.tree.command(name="rob", description="Rob another user")
async def rob(interaction: discord.Interaction, user: discord.User):
    user_id = interaction.user.id
    target_id = user.id
    current_time = time.time()
    if user_id in rob_cooldowns:
        time_passed = current_time - rob_cooldowns[user_id]
        if time_passed < COOLDOWN_TIME:
            remaining_time = math.ceil((COOLDOWN_TIME - time_passed))
            embed = create_embed("Rob", f"You're on cooldown! Try again in **{remaining_time}** second(s).", discord.Color.orange())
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
    if random.choice([True, False]):
        amount_stolen = random.randint(1, min(500, target_balance))
        update_balance(user_id, get_balance(user_id) + amount_stolen)
        update_balance(target_id, target_balance - amount_stolen)
        embed = create_embed("Rob", f"You robbed {user.name} and stole {amount_stolen} coins! 💰", discord.Color.green())
        await interaction.response.send_message(embed=embed)
    else:
        embed = create_embed("Rob", f"You got caught trying to rob {user.name} and failed! 🚔", discord.Color.red())
        await interaction.response.send_message(embed=embed)
    rob_cooldowns[user_id] = current_time

@bot.tree.command(name="slots", description="Play slots to win or lose coins")
async def slots(interaction: discord.Interaction, bet: int):
    user = interaction.user
    user_id = user.id
    balance = get_balance(user_id)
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
    rolling_slots = ["🎰", "🎰", "🎰"]
    rolling_embed = discord.Embed(
        title="🎰 Spinning the Slots...",
        description=f"`{' | '.join(rolling_slots)}`\nSpinning...",
        color=discord.Color.gold()
    )
    await interaction.response.send_message(embed=rolling_embed)
    await asyncio.sleep(2)
    slot_symbols = ['🍒', '🍋', '🍉', '🔔', '⭐', '7']
    slots = [random.choice(slot_symbols) for _ in range(3)]
    if slots[0] == slots[1] == slots[2]:
        winnings = bet * 3
        update_balance(user_id, balance + winnings)
        result_text = f"🎉 **JACKPOT!** 🎉\nYou won **{winnings:,} coins**!"
        result_color = discord.Color.green()
    elif slots[0] == slots[1] or slots[1] == slots[2] or slots[0] == slots[2]:
        winnings = int(bet * 1.5)
        update_balance(user_id, balance + winnings)
        result_text = f"⭐ **You matched two symbols!** ⭐\nYou won **{winnings:,} coins**!"
        result_color = discord.Color.blue()
    else:
        update_balance(user_id, balance - bet)
        result_text = f"❌ **You lost {bet:,} coins.** Better luck next time!"
        result_color = discord.Color.red()
    result_embed = discord.Embed(
        title="🎰 Slot Machine Results",
        description=f"`{' | '.join(slots)}`\n{result_text}\nYour new balance: **{get_balance(user_id):,} coins**.",
        color=result_color
    )
    result_embed.set_thumbnail(url=user.avatar.url if user.avatar else discord.Embed.Empty)
    await interaction.edit_original_response(embed=result_embed)

@bot.tree.command(name="gamble", description="Gamble your coins")
async def gamble(interaction: discord.Interaction, bet: int):
    user = interaction.user
    user_id = user.id
    balance = get_balance(user_id)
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
    rolling_embed = discord.Embed(
        title="🎲 Rolling the Dice...",
        description=f"Betting **{bet:,} coins**... Let's see if you win!",
        color=discord.Color.gold()
    )
    await interaction.response.send_message(embed=rolling_embed)
    await asyncio.sleep(2)
    if random.choice([True, False]):
        winnings = bet * 2
        update_balance(user_id, balance + winnings)
        result_text = f"🎉 **You won!** 🎉\nYou won **{winnings:,} coins**!"
        result_color = discord.Color.green()
    else:
        update_balance(user_id, balance - bet)
        result_text = f"❌ **You lost {bet:,} coins.** Better luck next time!"
        result_color = discord.Color.red()
    result_embed = discord.Embed(
        title="🎲 Gambling Results",
        description=f"{result_text}\nYour new balance: **{get_balance(user_id):,} coins**.",
        color=result_color
    )
    result_embed.set_thumbnail(url=user.avatar.url if user.avatar else discord.Embed.Empty)
    await interaction.edit_original_response(embed=result_embed)

@bot.tree.command(name="coinflip", description="Flip a coin to win or lose coins")
async def coinflip(interaction: discord.Interaction, bet: int, choice: str):
    user = interaction.user
    user_id = user.id
    balance = get_balance(user_id)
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
    rolling_embed = discord.Embed(
        title="🪙 Flipping the Coin...",
        description="The coin is in the air...",
        color=discord.Color.gold()
    )
    await interaction.response.send_message(embed=rolling_embed)
    await asyncio.sleep(2)
    flip = random.choice(['heads', 'tails'])
    if flip == choice:
        winnings = bet * 2
        update_balance(user_id, balance + winnings)
        result_text = f"🎉 **It's {flip}! You won {winnings:,} coins!**"
        result_color = discord.Color.green()
    else:
        update_balance(user_id, balance - bet)
        result_text = f"❌ **It's {flip}! You lost {bet:,} coins.** Better luck next time!"
        result_color = discord.Color.red()
    result_embed = discord.Embed(
        title="🪙 Coinflip Results",
        description=f"{result_text}\nYour new balance: **{get_balance(user_id):,} coins**.",
        color=result_color
    )
    result_embed.set_thumbnail(url=user.avatar.url if user.avatar else discord.Embed.Empty)
    await interaction.edit_original_response(embed=result_embed)

@bot.tree.command(name='transfer', description='Transfer coins to another user from your bank')
@app_commands.describe(user='User to transfer coins to', amount='Amount to transfer')
async def transfer(interaction: discord.Interaction, user: discord.User, amount: int):
    sender = interaction.user
    sender_id = str(sender.id)
    receiver_id = str(user.id)
    if sender_id == receiver_id:
        embed = discord.Embed(
            title="🚫 Invalid Transfer",
            description="You **cannot** transfer coins to yourself.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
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
        cursor.execute('CREATE TABLE IF NOT EXISTS bank (user_id TEXT PRIMARY KEY, balance INTEGER DEFAULT 0)')
        conn.commit()
        cursor.execute('SELECT balance FROM bank WHERE user_id = ?', (sender_id,))
        sender_row = cursor.fetchone()
        if sender_row is None:
            cursor.execute('INSERT INTO bank (user_id, balance) VALUES (?, ?)', (sender_id, 0))
            conn.commit()
            sender_balance = 0
        else:
            sender_balance = sender_row[0]
        if sender_balance < amount:
            embed = discord.Embed(
                title="❌ Transfer Failed",
                description=f"You **do not** have enough coins in your **bank** to transfer.\n\n💰 **Your Balance:** `{sender_balance:,} coins`",
                color=discord.Color.red()
            )
        else:
            cursor.execute('SELECT balance FROM bank WHERE user_id = ?', (receiver_id,))
            receiver_row = cursor.fetchone()
            if receiver_row is None:
                cursor.execute('INSERT INTO bank (user_id, balance) VALUES (?, ?)', (receiver_id, 0))
                conn.commit()
            cursor.execute('UPDATE bank SET balance = balance - ? WHERE user_id = ?', (amount, sender_id))
            cursor.execute('UPDATE bank SET balance = balance + ? WHERE user_id = ?', (amount, receiver_id))
            conn.commit()
            embed = discord.Embed(
                title="✅ Transfer Successful",
                description=f"You have transferred **{amount:,} coins** to **{user.name}**.",
                color=discord.Color.green()
            )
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
    embed.set_thumbnail(url="https://cdn-icons-png.flaticon.com/512/3135/3135715.png")
    medals = ["🥇", "🥈", "🥉"]
    leaderboard_text = ""
    for index, (user_id, balance) in enumerate(leaderboard_data[:10], start=1):
        user = bot.get_user(user_id) or await bot.fetch_user(user_id)
        username = user.name if user else f"Unknown User ({user_id})"
        medal = medals[index - 1] if index <= 3 else f"**#{index}**"
        leaderboard_text += f"{medal} **{username}** — `{balance:,} coins`\n"
    embed.add_field(name="🏅 Top Players", value=leaderboard_text, inline=False)
    embed.set_footer(text="Keep earning coins to climb the ranks! 💰")
    await interaction.response.send_message(embed=embed)

# --- Utility Commands ---

@bot.tree.command(name="uptime", description="Shows how long the bot has been running.")
async def uptime(interaction: discord.Interaction):
    now = time.time()
    uptime_seconds = int(now - start_time)

    days, remainder = divmod(uptime_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)

    uptime_str = (
        f"📆 **Days:** `{days}`\n"
        f"⏰ **Hours:** `{hours}`\n"
        f"🕒 **Minutes:** `{minutes}`\n"
        f"⏱ **Seconds:** `{seconds}`"
    )

    embed = discord.Embed(
        title="🟢 Bot Uptime",
        description="Here's how long I've been online:",
        color=discord.Color.blurple()
    )
    embed.add_field(name="⏳ Uptime Duration", value=uptime_str, inline=False)
    embed.set_thumbnail(url="https://em-content.zobj.net/thumbs/120/twitter/322/alarm-clock_23f0.png")
    embed.set_footer(text="🔌 Powered on and ready to go!")

    await interaction.response.send_message(embed=embed)

@bot.tree.command(name='help', description='Show all bot commands and info')
async def help_command(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🤖 Bot Help",
        description="Click a button below to view help for each category!",
        color=discord.Color.blurple()
    )
    await interaction.response.send_message(embed=embed, view=HelpView(), ephemeral=True)

@bot.tree.command(name="convert", description="Convert length, mass, temperature, and currency.")
@app_commands.describe(
    category="Select a category",
    value="Enter the value to convert",
    from_unit="Enter the unit to convert from",
    to_unit="Enter the unit to convert to"
)
@app_commands.choices(
    category=[
        app_commands.Choice(name="📏 Length", value="length"),
        app_commands.Choice(name="⚖️ Mass", value="mass"),
        app_commands.Choice(name="🌡️ Temperature", value="temperature"),
        app_commands.Choice(name="💰 Currency", value="currency")
    ]
)
async def convert(interaction: discord.Interaction, category: app_commands.Choice[str], value: float, from_unit: str, to_unit: str):
    try:
        category_colors = {
            "length": discord.Color.green(),
            "mass": discord.Color.orange(),
            "temperature": discord.Color.red(),
            "currency": discord.Color.gold()
        }
        conversions = {
            "length": {
                "meters": 1, "kilometers": 0.001, "centimeters": 100, "millimeters": 1000,
                "inches": 39.3701, "feet": 3.28084, "yards": 1.09361, "miles": 0.000621371
            },
            "mass": {
                "grams": 1, "kilograms": 0.001, "milligrams": 1000, "pounds": 0.00220462,
                "ounces": 0.035274, "tons": 0.000001
            }
        }
        temp_conversions = {
            ("celsius", "fahrenheit"): lambda x: (x * 9/5) + 32,
            ("celsius", "kelvin"): lambda x: x + 273.15,
            ("fahrenheit", "celsius"): lambda x: (x - 32) * 5/9,
            ("fahrenheit", "kelvin"): lambda x: (x - 32) * 5/9 + 273.15,
            ("kelvin", "celsius"): lambda x: x - 273.15,
            ("kelvin", "fahrenheit"): lambda x: (x - 273.15) * 9/5 + 32
        }
        category = category.value
        from_unit = from_unit.lower()
        to_unit = to_unit.lower()
        if category in ["length", "mass"]:
            if from_unit not in conversions[category] or to_unit not in conversions[category]:
                raise ValueError(f"Invalid units for {category}. Check available units.")
            result = (value / conversions[category][from_unit]) * conversions[category][to_unit]
        elif category == "temperature":
            if (from_unit, to_unit) not in temp_conversions:
                raise ValueError("Invalid temperature units. Use: Celsius, Fahrenheit, Kelvin.")
            result = temp_conversions[(from_unit, to_unit)](value)
        elif category == "currency":
            try:
                api_key = "bf5eebd4e85007c3f1c6479a"  # Replace with your key
                url = f"https://v6.exchangerate-api.com/v6/{api_key}/pair/{from_unit.upper()}/{to_unit.upper()}/{value}"
                response = requests.get(url).json()
                if "conversion_result" not in response:
                    raise ValueError("Invalid currency codes or API issue.")
                result = response["conversion_result"]
                currency_flags = {
                    "USD": "🇺🇸", "EUR": "🇪🇺", "GBP": "🇬🇧", "JPY": "🇯🇵", "AUD": "🇦🇺",
                    "CAD": "🇨🇦", "CHF": "🇨🇭", "CNY": "🇨🇳", "INR": "🇮🇳", "BRL": "🇧🇷"
                }
                from_flag = currency_flags.get(from_unit.upper(), "💱")
                to_flag = currency_flags.get(to_unit.upper(), "💱")
                from_unit = f"{from_flag} {from_unit.upper()}"
                to_unit = f"{to_flag} {to_unit.upper()}"
            except Exception:
                raise ValueError("Currency conversion failed. Please try again later.")
        embed = discord.Embed(
            title="✨ Conversion Result",
            description=f"**{interaction.user.name}, here is your conversion:**",
            color=category_colors.get(category, discord.Color.blue())
        )
        embed.add_field(name="📌 Category", value=f"**{category.capitalize()}**", inline=False)
        embed.add_field(name="🔢 Input", value=f"`{value} {from_unit}`", inline=True)
        embed.add_field(name="📈 Output", value=f"`{result:.4f} {to_unit}`", inline=True)
        if category == "currency":
            embed.set_footer(text="Powered by ExchangeRate-API for live currency rates.")
        await interaction.response.send_message(embed=embed)
    except ValueError as e:
        error_embed = discord.Embed(
            title="❌ Conversion Error",
            description=f"**{e}**",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=error_embed, ephemeral=True)

@bot.tree.command(name="userinfo", description="Get information about a user")
async def userinfo(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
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

@bot.tree.command(name="serverinfo", description="Get information about the server")
async def serverinfo(interaction: discord.Interaction):
    guild = interaction.guild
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

@bot.tree.command(name='ping', description='Displays the bot latency')
async def ping_command(interaction: discord.Interaction):
    latency = round(bot.latency * 1000)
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

@bot.tree.command(name="afk", description="Set yourself as AFK")
async def afk(interaction: discord.Interaction, reason: str = None):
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

# --- Moderation Commands ---

@bot.tree.command(name='kick', description='Kick a user from the server')
@app_commands.describe(user='User to kick', reason='Reason for kicking the user')
async def kick(interaction: discord.Interaction, user: discord.Member, reason: str = "No reason provided"):
    if not interaction.user.guild_permissions.kick_members:
        embed = discord.Embed(
            title="🚫 Permission Denied",
            description="You do not have permission to kick members.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    if not interaction.guild.me.guild_permissions.kick_members:
        embed = discord.Embed(
            title="⚠️ Missing Permissions",
            description="I do not have permission to kick members.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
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

@bot.tree.command(name='ban', description='Ban a user from the server')
@app_commands.describe(user='User to ban', reason='Reason for banning the user')
async def ban(interaction: discord.Interaction, user: discord.Member, reason: str = "No reason provided"):
    if not interaction.user.guild_permissions.ban_members:
        embed = discord.Embed(
            title="🚫 Permission Denied",
            description="You do not have permission to ban members.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    if not interaction.guild.me.guild_permissions.ban_members:
        embed = discord.Embed(
            title="⚠️ Missing Permissions",
            description="I do not have permission to ban members.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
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

# --- Admin Commands (Owner Only) ---

@bot.tree.command(name="add-coins", description="Add coins to a user's balance (Owner only)")
async def add_coins(interaction: discord.Interaction, user: discord.User, amount: int):
    if interaction.user.id != BOT_OWNER_ID:
        embed = discord.Embed(
            title="🚫 Access Denied",
            description="Only the **bot owner** can use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    user_id = user.id
    if amount <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Amount",
            description="Please enter an amount **greater than 0**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    balance = get_balance(user_id)
    update_balance(user_id, balance + amount)
    embed = discord.Embed(
        title="✅ Coins Added",
        description=(
            f"💰 **{amount:,} coins** have been added to **{user.mention}**.\n"
            f"🆕 **New Balance:** `{balance + amount:,} coins`"
        ),
        color=discord.Color.green()
    )
    embed.set_footer(text=f"Added by {interaction.user.name}")
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="remove-coins", description="Remove coins from a user's balance (Owner only)")
async def remove_coins(interaction: discord.Interaction, user: discord.User, amount: int):
    if interaction.user.id != BOT_OWNER_ID:
        embed = discord.Embed(
            title="🚫 Access Denied",
            description="Only the **bot owner** can use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    user_id = user.id
    if amount <= 0:
        embed = discord.Embed(
            title="🚫 Invalid Amount",
            description="Please enter an amount **greater than 0**.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    balance = get_balance(user_id)
    if balance < amount:
        embed = discord.Embed(
            title="⚠️ Insufficient Funds",
            description=f"**{user.mention}** does not have enough coins to remove.",
            color=discord.Color.red()
        )
    else:
        update_balance(user_id, balance - amount)
        embed = discord.Embed(
            title="✅ Coins Removed",
            description=(
                f"💰 **{amount:,} coins** have been removed from **{user.mention}**.\n"
                f"🆕 **New Balance:** `{balance - amount:,} coins`"
            ),
            color=discord.Color.orange()
        )
        embed.set_footer(text=f"Removed by {interaction.user.name}")
    await interaction.response.send_message(embed=embed, ephemeral=True)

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
    if interaction.user.id != BOT_OWNER_ID:
        embed = discord.Embed(
            title="🚫 Access Denied",
            description="Only the **bot owner** can use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    user_id = user.id
    try:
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
        if reset_type.value in ["balance", "both"]:
            update_balance(user_id, 0)
        if reset_type.value in ["bank", "both"]:
            update_bank_balance(user_id, 0)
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
    await interaction.response.send_message(embed=embed, ephemeral=True)
    
@bot.tree.command(name="sync", description="Sync bot commands dynamically")
async def sync(interaction: discord.Interaction):
    if interaction.user.id != BOT_OWNER_ID:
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
        
# --- help button ---

class HelpView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Economy & Fun", style=discord.ButtonStyle.primary, custom_id="help_economy_fun")
    async def economy_fun(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="💸 Economy & Fun Commands",
            color=discord.Color.blurple(),
            description=(
                "**/balance** — Show your wallet balance\n"
                "**/bank** — Show your bank balance\n"
                "**/deposit <amount>** — Deposit coins to bank\n"
                "**/withdraw <amount>** — Withdraw coins from bank\n"
                "**/transfer <user> <amount>** — Send bank coins to someone\n"
                "**/work** — Work for coins (30s cooldown)\n"
                "**/beg** — Beg for coins (30s cooldown)\n"
                "**/crime** — Risky crime for coins (30s cooldown, jail chance)\n"
                "**/bail** — Pay to leave jail early\n"
                "**/rob <user>** — Rob a user's wallet (60s cooldown)\n"
                "**/rob_bank <user>** — Rob a bank (5min cooldown, min 100 bank)\n"
                "**/slots <bet>** — Slot machine (win/lose coins)\n"
                "**/gamble <bet>** — Double or nothing\n"
                "**/coinflip <bet> <heads/tails>** — Bet on a coin flip\n"
                "**/daily** — Daily reward (24h)\n"
                "**/weekly** — Weekly reward (7d)\n"
                "**/leaderboard** — Top 10 richest users\n"
            )
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Admin & Mod", style=discord.ButtonStyle.green, custom_id="help_admin_mod")
    async def admin_mod(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="🛠️ Admin & Moderation",
            color=discord.Color.green(),
            description=(
                "**Admin (Owner only):**\n"
                "- **/add-coins <user> <amount>** — Add coins to a user\n"
                "- **/remove-coins <user> <amount>** — Remove user coins\n"
                "- **/reset-balance <user> <balance/bank/both>** — Reset user's balance/bank\n"
                "- **/sync** — Sync bot commands with Discord\n\n"
                "**Moderation:**\n"
                "- **/kick <user> [reason]** — Kick a user (requires permission)\n"
                "- **/ban <user> [reason]** — Ban a user (requires permission)\n"
            )
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Utility & Info", style=discord.ButtonStyle.blurple, custom_id="help_utility_info")
    async def utility_info(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="🧰 Utility & Info",
            color=discord.Color.blue(),
            description=(
                "**/userinfo [user]** — Info on a user\n"
                "**/serverinfo** — Info on this server\n"
                "**/ping** — Bot latency\n"
                "**/help** — This help message\n"
                "**/afk [reason]** — Set yourself AFK (shows on mention)\n"
                "**/uptime** — Shows how long the bot has been running.\n"
            )
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Converter", style=discord.ButtonStyle.red, custom_id="help_converter")
    async def converter(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="🔄 Converter",
            color=discord.Color.red(),
            description=(
                "**/convert <category> <value> <from_unit> <to_unit>** — Convert between units or currency\n"
                "- Examples:\n"
                "  `/convert Length 100 meters feet`\n"
                "  `/convert Temperature 32 celsius fahrenheit`\n"
                "  `/convert Currency 10 usd eur`\n"
            )
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Cooldowns", style=discord.ButtonStyle.gray, custom_id="help_cooldown")
    async def cooldown(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="⏳ Cooldowns & System",
            color=discord.Color.dark_gray(),
            description=(
                "- `/rob` 60s | `/rob_bank` 5min | `/crime` 30s | `/work` 30s | `/beg` 30s\n"
                "- `/daily` 24h | `/weekly` 7d\n"
                "• Commands you don't have permission for won't show or will give an error.\n"
                "• For more details, use `/help` or contact the owner.\n"
            )
        )
        await interaction.response.edit_message(embed=embed, view=self)

# --- on_message event for AFK notifications ---
@bot.event
async def on_message(message):
    if message.author.bot:
        return
    if message.mentions:
        for mention in message.mentions:
            if mention.id in afk_users:
                embed = create_embed("💤 AFK Alert", f"{mention.mention} is currently AFK!", discord.Color.orange())
                embed.add_field(name="Reason", value=afk_users[mention.id], inline=False)
                await message.channel.send(embed=embed)
    if message.author.id in afk_users:
        embed = create_embed("👋 Welcome Back!", f"{message.author.mention}, you are no longer AFK!", discord.Color.green())
        del afk_users[message.author.id]
        await message.channel.send(embed=embed)
    await bot.process_commands(message)

# --- on_ready: Sync + Status ---
@bot.event
async def on_ready():
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.streaming, name="watching awesome live", url="https://www.youtube.com/live/Qo01cVeaLFw?si=H0-H9C4q8hMInjCK"))
    print(f'Logged in as {bot.user}')
    try:
        synced = await bot.tree.sync()
        print(f'Synced {len(synced)} commands')
    except Exception as e:
        print(e)

# --- MAIN ---
if __name__ == "__main__":
    load_dotenv()
    setup_database()
    bot.run(os.getenv("BOT_TOKEN"))