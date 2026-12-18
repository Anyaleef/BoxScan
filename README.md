# BoxScan 1.5.2

## Startup updates for ZIP installations

After the initial setup, run Start-BoxScan.cmd to check the public Anyaleef/BoxScan main branch before launching the clipboard bot. It downloads and runs new application code from that branch. Use Telegram-Clipboard.cmd to skip updates. Local source edits, changed dependencies or a new module layout stop automatic updates. Git checkouts use git pull --ff-only instead. No local files are pushed. Use /show to see the full draft after a one-line /set confirmation.

Private Windows inventory assistant. Send one box per album to a dedicated Telegram bot. Ollama, RapidOCR and ZXing run on the PC. Telegram handles messages and photos. Google sync is optional.

## Where the data lives

The folder can stay in Downloads. Keep a backup of Inventory. Use a desktop shortcut to Start-BoxScan.cmd. To relocate, stop the bot, copy the whole folder including .private and Inventory to a private local directory outside cloud sync, and rebuild the virtual environment in the new directory with Telegram.cmd if necessary. Keep the original until the new copy works. Never run both copies.

Use /sync once after upgrading to 1.5.2. The first tab is managed by BoxScan. It moves existing columns into the new order, freezes the product name and headings, hides the ID at the end and adds links to the Drive folder and JSON. Existing Drive product folders are renamed in place. Local inventory directories keep stable IDs. Use /excel for a fresh local snapshot. Old exports do not change.

## Upgrade from 1.4

Stop the old process with Ctrl+C. Back up Inventory outside the project. Copy the contents of the new BoxScan folder into the existing folder next to bot.py. Keep Inventory and .venv. Alternatively copy your Inventory into a fresh clone. Never copy .venv between directories. The owner pairing and existing records are inside Inventory.

## Connect Google once on the Windows PC

1. In [Google Cloud](https://console.cloud.google.com/projectcreate) create a personal project. Enable [Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com) and [Sheets API](https://console.cloud.google.com/apis/library/sheets.googleapis.com) in that same project.
2. In [Google Auth Platform](https://console.cloud.google.com/auth/overview) configure BoxScan, choose External for a personal account and enter your support and contact email. In Audience add the storage Gmail address as a test user. Under Data Access select only `https://www.googleapis.com/auth/drive.file`.
3. Under [Clients](https://console.cloud.google.com/auth/clients) create an OAuth client of type Desktop app. Download its JSON outside this folder. Keep it private. Do not use a service account.
4. Run Connect-Google.cmd. Supply the path to that JSON and type the intended storage email. Select the same account in the browser. BoxScan checks the selected account before uploads. Sign-in remains on this PC in .private/google.json, which contains sensitive OAuth credentials. Protect the Windows account. Run setup again if consent expires. Do not send secrets through chat.
5. Start Telegram-Clipboard.cmd, copy the bot token, then press Enter. Send /cloud and /sync. A successful sync returns the Sheet URL. Look for BoxScan in My Drive. Check that one approved item has a photo folder, record.json and one row. Repeating /sync should keep one row.
6. Keep the first sheet, hidden Item ID column and headers intact. Treat the sheet as a mirror. Re-sync replaces matching rows from the PC. Local edits in Sheets do not flow back to the bot. Avoid running two bot processes. Drive deletion does not delete local data. There is no automatic cloud deletion. Google sync includes approved JSON, including diagnostics, OCR text and serial numbers if present.

## Use

For a fresh install use 64-bit Python 3.11 to 3.13 with the Windows launcher and Ollama with qwen3-vl:8b. Run Connect-Google.cmd or Telegram.cmd for dependencies. Pair a new dedicated BotFather bot in private chat using the printed one-time command. Never share the token. Use Telegram-Clipboard.cmd for subsequent starts. Keep the computer awake. The bot has one paired owner.

Send one album of JPG, PNG or WebP images under 20 MB each. Send as files to retain quality. Use /scan, /show and /set color White. Use /set sku - to clear a field. Use /cancel to discard a draft. Use /save to approve locally and attempt sync for that product. Use /sync to upload all approved records or retry after failure. Use /excel for a local snapshot. Start.cmd is the separate local scanner and its unapproved Results are never uploaded.

## Git

Only source, launchers, tests and documentation belong in the repository. Keep credentials, owner state, inventory, generated sheets and photos on the PC. Review git status before committing. Run python -m unittest -v for the simulated Google tests.
