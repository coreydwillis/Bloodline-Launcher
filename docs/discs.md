# Local disc inventory

Observed in the provided workspace. Names are local labels, not verified edition identities. No disc contents are committed.

| Local set | Observed files | Notes |
| --- | --- | --- |
| Czech | BloodlineCZ.iso | Single ISO, 724,041,728 bytes |
| Polish | spx-blpl.iso | Single ISO, 697,028,608 bytes |
| English-patched | spx-blpl.bin and .cue | CUE declares one MODE1/2352 track; BIN is 800,493,792 bytes. Includes a text note. Treat as modified Polish until compared. |
| Russian | CD 1.mdf/.mds and CD 2.mdf/.mds | Two discs; MDF sizes 673,880,064 and 570,941,440 bytes. Preserve descriptor pairs. |
| Fixes | BloodlineFixes directory | English subtitles (234 files), missing-subtitle maps (2 TSF), textures (23 DDS), quieter music (68 WAV), English dubbing (566 WAV). |

Each set also has a ZIP in the workspace. The English-patched folder label does not establish the actual installed language or provenance. The fixes readme describes Polish playtesting, unknown Czech/Russian compatibility, and AI-generated dubbing. Exclude the dubbing directory entirely. Original-language voice playback remains the default.

## Russian disc layout

The local read-only MDF inventory recognizes `BLOODLN_1` and `BLOODLN_2`. Disc 1 has 1,597 files and includes `DATA1.CAB` (3,297,702 bytes), `DATA2.CAB` (216,827,904 bytes), `INTRO.WMV`, and a `CATALOG/VIDEO` tree (361,617,114 bytes across 1,422 files). Disc 2 has 20 files and carries `DATA3.CAB` (453,435,824 bytes), graphics-driver installers (56,739,592 bytes total), plus repeated DirectX and Windows Media setup files.

This is a split InstallShield-style layout rather than the Polish ISO's single MSI and `DATA1.CAB` (645,676,290 bytes). The cabinet split and sizable catalog/video and driver payload explain why this Russian media set spans two CDs. The inventory does not establish which files are essential game payload or whether the larger set is mainly a localization difference. Comparing the contents inside `DATA2.CAB` and `DATA3.CAB` is still needed before making that claim.

The English-labelled BIN/CUE has the same ISO volume ID as the Polish image. `BLOODLIN.MSI`, `DATA1.CAB`, and `SETUP.EXE` match the Polish copies by SHA-256. Its local `4EnglishText.txt` instructs replacing the installed `Czech` folder and says the menu may need another launch before English appears. Treat it as a Polish installer with an English text patch, rather than evidence of a separate English retail payload.

## Read-only inspection results

The inventory tool successfully read the Czech, Polish and English-labelled images. The Czech ISO has volume ID `BLOODLINECZ` and three root entries, including a large SETUP.EXE. The Polish ISO and English-labelled BIN both have volume ID `bloodline` and 21 entries including directories. Both list BLOODLIN.MSI, DATA1.CAB, SETUP.EXE and DirectX 9 setup files with matching reported sizes.

Selected logical file contents were also compared using SHA-256, reading 2048-byte user data from each raw BIN sector. All three matched between the Polish ISO and English-labelled BIN:

| File | SHA-256 |
| --- | --- |
| BLOODLIN.MSI | `382db8c221c8529d4b55e563ec9164fbdecf2dff7410f737f8c74bbd8a8c6036` |
| DATA1.CAB | `9b0965226b68e9d0217b5cf2ee7fe55cf4c1f4e01ccd9a50afc99da7a121b016` |
| SETUP.EXE | `a5788939a2c928a1a9458aefb161e795a64b1c14b2ec8343035b8fd40850a503` |

These matching installer files suggest the English-labelled set may use the same Polish payload. Other files and the full images have not been compared. The Polish payload was later extracted for an [isolated startup test](playtest.md).

The separate subtitle map fix contains `mapa_17.tsf` and `mapa_33.tsf`. Check their compatibility before applying them.

## Installer metadata

The Polish MSI was copied into an ignored local inspection directory and queried read-only through Windows Installer's database API. ProductName is Bloodline and ProductVersion is 1.00.0000. The File table contains Bloodline.exe, and the directory table places INSTALLDIR under Softplanet/Bloodline. The MSI also says to use SETUP.EXE for installation. No installer was executed. MSI product version does not establish the executable hash or runtime compatibility.

## Next inspection

The executable was subsequently extracted from the verified Polish CAB into a temporary folder for read-only inspection. Its SHA-256 is `d2ce3c0bb2b3efa69852ab0a0d237fd159f999cd24a5b71aa0aad4a5ba6781a6`. It is a 32-bit PE with preferred image base `0x400000`. The launcher uses this fingerprint to gate installation of Sui's build-specific hooks. A later isolated startup test reached the main menu with the portable Sui fix.

Read ISO directory trees with the inventory tool. For MDF/MDS use a trusted compatible reader on copies and record track layout. Hash discs and installed executables locally, compare clean versus modified builds, and record installer behavior. Do not publish disc images, binaries, dialogue, textures or audio. The source archive labels and file counts do not establish successful installation or playability.
