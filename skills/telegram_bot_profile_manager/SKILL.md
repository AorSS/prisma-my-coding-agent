---
name: telegram_bot_profile_manager
description: Inspect and update Telegram Bot Account Display Name (setMyName), Description (setMyDescription), Short Bio (setMyShortDescription), and channel bindings cleanly for 1-on-1 private bots and group chats.
---

# Telegram Bot Profile & Display Name Manager Skill

Use this skill whenever the user wants to **rename a Telegram bot**, change what appears at the top of a **1-on-1 private Telegram chat**, update a bot's description/bio, or inspect a bot's live Telegram profile.

## Key Rule: Private 1-on-1 Chat vs Group Chat
- In a **1-on-1 private Telegram chat**, the name shown at the top of the chat is the **Telegram Bot Account Display Name** (`setMyName`), NOT a group chat title (`setChatTitle` only works in groups/supergroups where the bot is admin).
- Always use `telegram_action(action="set_bot_name", title="<New Name>")` to change the display name shown at the top of a 1-on-1 Telegram bot chat!

## 1. Built-in Tool Workflow (Recommended — Fastest)
1. **Inspect current bot profile**:
   `telegram_action(action="get_bot_profile", bot_name="tg_<profile>")`
   *(Returns `@username`, `name`, `description`, `short_description` via Telegram `getMe`, `getMyName`, `getMyDescription`, `getMyShortDescription`.)*
2. **Update Bot Display Name (Top of 1-on-1 Chat)**:
   `telegram_action(action="set_bot_name", bot_name="tg_<profile>", title="<New Display Name>")`
3. **Update Bot Description ("What can this bot do?")**:
   `telegram_action(action="set_bot_description", bot_name="tg_<profile>", text="<Description up to 512 chars>")`
4. **Update Bot Short Bio ("About" on profile)**:
   `telegram_action(action="set_bot_short_description", bot_name="tg_<profile>", text="<Short bio up to 120 chars>")`
5. **Rename Group Chat Title (Groups/Supergroups only)**:
   `telegram_action(action="rename_room", bot_name="tg_<profile>", title="<New Title>")`
   *(In 1-on-1 private chats, `rename_room` automatically updates BOTH the Prisma session title AND the Bot Display Name via `setMyName`.)*

## 2. Bundled Python CLI Script (Alternative / Batch Mode)
This skill includes an executable helper script at `skills/telegram_bot_profile_manager/scripts/tg_profile_cli.py`:
- Inspect a channel from `config.yaml`:
  `python3 skills/telegram_bot_profile_manager/scripts/tg_profile_cli.py inspect --channel tg_prisma`
- Update Display Name directly:
  `python3 skills/telegram_bot_profile_manager/scripts/tg_profile_cli.py set-name --channel tg_prisma --name "Prisma Assistant"`
- Update Bio / Description:
  `python3 skills/telegram_bot_profile_manager/scripts/tg_profile_cli.py set-bio --channel tg_prisma --text "My personal AI coding agent"`
