#!/usr/bin/env python3
"""
File Translator for C# Projects
Author: Basem Almansory
Description: Translates text in .cs files from a source language to a target language.
Supports recursive folder processing, flat folder processing, or single file processing.
Uses SQLite cache to avoid repeated API calls.
"""

import os
import shutil
import re
import sqlite3
import time
import argparse
import sys
from pathlib import Path
from deep_translator import GoogleTranslator

# ----------------------------------------------------------------------
# Database and logging setup
# ----------------------------------------------------------------------

def get_db_connection(db_file):
    """Create and return a database connection with the translations table."""
    conn = sqlite3.connect(db_file)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS translations (
            source TEXT PRIMARY KEY,
            translated TEXT
        )
    """)
    conn.commit()
    return conn, cur

def db_get(cur, text):
    """Retrieve cached translation from database."""
    cur.execute("SELECT translated FROM translations WHERE source=?", (text,))
    row = cur.fetchone()
    return row[0] if row else None

def db_set(conn, cur, src, trans):
    """Store translation in database."""
    cur.execute("INSERT OR REPLACE INTO translations (source, translated) VALUES (?,?)", (src, trans))
    conn.commit()

# ----------------------------------------------------------------------
# Logging
# ----------------------------------------------------------------------

class Logger:
    def __init__(self, log_file):
        self.log_file = log_file
        self.file_handle = open(log_file, 'a', encoding='utf-8')

    def log(self, msg):
        print(msg)
        self.file_handle.write(msg + '\n')
        self.file_handle.flush()

    def close(self):
        self.file_handle.close()

# ----------------------------------------------------------------------
# Text replacement (preserves code structure)
# ----------------------------------------------------------------------

def smart_replace(text, src, trans):
    """
    Replace a substring in a way that preserves surrounding spaces and code symbols.
    Uses regex to capture before/after characters and inserts the translation
    with appropriate spacing.
    """
    def repl(match):
        before = match.group(1) or ''
        after  = match.group(3) or ''

        left_space  = ' ' if before and before[-1].isalnum() else ''
        right_space = ' ' if after and after[0].isalnum() else ''

        return before + left_space + trans + right_space + after

    pattern = re.compile(rf'(.)?({re.escape(src)})(.)?', re.DOTALL)
    return pattern.sub(repl, text)

# ----------------------------------------------------------------------
# Translation logic with batching and caching
# ----------------------------------------------------------------------

class Translator:
    def __init__(self, source_lang, target_lang, db_conn, db_cur, logger, delay=0.15):
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.translator = GoogleTranslator(source=source_lang, target=target_lang)
        self.db_conn = db_conn
        self.db_cur = db_cur
        self.logger = logger
        self.delay = delay

        # Regex to match any CJK characters (Unicode blocks)
        self.cjk_pattern = re.compile(
            r'[\u3000-\u303F\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF\uFF00-\uFFEF]+'
        )

    def translate_text(self, text, filename):
        """
        Find all CJK substrings in the text, translate them (using cache first),
        and return the translated text.
        """
        matches = list(dict.fromkeys(self.cjk_pattern.findall(text)))
        if not matches:
            return text

        new_text = text
        to_translate = []

        # 1) Use cached translations
        for src in matches:
            cached = db_get(self.db_cur, src)
            if cached:
                new_text = smart_replace(new_text, src, cached)
                self.logger.log(f"[CACHE] {filename} | {src} -> {cached}")
            else:
                to_translate.append(src)

        # 2) Translate missing batches (5 at a time)
        for i in range(0, len(to_translate), 5):
            batch = to_translate[i:i+5]
            self.logger.log(f"[BATCH] {filename} | translating: {batch}")

            for src in batch:
                try:
                    trans = self.translator.translate(src)
                    db_set(self.db_conn, self.db_cur, src, trans)
                    new_text = smart_replace(new_text, src, trans)
                    self.logger.log(f"[NEW] {filename} | {src} -> {trans}")
                    time.sleep(self.delay)
                except Exception as e:
                    self.logger.log(f"[ERROR] {filename} | {src} | {e}")

        return new_text

# ----------------------------------------------------------------------
# File processing
# ----------------------------------------------------------------------

def process_file(file_path, translator, logger):
    """Process a single .cs file: read, translate, write if changed."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Quick check: does it contain any CJK characters?
        if translator.cjk_pattern.search(content):
            logger.log(f"[FILE] {file_path}")
            new_content = translator.translate_text(content, os.path.basename(file_path))
            if new_content != content:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                logger.log(f"[UPDATED] {file_path}")
        else:
            logger.log(f"[SKIP] {file_path} (no target language text)")
    except Exception as e:
        logger.log(f"[FILE_ERROR] {file_path} | {e}")

def process_directory(source_dir, target_dir, mode, translator, logger):
    """
    Copy source directory to target directory, then translate .cs files
    according to the chosen mode:
      - 'recursive': walk all subdirectories
      - 'flat': only files directly inside source_dir (no subfolders)
    """
    # Remove existing target directory if it exists
    if os.path.exists(target_dir):
        shutil.rmtree(target_dir)

    if mode == 'recursive':
        shutil.copytree(source_dir, target_dir)
        # Walk and translate .cs files
        for root, _, files in os.walk(target_dir):
            for file in files:
                if file.endswith('.cs'):
                    file_path = os.path.join(root, file)
                    process_file(file_path, translator, logger)

    elif mode == 'flat':
        # Create target directory
        os.makedirs(target_dir, exist_ok=True)
        # Copy only files directly under source_dir
        for item in os.listdir(source_dir):
            src_item = os.path.join(source_dir, item)
            dst_item = os.path.join(target_dir, item)
            if os.path.isfile(src_item):
                shutil.copy2(src_item, dst_item)
                if item.endswith('.cs'):
                    process_file(dst_item, translator, logger)
            elif os.path.isdir(src_item):
                logger.log(f"[SKIP_DIR] {src_item} (flat mode, not copied)")

def process_single_file(source_file, target_dir, translator, logger):
    """Copy a single file to the target directory (as a file with same name) and translate it."""
    if not os.path.isfile(source_file):
        logger.log(f"[ERROR] Source is not a file: {source_file}")
        return False

    # Ensure target directory exists
    os.makedirs(target_dir, exist_ok=True)

    target_path = os.path.join(target_dir, os.path.basename(source_file))
    shutil.copy2(source_file, target_path)

    if target_path.endswith('.cs'):
        process_file(target_path, translator, logger)
    else:
        logger.log(f"[SKIP] {target_path} (not .cs file)")
    return True

# ----------------------------------------------------------------------
# Main CLI and argument parsing
# ----------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Translate Chinese (or any language) text in .cs files.\n"
                    "Author: Basem Almansory",
        epilog="Examples:\n"
               "  python translate_cs.py --source ./MyProject --target ./MyProject_EN --source-lang zh-CN --target-lang en --mode recursive\n"
               "  python translate_cs.py --source ./single.cs --target ./output --source-lang zh-CN --target-lang en --mode file\n"
               "  python translate_cs.py --source ./Folder --target ./Output --mode flat"
    )
    parser.add_argument('--source', required=True, help='Source path (file or directory)')
    parser.add_argument('--target', required=True, help='Target directory (will be created if needed)')
    parser.add_argument('--source-lang', default='zh-CN', help='Source language code (default: zh-CN)')
    parser.add_argument('--target-lang', default='en', help='Target language code (default: en)')
    parser.add_argument('--mode', choices=['recursive', 'flat', 'file'], default='recursive',
                        help='Processing mode: recursive (all subfolders), flat (only direct files), file (single file)')
    parser.add_argument('--db', default='translations.db', help='SQLite cache database file (default: translations.db)')
    parser.add_argument('--log', default='translation_log.txt', help='Log file (default: translation_log.txt)')
    parser.add_argument('--delay', type=float, default=0.15, help='Delay between API calls (seconds, default: 0.15)')

    args = parser.parse_args()

    # Validate source existence
    if not os.path.exists(args.source):
        print(f"Error: Source path does not exist: {args.source}")
        sys.exit(1)

    # Determine effective mode based on source type and user input
    if args.mode == 'file':
        if os.path.isdir(args.source):
            print(f"Error: --mode file requires a single file as source, but '{args.source}' is a directory.")
            sys.exit(1)
    else:  # recursive or flat
        if not os.path.isdir(args.source):
            print(f"Error: Source must be a directory for modes 'recursive' or 'flat'.")
            sys.exit(1)

    # Setup database and logger
    db_conn, db_cur = get_db_connection(args.db)
    logger = Logger(args.log)
    logger.log(f"=== Translation started ===")
    logger.log(f"Source: {args.source}")
    logger.log(f"Target: {args.target}")
    logger.log(f"Language: {args.source_lang} -> {args.target_lang}")
    logger.log(f"Mode: {args.mode}")

    # Create translator instance
    translator = Translator(args.source_lang, args.target_lang, db_conn, db_cur, logger, args.delay)

    # Process according to mode
    if args.mode == 'file':
        process_single_file(args.source, args.target, translator, logger)
    elif args.mode == 'flat':
        process_directory(args.source, args.target, 'flat', translator, logger)
    else:  # recursive
        process_directory(args.source, args.target, 'recursive', translator, logger)

    logger.log("[DONE] All files processed")
    logger.close()
    db_conn.close()

if __name__ == "__main__":
    main()
