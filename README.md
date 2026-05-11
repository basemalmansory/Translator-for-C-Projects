## 📖 README.md

```markdown
# C# File Translator

**Author:** Basem Almansory

A Python tool that translates text (e.g., Chinese) inside `.cs` files to another language (e.g., English).  
It preserves code structure, caches translations in SQLite, and supports three processing modes.

## Features

- 🗂️ **Flexible input** – single file, entire folder (recursive), or folder with direct files only (flat).
- 🌍 **Any language pair** – uses `deep_translator` (Google Translate backend).
- 💾 **SQLite cache** – avoid repeated API calls for the same strings.
- 📝 **Detailed logging** – track what was translated, from cache or new.
- ⚙️ **CLI arguments** – fully scriptable.
- 🔒 **Safe text replacement** – preserves code formatting, spaces, and special characters.

## Installation

1. Install Python 3.7+
2. Install the required package:
   ```bash
   pip install deep_translator
   ```
3. Download or save the script as `translate_cs.py`.

## Usage

```
python translate_cs.py --source <path> --target <dir> [options]
```

### Required arguments

| Argument | Description |
|----------|-------------|
| `--source` | Source path: a `.cs` file or a directory. |
| `--target` | Target directory where translated files will be placed. |

### Optional arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--source-lang` | `zh-CN` | Source language code (e.g., `en`, `fr`, `auto`). |
| `--target-lang` | `en` | Target language code. |
| `--mode` | `recursive` | Processing mode: `recursive`, `flat`, or `file`. |
| `--db` | `translations.db` | Path to SQLite cache file. |
| `--log` | `translation_log.txt` | Log file path. |
| `--delay` | `0.15` | Seconds to wait between API calls (avoid rate limits). |
| `-h, --help` | | Show help message. |

### Modes explained

- **`recursive`** – Copy the entire source directory tree to target, then translate every `.cs` file inside any subfolder.  
  *Example:* `--source ./Project --target ./Project_EN --mode recursive`

- **`flat`** – Copy only files directly inside the source folder (ignore subfolders). Translate `.cs` files.  
  *Example:* `--source ./Project --target ./Flattened --mode flat`

- **`file`** – Process a single `.cs` file. The file is copied to the target directory and translated.  
  *Example:* `--source ./MyClass.cs --target ./Output --mode file`

## Examples

### Translate an entire C# project from Chinese to English
```bash
python translate_cs.py --source D:\MyProject --target D:\MyProject_EN --source-lang zh-CN --target-lang en --mode recursive
```

### Translate only top‑level files (ignore subfolders)
```bash
python translate_cs.py --source D:\MyProject --target D:\TopLevelOnly --mode flat
```

### Translate a single file from French to German
```bash
python translate_cs.py --source ./Greeting.cs --target ./Translated --source-lang fr --target-lang de --mode file
```

### Use auto‑detection for source language
```bash
python translate_cs.py --source ./mixed.cs --target ./out --source-lang auto --target-lang es
```

## How it works

1. **Copy** – The source (file or folder) is copied to the target location.  
2. **Scan** – The tool searches for Unicode CJK characters (you can modify the regex in the script for other scripts).  
3. **Translate** – Each unique string is checked against the SQLite cache. Missing strings are sent to Google Translate in small batches.  
4. **Replace** – The original text is replaced with the translation using a smart regex that keeps code formatting intact.  
5. **Save** – Modified `.cs` files are written back to the target location.

## Logging and Cache

- **Log file** (`translation_log.txt`) records every translated string, whether from cache or new API call, and any errors.
- **SQLite database** (`translations.db`) stores all `(source, translated)` pairs. Delete it if you want a fresh translation run.

## Notes

- The tool only modifies `.cs` files. Other file types are copied as‑is.
- Google Translate API has usage limits. The `--delay` parameter helps stay within free quotas.
- For very large projects, the tool may take a while due to API delays. Cache greatly speeds up subsequent runs.
- If you need to translate other file extensions, change the `if file.endswith('.cs'):` condition in the code.

## License

Free to use and modify.
```

---

## ✅ Summary of enhancements

| Feature | Implemented |
|---------|--------------|
| Support multiple languages (any source/target) | ✅ via `--source-lang` / `--target-lang` |
| CLI path selection | ✅ `--source`, `--target` |
| Mode: recursive folder | ✅ |
| Mode: flat folder (only direct files) | ✅ |
| Mode: single file | ✅ |
| Preserve comments in English | ✅ (entire script and README) |
| User guide | ✅ (README + `--help`) |
| Author credit | ✅ "Basem Almansory" |

Simply save the script, install `deep_translator`, and run it with your desired arguments.
