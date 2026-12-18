# BoxScan 1.6

Run **Start-BoxScan.cmd** on Windows. It starts the Telegram bot and checks GitHub for code updates. For an upgrade, stop the old bot and extract the release files alongside bot.py. Keep your .private and Inventory folders. On extracted installations, BoxScan archives the four recognized legacy launchers as text under .private/legacy-launchers. Old launcher files remain on GitHub so the previous updater can upgrade.

## Sign in once

Copy just the bot token from BotFather and press Enter in the terminal. BoxScan verifies it with Telegram, then saves it encrypted using Windows DPAPI in .private/telegram.dpapi. Clear the clipboard after signing in. Use the same Windows account on the same PC. Programs running as you can decrypt this file. Keep the whole .private folder private. Type ONCE instead of pressing Enter to skip saving for this session.

Optional commands in Command Prompt from the BoxScan folder

- `Start-BoxScan.cmd --reset-token` replaces the saved token after validation.
- `Start-BoxScan.cmd --forget-token` removes the saved token and exits. Pairing and inventory stay in place.
- `Start-BoxScan.cmd --google` sets up Google.
- `Start-BoxScan.cmd --local` opens the local scanner.

## Startup updates for ZIP installations

The launcher downloads and runs updated application code from Anyaleef/BoxScan on main. Local source edits, changed dependencies or a new module layout stop automatic updates. Git checkouts use git pull --ff-only instead. No local files are pushed. Use /show to see the full draft after a one-line /set confirmation.

Private Windows inventory assistant. Send one box per album to a dedicated Telegram bot. Ollama, RapidOCR and ZXing run on the PC. Telegram handles messages and photos. Google sync is optional.

## Where the data lives

Keep a backup of Inventory. Use a desktop shortcut to Start-BoxScan.cmd. To relocate, stop the bot, copy the whole folder including .private and Inventory to a private local directory outside cloud sync, and rebuild the virtual environment in the new directory with Start-BoxScan.cmd if necessary. Keep the original until the new copy works. Never run both copies.

Use /sync once when upgrading from 1.5. The first tab is managed by BoxScan. It moves existing columns into the new order, freezes the product name and headings, hides the ID at the end and adds links to the Drive folder and JSON. Existing Drive product folders are renamed in place. Local inventory directories keep stable IDs. Use /excel for a fresh local snapshot. Old exports do not change.

## Upgrade from 1.4

Stop the old process with Ctrl+C. Back up Inventory outside the project. Copy the contents of the new BoxScan folder into the existing folder next to bot.py. Keep Inventory and .venv. Alternatively copy your Inventory into a fresh clone. Never copy .venv between directories. The owner pairing and existing records are inside Inventory.

## Connect Google once on the Windows PC

1. In [Google Cloud](https://console.cloud.google.com/projectcreate) create a personal project. Enable [Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com) and [Sheets API](https://console.cloud.google.com/apis/library/sheets.googleapis.com) in that same project.
2. In [Google Auth Platform](https://console.cloud.google.com/auth/overview) configure BoxScan, choose External for a personal account and enter your support and contact email. In Audience add the storage Gmail address as a test user. Under Data Access select only `https://www.googleapis.com/auth/drive.file`.
3. Under [Clients](https://console.cloud.google.com/auth/clients) create an OAuth client of type Desktop app. Download its JSON outside this folder. Keep it private. Do not use a service account.
4. Run `Start-BoxScan.cmd --google`. Supply the path to that JSON and type the intended storage email. Select the same account in the browser. BoxScan checks the selected account before uploads. Sign-in remains on this PC in .private/google.json, which contains sensitive OAuth credentials. Protect the Windows account. Run setup again if consent expires. Do not send secrets through chat.
5. Run Start-BoxScan.cmd and sign in if prompted. Send /cloud and /sync. A successful sync returns the Sheet URL. Look for BoxScan in My Drive. Check that one approved item has a photo folder, record.json and one row. Repeating /sync should keep one row.
6. Keep the first sheet, hidden Item ID column and headers intact. Treat the sheet as a mirror. Re-sync replaces matching rows from the PC. Local edits in Sheets do not flow back to the bot. Avoid running two bot processes. Drive deletion does not delete local data. There is no automatic cloud deletion. Google sync includes approved JSON, including diagnostics, OCR text and serial numbers if present.

## Use

For a fresh install use 64-bit Python 3.11 to 3.13 with the Windows launcher and Ollama with qwen3-vl:8b. The launcher installs dependencies on first use. Pair a new dedicated BotFather bot in private chat using the printed one-time command. Never share the token. Keep the computer awake. The bot has one paired owner.

Send one album of JPG, PNG or WebP images under 20 MB each. Send as files to retain quality. Use /scan, /show and /set color White. Use /set sku - to clear a field. Use /cancel to discard a draft. Use /save to approve locally and attempt sync for that product. Use /sync to upload all approved records or retry after failure. Use /excel for a local snapshot. The local scanner keeps unapproved scans in Results and never uploads them.

## Git

Only source, launchers, tests and documentation belong in the repository. Keep credentials, owner state, inventory, generated sheets and photos on the PC. Review git status before committing. Run python -m unittest -v for the simulated Google tests.
