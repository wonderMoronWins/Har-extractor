#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compile all locale/<lang>/LC_MESSAGES/messages.po files into .mo binaries.

This is a dependency-free replacement for GNU gettext's msgfmt, so the build
works on any machine that has Python, without requiring the gettext toolchain.

Usage:
    python tools/compile_mo.py [locale_dir]

If locale_dir is omitted, ./locale (relative to the project root) is used.
"""

import ast
import os
import struct
import sys


def _parse_po(path):
    """Parse a .po file into a dict {key: translation}.

    Keys use the standard gettext separators:
        context + "\x04" + msgid   for messages with msgctxt
        msgid + "\x00" + msgid_plural + "\x00" ...   for plural forms
    """
    catalog = {}
    msgctxt = None
    msgid = None
    msgid_plural = None
    msgstr = None
    plural_index = None
    plurals = {}
    current = None  # which buffer trailing "..." lines append to

    def flush():
        if msgid is None:
            return
        key = msgid
        if msgctxt is not None:
            key = msgctxt + "\x04" + msgid
        if msgid_plural is not None:
            key = key + "\x00" + msgid_plural
            ordered = [plurals[i] for i in sorted(plurals)]
            value = "\x00".join(ordered)
        else:
            value = msgstr if msgstr is not None else ""
        # Skip empty translations except the header (empty msgid).
        if msgid == "" or value != "":
            catalog[key] = value

    def unquote(token):
        token = token.strip()
        return ast.literal_eval(token)

    with open(path, "r", encoding="utf-8") as fh:
        lines = fh.readlines()

    for raw in lines:
        line = raw.rstrip("\n")
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("msgctxt"):
            flush()
            msgctxt = unquote(stripped[len("msgctxt"):])
            msgid = None
            msgid_plural = None
            msgstr = None
            plurals = {}
            current = "ctxt"
        elif stripped.startswith("msgid_plural"):
            msgid_plural = unquote(stripped[len("msgid_plural"):])
            current = "id_plural"
        elif stripped.startswith("msgid"):
            flush()
            msgid = unquote(stripped[len("msgid"):])
            msgid_plural = None
            msgstr = None
            plurals = {}
            current = "id"
        elif stripped.startswith("msgstr["):
            idx = int(stripped[stripped.index("[") + 1: stripped.index("]")])
            rest = stripped[stripped.index("]") + 1:]
            plurals[idx] = unquote(rest)
            plural_index = idx
            current = "str_plural"
        elif stripped.startswith("msgstr"):
            msgstr = unquote(stripped[len("msgstr"):])
            current = "str"
        elif stripped.startswith('"'):
            piece = unquote(stripped)
            if current == "ctxt":
                msgctxt += piece
            elif current == "id":
                msgid += piece
            elif current == "id_plural":
                msgid_plural += piece
            elif current == "str":
                msgstr = (msgstr or "") + piece
            elif current == "str_plural":
                plurals[plural_index] = plurals.get(plural_index, "") + piece
    flush()
    return catalog


def _write_mo(catalog, path):
    """Serialize a catalog dict into a GNU .mo file (little-endian, no hash)."""
    keys = sorted(catalog.keys())
    offsets = []
    ids = b""
    strs = b""
    for key in keys:
        value = catalog[key]
        kb = key.encode("utf-8")
        vb = value.encode("utf-8")
        offsets.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b"\x00"
        strs += vb + b"\x00"

    count = len(keys)
    key_table_offset = 7 * 4
    val_table_offset = key_table_offset + count * 8
    ids_offset = val_table_offset + count * 8
    strs_offset = ids_offset + len(ids)

    key_table = b""
    val_table = b""
    for id_off, id_len, str_off, str_len in offsets:
        key_table += struct.pack("<II", id_len, ids_offset + id_off)
        val_table += struct.pack("<II", str_len, strs_offset + str_off)

    header = struct.pack(
        "<Iiiiiii",
        0x950412DE,           # magic
        0,                    # version
        count,                # number of strings
        key_table_offset,     # offset of original strings table
        val_table_offset,     # offset of translated strings table
        0,                    # hash table size (unused)
        0,                    # hash table offset (unused)
    )

    with open(path, "wb") as fh:
        fh.write(header + key_table + val_table + ids + strs)


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    locale_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(root, "locale")

    if not os.path.isdir(locale_dir):
        print("Locale directory not found: {0}".format(locale_dir))
        return 1

    compiled = 0
    for lang in sorted(os.listdir(locale_dir)):
        po = os.path.join(locale_dir, lang, "LC_MESSAGES", "messages.po")
        if not os.path.isfile(po):
            continue
        mo = os.path.join(locale_dir, lang, "LC_MESSAGES", "messages.mo")
        catalog = _parse_po(po)
        _write_mo(catalog, mo)
        compiled += 1
        print("Compiled {0} -> {1} ({2} entries)".format(po, mo, len(catalog)))

    print("Done: {0} locale(s) compiled.".format(compiled))
    return 0


if __name__ == "__main__":
    sys.exit(main())
