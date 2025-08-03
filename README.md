# Discord Economy Bot

A feature-rich Discord bot with an economy system, utility commands, moderation tools, and a built-in converter.  
Built with [discord.py](https://github.com/Rapptz/discord.py).

---

## Features

### 💸 Economy & Fun
- `/balance` — Check your wallet balance.
- `/bank` — Check your bank balance.
- `/deposit <amount>` — Deposit coins into your bank.
- `/withdraw <amount>` — Withdraw coins from your bank.
- `/transfer <user> <amount>` — Send coins to another user.
- `/work`, `/beg`, `/crime` — Earn coins in various ways (with cooldowns and risk).
- `/rob <user>`, `/rob_bank <user>` — Attempt to steal from others (with risk and cooldowns).
- `/slots <bet>`, `/gamble <bet>`, `/coinflip <bet> <heads/tails>` — Gamble your coins.
- `/daily`, `/weekly` — Collect rewards.
- `/leaderboard` — View the richest users.

### 🛠️ Admin & Moderation
- `/add-coins <user> <amount>` — Grant coins (owner).
- `/remove-coins <user> <amount>` — Remove coins (owner).
- `/reset-balance <user> <type>` — Reset balances (owner).
- `/sync` — Sync bot commands (owner).
- `/kick`, `/ban` — Moderation tools.

### 🧰 Utility & Info
- `/userinfo [user]` — See user info.
- `/serverinfo` — See server info.
- `/ping` — Bot latency.
- `/afk [reason]` — Set AFK notice.

### 🔄 Converter
- `/convert <category> <value> <from_unit> <to_unit>`  
  Convert between units of length, mass, temperature, or currency (uses live rates).

---

## Cooldowns

- `/rob` 60s | `/rob_bank` 5min | `/crime` 30s  
- `/work` 30s | `/beg` 30s | `/daily` 24h | `/weekly` 7d  
(You’ll see a message if you’re on cooldown.)

---

## Getting Started

1. **Clone the repo:**
    ```bash
    git clone https://github.com/Skytffxx/Aurora-test.git
    cd Aurora-test
    ```

2. **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

3. **Configure your bot:**
    - Rename `.env.example` to `.env` and add your Discord bot token and any API keys.

4. **Run the bot:**
    ```bash
    python main.py
    ```

---

## Configuration

- Uses `.env` for sensitive keys.
- Requires a Discord bot token.
- For currency conversion, you may need a free [ExchangeRate-API](https://www.exchangerate-api.com/) key.

---

## Contribution

Contributions, issues and feature requests are welcome!  
Feel free to open a [pull request](https://github.com/Skytffxx/your-bot-repo/pulls) or [issue](https://github.com/Skytffxx/Aurora-test/issues).

---

## License

This project is licensed under the MIT License.