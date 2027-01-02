"""Create a metadata-only inventory of the supplied Bloodline English patch."""
import argparse
import csv
import hashlib
from pathlib import Path
import struct
import wave


CATEGORIES = (
    ("English subtitles", "English text and associated artwork"),
    ("Fix for missing subtitles", "Map replacements for subtitle triggers"),
    ("Fix for various textures", "World-texture replacements"),
    ("Quieter music", "Music replacements"),
    ("English dubbing", "AI-generated English dialogue replacements"),
)
TEXTURE_NOTES = {
    "203 lekarprirucka.dds": "Medical guide or handbook cover texture.",
    "2st.floor.dds": "Second-floor wayfinding sign.",
    "b-cedule01.dds": "Shared sign texture sheet with multiple labels.",
    "book01.dds": "Book cover or book-page texture.",
    "cedule01.dds": "Map-specific sign texture sheet.",
    "cedule_empl.dds": "Small employee or staff label.",
    "cedule_level01.dds": "Small level or floor marker.",
    "cedule_level02.dds": "Small level or floor marker.",
    "employee.dds": "Employee/staff sign.",
    "hasicak01.dds": "Fire-extinguisher label or instruction graphic.",
    "knihy02.dds": "Books texture sheet.",
    "napis01.dds": "Large sign or lettering texture sheet.",
    "nastenka_cely.dds": "Noticeboard/poster surface with multiple notices.",
    "nastenka_cely02.dds": "Noticeboard/poster surface with multiple notices.",
    "nastenka_garage.dds": "Garage noticeboard/poster surface.",
    "rezeption.dds": "Reception sign.",
    "rune.dds": "Tall rune-carved column or stone texture.",
    "spalovna_cedulka.dds": "Incinerator-room sign.",
    "store-room.dds": "Storage-room wayfinding sign.",
    "stranka_lanirat.dds": "Book or document page texture.",
    "vozik01_krvavu╠ê.dds": "Bloodied hospital cart/equipment texture; source filename has an encoding variation.",
    "vybaveni03.dds": "Hospital equipment texture sheet.",
    "wall_zahr001.dds": "Garden/exterior wall texture.",
}
FIELDS = ("category", "relative_path", "bytes", "sha256", "format", "width", "height",
          "channels", "sample_rate_hz", "bits_per_sample", "duration_seconds",
          "target_paths", "target_status", "target_bytes", "target_sha256", "target_format",
          "target_width", "target_height", "target_channels", "target_sample_rate_hz",
          "target_bits_per_sample", "target_duration_seconds", "notes")


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def image_metadata(path):
    data = path.read_bytes()
    if path.suffix.casefold() == ".dds" and data[:4] == b"DDS " and len(data) >= 128:
        height, width = struct.unpack_from("<II", data, 12)
        fourcc = data[84:88].decode("ascii", "replace").strip("\0 ")
        mips = struct.unpack_from("<I", data, 28)[0]
        return f"DDS {fourcc or 'RGB'} mips={mips}", width, height
    if path.suffix.casefold() == ".tga" and len(data) >= 18:
        image_type = data[2]
        width, height = struct.unpack_from("<HH", data, 12)
        bits = data[16]
        kind = {2: "true-color", 3: "grayscale", 10: "RLE true-color", 11: "RLE grayscale"}.get(image_type, f"type-{image_type}")
        return f"TGA {kind} {bits}bpp", width, height
    return path.suffix.lower().lstrip("."), "", ""


def wav_metadata(path):
    with wave.open(str(path), "rb") as audio:
        return (f"WAV {audio.getcomptype()}", audio.getnchannels(), audio.getframerate(),
                audio.getsampwidth() * 8, round(audio.getnframes() / audio.getframerate(), 3))


def target_metadata(row, path):
    row["target_bytes"] = path.stat().st_size
    row["target_sha256"] = sha(path)
    row["target_format"] = path.suffix.lower().lstrip(".")
    if path.suffix.casefold() in (".dds", ".tga"):
        row["target_format"], row["target_width"], row["target_height"] = image_metadata(path)
    elif path.suffix.casefold() == ".wav":
        (row["target_format"], row["target_channels"], row["target_sample_rate_hz"],
         row["target_bits_per_sample"], row["target_duration_seconds"]) = wav_metadata(path)


def note(category, relative):
    name = Path(relative).name
    low = name.casefold()
    if category == "English text and associated artwork":
        if low == "debug.txt":
            return "Debug text excluded by the launcher's verified text overlay."
        if low.startswith("menu") and low.endswith(".txt"):
            return "Menu, options, save/load, controls, or credits strings."
        if low.startswith("mapa") and low.endswith(".txt"):
            return "Map-specific dialogue, item, or subtitle text."
        if low.startswith("_ik_exit"):
            return "One state of the English EXIT button artwork."
        if low == "invloadmnu.tga":
            return "Inventory Load button artwork."
        if low == "invquitmnu.tga":
            return "Inventory Quit button artwork."
        if low == "invsavemnu.tga":
            return "Inventory Save button artwork."
        if low.startswith("mapa") and low.endswith(".tga"):
            return "Map-specific loading-screen artwork."
        if low == "@cache@.txt":
            return "Game text cache file, included in the verified 185-file text overlay."
        return "English text patch support file."
    if category == "Map replacements for subtitle triggers":
        return "Map data replacement identified by the patch readme as a missing-subtitle fix."
    if category == "World-texture replacements":
        return TEXTURE_NOTES.get(low, "World texture replacement. Visual identification not confirmed.")
    if category == "Music replacements":
        return "Quieter WAV replacement. Original file is retained by the reversible overlay."
    if category == "AI-generated English dialogue replacements":
        return "AI-generated English voice replacement. Timing compatibility is version-specific."
    return "Readme or package metadata."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("patch_root", type=Path, help="Extracted BloodlineFixes directory")
    parser.add_argument("output", type=Path, help="CSV output path")
    parser.add_argument("--game", type=Path, help="Optional installed game folder for target comparison")
    args = parser.parse_args()
    source = args.patch_root.resolve()
    game = args.game.resolve() if args.game else None
    texture_index = {}
    if game and (game / "Textures").is_dir():
        for path in (game / "Textures").rglob("*"):
            if path.is_file():
                texture_index.setdefault(path.name.casefold(), []).append(path)

    rows = []
    readme = source / "Bloodline_Fixes_README.txt"
    if readme.is_file():
        rows.append({"category": "Readme", "relative_path": readme.relative_to(source).as_posix(),
                     "bytes": readme.stat().st_size, "sha256": sha(readme), "format": "text",
                     "target_paths": "", "target_status": "documentation", "notes": "Patch scope, authorship, and compatibility caveats."})
    for folder, category in CATEGORIES:
        directory = source / folder
        if not directory.is_dir():
            continue
        for path in sorted((p for p in directory.rglob("*") if p.is_file()),
                           key=lambda p: p.as_posix().casefold()):
            relative = path.relative_to(source).as_posix()
            local = path.relative_to(directory).as_posix()
            row = {"category": category, "relative_path": relative, "bytes": path.stat().st_size,
                   "sha256": sha(path), "format": path.suffix.lower().lstrip("."),
                   "width": "", "height": "", "channels": "", "sample_rate_hz": "",
                   "bits_per_sample": "", "duration_seconds": "", "target_paths": "",
                   "target_status": "not compared", "target_bytes": "", "target_sha256": "",
                   "target_format": "", "target_width": "", "target_height": "",
                   "target_channels": "", "target_sample_rate_hz": "",
                   "target_bits_per_sample": "", "target_duration_seconds": "",
                   "notes": note(category, local)}
            if path.suffix.casefold() in (".dds", ".tga"):
                row["format"], row["width"], row["height"] = image_metadata(path)
                if game:
                    choices = texture_index.get(path.name.casefold(), [])
                    if not choices and path.name.casefold().startswith("mapa_8"):
                        padded = "mapa_0" + path.name[5:]
                        choices = texture_index.get(padded.casefold(), [])
                    if not choices and path.name.casefold().startswith("vozik01_krvav"):
                        choices = [p for paths in texture_index.values() for p in paths
                                   if p.name.casefold().startswith("vozik01_krvav")]
                    row["target_paths"] = " | ".join(p.relative_to(game).as_posix() for p in choices)
                    if not choices:
                        row["target_status"] = "no filename match"
                    elif len(choices) > 1:
                        row["target_status"] = "ambiguous filename match"
                    else:
                        target_metadata(row, choices[0])
                        row["target_status"] = "same bytes" if sha(path) == sha(choices[0]) else "different bytes"
            elif path.suffix.casefold() == ".wav":
                try:
                    (row["format"], row["channels"], row["sample_rate_hz"],
                     row["bits_per_sample"], row["duration_seconds"]) = wav_metadata(path)
                except (wave.Error, EOFError):
                    row["format"] = "WAV unreadable by Python wave"
                if game and category in ("Music replacements", "AI-generated English dialogue replacements"):
                    target = game / "Sounds" / Path(local).relative_to("Sounds")
                    row["target_paths"] = target.relative_to(game).as_posix()
                    if target.is_file():
                        target_metadata(row, target)
                        row["target_status"] = "same bytes" if sha(path) == sha(target) else "different bytes"
                    else:
                        row["target_status"] = "missing"
            elif path.suffix.casefold() == ".tsf" and game:
                target = game / "Maps" / Path(local).relative_to("Maps")
                row["target_paths"] = target.relative_to(game).as_posix()
                if target.is_file():
                    target_metadata(row, target)
                    row["target_status"] = "same bytes" if sha(path) == sha(target) else "different bytes"
                else:
                    row["target_status"] = "missing"
            elif path.suffix.casefold() == ".txt" and game and category == "English text and associated artwork":
                target = game / "Czech" / path.name
                row["target_paths"] = target.relative_to(game).as_posix()
                if target.is_file():
                    target_metadata(row, target)
                    row["target_status"] = "same bytes" if sha(path) == sha(target) else "different bytes"
                else:
                    row["target_status"] = "missing"
                if path.name.casefold() == "debug.txt":
                    row["target_status"] = "excluded by overlay"
            rows.append(row)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} metadata rows to {args.output}")


if __name__ == "__main__":
    main()
