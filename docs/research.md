# Research and sources

## Identity

Zima Software developed the Windows first-person survival horror game. It is distinct from Vampire: The Masquerade – Bloodlines. MobyGames lists Czech, Polish and Russian releases, with 2005 dates. PCGamingWiki lists a December 2004 Windows release and names the engine T.O.S.H. Treat release dates as region-dependent until verified against packaging.

## Sources

- [PCGamingWiki Bloodline](https://www.pcgamingwiki.com/wiki/Bloodline) documents Sui's fix, text translations, configuration, save locations and loading problems.
- [Internet Archive item](https://archive.org/details/bloodline-game) describes a Russian rip and links a fan translation. Its description is not a license or proof of authenticity.
- [MobyGames](https://www.mobygames.com/game/39930/bloodline/) and [release listings](https://www.mobygames.com/game/39930/bloodline/releases/) identify the game and regional publishers.
- [Sui's fix source](https://github.com/SuiMachine/Bloodline-Sui-Fix) is MIT-licensed. The README reports Polish-only testing. Its dinput8 proxy includes window selection, aspect ratio, path handling, caching, mouse, alt-tab and gamma changes. Some changes are marked AI-assisted by its author. Audit code and dependencies before redistribution.
- [PCGamingWiki updated English patch](https://community.pcgamingwiki.com/files/file/3405-bloodline-updated-english-patch-with-dubbing/) describes translated text, subtitle/map fixes, texture fixes and quieter music. Its generated dub must be excluded. The supplied readme says Polish was playtested and Czech/Russian compatibility is unknown.
- [GamePressure](https://www.gamepressure.com/games/bloodline/z21386) lists Sui's fix as a mod.

## GitHub investigation

GitHub repository searches for `bloodline zima`, `bloodline TOSH`, `bloodline decompilation`, `bloodline recompilation` and `bloodline sui fix` found the relevant public fix above. The decompilation and recompilation results referred to *Vampire: The Masquerade – Bloodlines*, a different game. No public decompilation, recompilation or full source port for Zima’s Bloodline was identified. Search results can change and do not establish that no project exists.

The Sui project is a binary compatibility hook layer. It supplies useful evidence and fixes but does not recover the game engine source. The current plan uses the original executable, with a separately tracked investigation into portability and source recovery.

The [bloodlines-decomp research repository](https://github.com/coreydwillis/bloodlines-decomp) tracks source recovery for Zima’s Bloodline. It begins with a PE inventory, a verified Polish fingerprint and a staged recovery plan. Native builds remain a research goal.

Framework references include [Psylaunch](https://github.com/coreydwillis/Psylaunch), [Brain Tumbler](https://github.com/coreydwillis/brain-tumbler), and [PsyNet UI](https://github.com/coreydwillis/psynet-ui). Psylaunch provides the pre-game shell and adapter contract. PsyNet UI provides the in-game core and single-player menu support. The [headless preview](psynet-ui.md) exercises its C++ API.

## Known issues to verify

| Report | Candidate approach | Evidence / caution |
| --- | --- | --- |
| Explorer / taskbar breaks | Sui window selection fix | PCGamingWiki and Sui README |
| Aspect ratio and desktop resolution | Sui widescreen and resolution suppression | Test every display mode and final level |
| Random folders / path corruption | Sui path handling and cache | Avoid administrator privileges; inspect writes |
| Long loading | Sui path cache | Benchmark cold and warm loads before considering texture relocation |
| Missing subtitles | English text and optional Czech map replacements | Polish map fix may cut off original voice lines |
| Loud music | Separate volume adjustment or optional asset-level fix | Verify supported controls before changing audio assets |
| Subtitles intermittently absent | Test translated text and map triggers | PCGamingWiki reports subtitle issues |

PCGamingWiki also describes moving texture folders to improve loading. Do not automate destructive deletion. Investigate the cache and preserve originals before considering a reversible alternative.
