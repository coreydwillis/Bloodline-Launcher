# English patch inventory

The companion [CSV inventory](english-patch-files.csv) has one row per file in the supplied `BloodlineFixes` package. It records source size and SHA-256, file format and dimensions or audio properties, plus matching installed-game paths and their metadata where a match was found. The inventory is metadata only. It does not copy game or patch payloads into Git.

The installed-game comparisons in this report were captured while English text was active in the local Polish installation. A `same bytes` result therefore describes the current English-overlay state for text files. The original Polish state was separately checked in the language round-trip described below.

## Package overview

| Group | Files | What it contains | Current integration |
| --- | ---: | --- | --- |
| English subtitles | 234 | 186 TXT files, 42 TGA images, and 6 DDS images | The launcher's verified reversible overlay manages 185 TXT files. It skips `DEBUG.txt`. Artwork is not installed. |
| Missing-subtitle map fix | 2 | `mapa_17.tsf` and `mapa_33.tsf` | Not installed. The author says these Czech map replacements repair subtitle triggers in the Polish release and can cut off Polish speech in one conversation. |
| Texture fixes | 23 | DDS world and interface textures | Not installed. These are a separate optional package. |
| Quieter music | 68 | WAV replacements | Not installed. The reversible music overlay can handle these files on the verified Polish release. |
| English dubbing | 566 | WAV dialogue replacements made with ElevenLabs | Not installed. The package author designed the timing for Polish with the map fix and warns that other versions can cut off dialogue. |
| Readme | 1 | Installation and compatibility notes | Documentation only. |

The text-artwork directory contains 186 `.txt` files because it includes `DEBUG.txt`; the launcher uses 185 text resources. It also contains `@cache@.txt`, which is among the managed text set. The 42 TGA files include 33 map loading-screen images, 6 English Exit button state images, and 3 inventory action icons for load, quit, and save. The six Exit states are supplied as both TGA and DDS, explaining the six additional DDS files in this directory. `mapa_18.tga` has no matching installed texture filename. The CSV shows every image's dimensions, format, destination match, and byte comparison.

## Texture fixes

The 23 DDS replacements focus on readable world props and signage. Visual inspection of the supplied images shows a medical guide, floor and room signs, general sign sheets, an employee sign, a fire extinguisher label, books and a book page, several noticeboards or posters, a reception sign, an incinerator sign, a rune column, a bloodied hospital cart texture, equipment imagery, and a garden-wall texture. These appear to repair or translate scene textures rather than provide a complete English interface skin.

Twenty-one texture filenames match a path in the installed game's `Textures` tree and have different bytes. `Vozik01_krvavu╠ê.dds` is byte-identical to the installed `Vozik01_krvavý.dds` despite the source filename's encoding variation. `wall_zahr001.dds` has no matching basename in the installed tree. Two replacements change the compressed texture format or size while retaining their dimensions: `RUNE.dds` changes from DXT1 to DXT5 and doubles in size, while `vybaveni03.dds` changes from DXT5 to DXT1 and halves in size. Both preserve the base image dimensions. Review these in-game before adopting them.

The complete per-file inventory includes the texture dimensions, compression type, mip count, installed destination, source and target sizes, hashes, and whether their bytes match. Hash comparison identifies changes but does not establish that a changed texture is visually preferable. A local contact sheet was used to classify the artwork.

## Audio replacements

All 68 quieter-music files map to existing installed WAV paths and differ from the originals. They total about 169 MiB and 47.5 minutes. Each keeps the target sample rate. They are 16-bit PCM, with 56 stereo and 12 mono files. The median normalized full-scale RMS level is about 8 dB lower than the original. Two files differ in duration by more than 0.01 seconds. These are broad mix-level changes, so the music overlay remains optional and reversible.

All 566 English-dub WAV names map to installed sound paths. 557 differ from the originals and 9 are byte-identical. The set totals about 293 MiB and 58.3 minutes. It is mono 16-bit PCM, with 555 files at 44.1 kHz and 11 at 22.05 kHz. Durations range from about 0.28 to 117.61 seconds. The README identifies the dub as ElevenLabs-generated and warns that timing depends on the Polish release plus the missing-subtitle map fix. Keep this as an opt-in experiment until tested in that exact combination.

## Text and language behavior

The English overlay is built from the package's `English subtitles/Czech` folder and targets the verified Polish executable. The source README says the text was reviewed and playtested on Polish. Russian and Czech compatibility is explicitly unknown. The launcher fingerprints the supplied set and checks the Polish game before installation. This overlay replaces existing Czech-folder resources inside the Polish installation. It does not remove the original game language permanently.

We tested the language round-trip against the installed app. **Restore original text** put the original Polish strings back, including `Nowa gra`, `Wczytaj grę`, `Opcje`, `Sterowanie`, `Twórcy`, and `Wyjście`. **Install English text** put back `New Game`, `Load Game`, `Options`, `Controls`, `Credits`, and `Exit`. A preview after reinstall reported zero pending changes. This confirms that a player can switch between the original Polish text and English text while keeping the Polish game release. The rest of the patch groups remain separate and are not required for this switch.

An English-labelled BIN/CUE image in the local source collection contains the same Polish installer payload for the files checked, but its text set is a different revision. Of the 185 matching text filenames, 52 have identical content and 133 differ from the Fixes archive set covered by the launcher's fingerprint. The launcher currently supports the fingerprinted Fixes archive set. Do not treat the BIN/CUE image's older text folder as interchangeable without separately validating it.

## Integration recommendation

Keep the reversible 185-file text overlay as the supported English option for the verified Polish game. Retain original Polish as a one-click restore path. Leave textures, map files, music, and dubbing outside the default language switch. If later integrating any of those groups, expose them as independently reversible options and test their effects on the supported game release. The map patch and dub have an explicit timing interaction, while texture changes need visual and gameplay checks.

## Inventory generation

`tools/Inventory-EnglishPatch.py` creates the CSV from the extracted patch directory and can compare it with an installed game folder. For example:

```powershell
py -3 tools/Inventory-EnglishPatch.py `
  'C:\path\BloodlineFixes' `
  'docs\english-patch-files.csv' `
  --game 'C:\path\Bloodline'
```

The generated CSV includes hashes for source and matched target files. It should be regenerated when either the patch source or the reference game changes.
