# Which file is it, and what reads it

First bytes: `python -c "import sys;print(open(sys.argv[1],'rb').read(32).hex(' '))" FILE`

| Bytes or files | Kind | Tool |
|---|---|---|
| `4d 5a` (MZ) with CLR header, `*.deps.json` | .NET | ILSpy (`ilspycmd`) |
| `4d 5a` with `GameAssembly.dll` near | Unity IL2CPP: native code, names in `global-metadata.dat` | REA/Ghidra; search "il2cpp" in REA |
| `4d 5a` with `*_Data/Managed` | Unity Mono | ILSpy on `Assembly-CSharp.dll`, AssetRipper for assets |
| `4d 5a` with `resources/app.asar` | Electron | `npx @electron/asar extract` on a copy; REA: search "javascript" |
| text `MEIPASS` or `PYZ` inside | Python packed with PyInstaller | REA: search "artifact" |
| `47 44 50 43` (GDPC) | Godot package | GDRE Tools |
| `50 4b 03 04` | ZIP: also .apk .jar .docx .xlsx | unzip; jadx for apk and jar |
| `ca fe ba be` | Java class (or universal Mac binary) | jadx |
| `7f 45 4c 46` | ELF: Linux, Android, PS2 and others | Ghidra; bytes 18-19 = processor (8 MIPS, 62 x86-64, 183 arm64) |
| `50 53 2d 58 20 45 58 45` (PS-X EXE) | PlayStation 1 | Ghidra with ghidra_psx_ldr |
| `58 45 58 32` (XEX2) | Xbox 360 | XenonRecomp tools, Ghidra with an XEX loader |
| `80 37 12 40` | Nintendo 64 ROM (big endian) | splat, Ghidra |
| `53 51 4c 69 74 65` | SQLite | `sqlite3` in Python |
| `1f 8b` gzip, `78 9c` / `78 da` zlib, `28 b5 2f fd` zstd, `04 22 4d 18` lz4 | compressed | decompress, then look again |

## Data file or save of unknown format
1. Size: fixed, or growing with the content? Divisible by a record length?
2. Entropy near 8 bits per byte = compressed or encrypted; low with many zeros = structures.
3. Header: magic, version, count, offsets (a number equal to the file size or to a position inside it).
4. Read it as u8, u16, u32, f32, little and big endian: plausible values show the right one.
5. Change one thing in the program, save, compare the two files. Extra bytes that change each time = checksum or date.
6. Write the parser; it must consume the file to the last byte. Then write it back: identical file = format understood.

## Reading decompiled C
- `param_1 + 0x1c` used in many functions = field of a structure: name it once.
- Division becomes multiplication by a magic number and a shift; a table indexed after a comparison is a `switch`.
- Strange casts, variables used before being set: wrong signature, fix the caller first.
- Constants: `0xEDB88320` CRC32, `0x67452301` MD5 or SHA-1, `0x6A09E667` SHA-256, `0x9E3779B9` TEA or a hash.
- Consoles and old games: fixed point (4096 = 1.0 in PlayStation 1 matrices), code overlays sharing one address.
