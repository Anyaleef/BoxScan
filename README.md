# Mr. Scanny

![Status](https://img.shields.io/badge/status-active-brightgreen) ![Use](https://img.shields.io/badge/use-personal%20only-blue)

BoxScan (aka Mr. Scanny) responds to one paired Telegram account. Photos pass through Telegram and are analyzed on my PC using Ollama. Syncing approved records to Google Drive and Google Sheets is optional.

## Why I built this

When I need the exact model number of something I bought, I usually end up looking for the box. The product name might be on the front, the specifications on the back and the one code I need on a tiny sticker.

I built BoxScan so I can photograph each side once and find everything under **one product name**, with the original photos attached.

## How it works

1. I send photos of **one box per album** to the bot in a private Telegram chat.
2. I tap `/scan`. BoxScan combines the details from all sides into one draft and flags anything that needs a second look.
3. I correct any mistakes and tap `/save`. The bot saves the record and photos on my PC, then syncs the approved item if Google is connected.

For small print, I send a close-up of the label as part of the same album. Sending the images as files preserves the original quality. BoxScan accepts JPG, PNG and WebP files up to 20 MB each.

## Telegram commands

| Command | What the bot does |
| --- | --- |
| 📦 `/scan` | Updates one progress message after each photo, then sends a draft. |
| 🔎 `/show` | Shows the full draft and anything flagged for review. |
| ✏️ `/set color White` | Updates one field and sends a short confirmation. |
| 🧹 `/set sku -` | Clears a field. |
| ✅ `/save` | Approves the draft and saves the product with its photos. |
| ❌ `/cancel` | Discards the current draft and its photos. Saved products stay intact. |
| ☁️ `/cloud` | Checks whether Google sync is configured. |
| 🔄 `/sync` | Syncs all approved products and returns the Google Sheets link on success. |
| 📊 `/excel` | Creates an Excel workbook on the PC with product details and photo previews. |
| ⏹️ `/stop` | Stops the bot on the PC after the active command finishes. |

Press **Q** or **Esc** in the bot window to quit after the current photo. If a scan stops early, restart and use `/scan` to process the saved photos again.

You can paste multiple `/set` commands in one message, one per line. If a field repeats or a line is invalid, no edits are applied.

A product name is required to save a draft. For fields with multiple values, separate entries with a vertical bar, as in `/set contents Microphone | USB cable | Stand`.

## What BoxScan reads

| Tool | What it looks for |
| --- | --- |
| **Qwen3-VL 8B** via Ollama | Product name, brand, manufacturer, model, specifications, box contents and warranty terms. |
| **RapidOCR** | Printed text, including small labels and possible product codes. |
| **ZXing** | Barcodes and QR codes it can decode directly from the photos. |

BoxScan compares printed labels with barcodes and checks which readings recur across photos. Conflicting printed serial numbers stay open for review. Keep shipping slips out of your album. Even when detected and excluded from field extraction, the original photos are saved and synced on approval.

## Where the inventory lives

| Location | What’s stored there |
| --- | --- |
| **Windows PC** | The main inventory, original photos, drafts and Excel exports. |
| **Google Drive** | A folder for each approved product with its photos and `record.json`. |
| **Google Sheets** | One row per approved product, with the product name first and links to the photos and record. |
| **GitHub** | The bot’s source code, tests and documentation. The updater never pushes local files. |

> [!IMPORTANT]
> Google sync works **from the PC to Google**. Changes made in Sheets can be overwritten on the next sync. Keep the first tab, column headers and hidden item ID intact. Back up the local `Inventory` folder separately.

## Running locally

BoxScan runs on Windows with 64-bit Python 3.11–3.13 and [Ollama](https://ollama.com/). Keep the PC awake and the bot running while scanning.

1. Download the vision model with `ollama pull qwen3-vl:8b`.
2. Open **`Start-BoxScan.cmd`**. The launcher installs dependencies on the first run.
3. Copy the token from BotFather and press **Enter** in the terminal. BoxScan reads the clipboard and saves the verified token using Windows encryption. To skip saving it, type `ONCE` instead of pressing Enter. Clear the clipboard afterward.
4. Send the one-time pairing command shown in the terminal to the bot in a private chat.

After pairing, I only need to open **`Start-BoxScan.cmd`**.

<details>
<summary><strong>Optional Google Drive and Sheets setup</strong></summary>

1. Create a [Google Cloud project](https://console.cloud.google.com/projectcreate) and enable the [Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com) and [Sheets API](https://console.cloud.google.com/apis/library/sheets.googleapis.com).
2. In [Google Auth Platform](https://console.cloud.google.com/auth/overview), configure an external app for a personal account. Add the storage account as a test user and select only the `https://www.googleapis.com/auth/drive.file` scope.
3. Create a [Desktop app OAuth client](https://console.cloud.google.com/auth/clients). Store the downloaded JSON file outside the repository.
4. Run `Start-BoxScan.cmd --google` from Command Prompt in the project folder. Enter the JSON path and storage email, then sign in with the same account in the browser.
5. Start the bot and send `/cloud`, then `/sync`. Open the returned spreadsheet to verify the connection. Repeat setup if authorization expires.

Approved JSON files can include serial numbers, OCR text and diagnostic information. Keep the Drive folder private.

</details>

<details>
<summary><strong>Launcher options and private settings</strong></summary>

Run these commands from the BoxScan folder in Command Prompt.

| Command | Purpose |
| --- | --- |
| `Start-BoxScan.cmd --local` | Opens the local scanner. Its results stay in `Results` and are never uploaded. |
| `Start-BoxScan.cmd --google` | Connects or reconnects the Google account. |
| `Start-BoxScan.cmd --reset-token` | Replaces the saved Telegram token after validation. |
| `Start-BoxScan.cmd --forget-token` | Removes the saved token while keeping the pairing and inventory. |

Windows DPAPI protects the saved token in `.private/telegram.dpapi` under the current Windows account. Programs running as that user can decrypt it. Google credentials are stored separately in `.private/google.json`. Keep the entire `.private` folder out of Git.

</details>

<details>
<summary><strong>Updates and moving the installation</strong></summary>

ZIP installations check the `main` branch on startup and run updated code from this repository. Local code edits, new dependencies or changes to the project layout can pause automatic updates. Git clones use `git pull --ff-only`.

For a manual upgrade, stop the bot, back up `Inventory` and extract the update alongside `bot.py`. Keep `.private` and `Inventory`. The updater archives recognized older launchers under `.private/legacy-launchers` on ZIP installations. When upgrading from 1.5, run `/sync` to refresh the sheet and Drive folder names. Use `/excel` for a fresh workbook.

To move BoxScan, stop the bot and copy the project, including `.private` and `Inventory`, to a private local folder. Leave `.venv` behind so the launcher can rebuild it. Verify the new installation before removing the old one. Run only one copy at a time.

</details>

## Project structure

| File | Purpose |
| --- | --- |
| [Start-BoxScan.cmd](Start-BoxScan.cmd) · [update_boxscan.py](update_boxscan.py) | Windows startup and code updates. |
| [bot.py](bot.py) | Telegram pairing, photo albums and draft review. |
| [scan.py](scan.py) · [vision.py](vision.py) · [localocr.py](localocr.py) | Image analysis, text recognition and barcode decoding. |
| [reconcile.py](reconcile.py) · [normalize.py](normalize.py) | Combines results and flags conflicting details. |
| [cloud.py](cloud.py) · [catalog.py](catalog.py) | Google sync and Excel exports. |

Run `python -m unittest -v` in the project environment to check the bot and sync logic.

## Limitations

Glare and small print can lead to incorrect readings. A box may also show several color options or list a packaging code next to the actual model number. I check those details against the label before approving a record.

## Third-party materials

Product names, trademarks and packaging designs belong to their respective owners.
