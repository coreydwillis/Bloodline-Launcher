# Bloodline Launcher

Unofficial preservation and launcher research for Zima Software's Windows survival horror game *Bloodline* (2004–2005). The goal is to retain the original game and presentation, fix compatibility issues, and offer optional enhancements through Psylaunch and PsyUI conventions.

## Status

Research and prototype planning. No playable launcher or verified binary patches are shipped yet. Start with the [research index](docs/research.md), [disc inventory](docs/discs.md), and [implementation plan](docs/roadmap.md).

## Local research

Disc images and extracted community patches belong outside version control. The workspace may contain them alongside this repository. Use your own legally obtained game copy. The inventory tool reads ISO 9660 and MODE1/2352 BIN images without modifying them:

```powershell
.\tools\Get-DiscInventory.ps1 -Path 'C:\path\to\disc.iso'
.\tools\Get-DiscInventory.ps1 -Path 'C:\path\to\disc.bin' -Sha256
```

MDF/MDS support is not implemented. The tool does not mount, install or patch anything. See the plan for isolated installation and compatibility tests.

## Direction

Use the original Windows executable first. Evaluate Sui's fix against clean installs, keep original files backed up, and make optional changes reversible. English support should use text and subtitles with original voices. No AI-generated voiceovers are included or planned.

The framework integration is described in [launcher notes](docs/launcher.md). This project is unofficial and contains no game assets.
