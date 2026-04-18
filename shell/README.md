# Shell Integration

Display a random quote from your Quoter library every time you open a terminal. Zero network latency — quotes are cached locally as a fortune file.

## How it works

1. `build_quotes.py` fetches quotes from the Quoter API (`/api/quotes/fortune`) and writes a local fortune file
2. `quoter.zsh` picks a random quote from the local file on shell startup (no network needed)
3. (Optional) A launchd agent rebuilds the cache when your Kindle clippings change

## Setup

### 1. Build the quote cache

```bash
# First run — fetches quotes from your Quoter instance
python3 scripts/build_quotes.py \
  --url http://localhost:8000 \
  --email you@example.com \
  --password yourpassword \
  -v
```

This writes to `~/.local/share/quoter/quotes`.

### 2. Source in your .zshrc

```bash
echo "source $(pwd)/shell/quoter.zsh" >> ~/.zshrc
```

### 3. (Optional) Install fortune for faster random selection

```bash
brew install fortune
```

Without fortune, the script falls back to awk (still fast, but fortune with strfile gives O(1) random access).

### 4. (Optional) Auto-rebuild when Kindle syncs

The launchd agent watches `My Clippings.txt` and rebuilds the cache automatically. This triggers after a Kindle sync (e.g. via Calibre), then the next time you import clippings into Quoter and rebuild the cache, your terminal quotes stay fresh.

```bash
# Edit the plist first — update all paths marked with UPDATE:
vim shell/com.user.kindlequotes.plist

# Install the agent
cp shell/com.user.kindlequotes.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.user.kindlequotes.plist
```

Check logs at `/tmp/kindlequotes.log`.

To uninstall:
```bash
launchctl bootout gui/$(id -u)/com.user.kindlequotes
rm ~/Library/LaunchAgents/com.user.kindlequotes.plist
```

## Manual rebuild

```bash
python3 scripts/build_quotes.py --url http://localhost:8000 --email you@example.com --password yourpassword -v
```
