# Multi-edition installs and mixable assets

## Feasibility

The launcher can be extended to support more game editions and player-selected combinations of text, voices, music, textures, and map files. Its current installer and compatibility overlays are deliberately pinned to the inspected Polish executable. They do not yet establish that files from the Polish, Czech, and Russian releases can be mixed safely.

The current checks explain the boundary:

- `launcher/iso_install.py` accepts the inspected Polish MSI and `DATA1.CAB` by exact SHA-256. It verifies the extracted executable before publishing the install. A second edition or a different disc layout is rejected.
- `launcher/fix_manager.py` identifies the one verified Polish executable by full-file hash. Compatibility hooks are tied to that executable.
- `launcher/text_overlay.py` requires that executable, a 185-file text-set fingerprint, and matching filenames in the installed `Czech` directory.
- `launcher/music_overlay.py` requires that executable plus fingerprints of both the 68 replacement WAVs and all 68 original WAVs.
- The music and text layers each have reversible backups and journals. They currently manage separate named feature groups. There is no shared component catalog or profile builder yet.
- The UI already lets a player choose text and music source folders, but selecting a source does not imply that its contents are compatible with every installed edition.

The source English patch is associated with Polish playtesting. It contains 185 text files suitable for the verified Polish executable, plus separate map, texture, music, and dialogue files. The English-labelled BIN/CUE is a Polish installer with another text revision. Among 185 matching filenames, 52 text files are byte-identical to the fixes archive and 133 differ. It is useful evidence that text revisions can be separated from a game installer, though the second revision needs its own fingerprint and test coverage.

## Russian base question

The local Russian set is a two-disc MDF/MDS set. Disc 1 contains `DATA1.CAB` and `DATA2.CAB`. Disc 2 contains `DATA3.CAB` and setup/support payload. The three cabinets total about 673 million bytes, or 642 MiB. `DATA3.CAB` alone is about 453 million bytes, or 432 MiB. This establishes a different, split installer layout. It does not establish that the Russian game has more campaign content or that the larger cabinets are all game resources.

The cabinet file tables and installed Russian tree have not been extracted and compared with Polish and Czech. That comparison is the evidence needed before recommending Russian as a superset base. Until then, the Polish base is the known path for compatibility fixes and English text. The Russian base is a viable investigation target, not a confirmed superset.

To answer the content question, extract the Russian installer into an isolated staging install, then inventory relative paths, sizes, and hashes for all three editions. Compare executable identity, maps, scripts, text directories, voice/audio trees, textures, and videos separately. For same-name files with different hashes, inspect format and references before deciding whether they are language variants, fixes, or unique content. Test startup and a representative route through any maps that differ. Preserve the original disc set and leave the existing Polish install unchanged.

## Better player-facing model

Keep the selected game edition and the chosen language/audio mix as separate decisions. A straightforward setup flow would be:

1. **Choose a base game.** Find an installed copy or select the original disc/ISO files. Identify the edition from an installer and executable manifest. For multi-disc media, ask for the next disc only when the installer requests it.
2. **Choose components.** Offer separate choices for text, voices, music level, texture fixes, and gameplay/map fixes. Each option describes what it changes and whether it has been tested with the selected base.
3. **Review a plain-language summary.** Show the selected base and every planned component, the source version, matched file count, skipped files, and compatibility status. Explain interactions such as the missing-subtitle maps and the English dub.
4. **Build a separate play profile.** Copy or stage the chosen base into a launcher-managed profile, apply the requested components in a declared order, verify hashes, and retain a manifest. Do not silently mutate another edition or replace the user's original install.
5. **Switch and restore easily.** Let the player select a named profile from Home. Provide a clear restore-to-base action and keep the source install available. Rebuild a profile from its manifest when selections change.

For an initial release, the screen can stay compact with a base selector and a few cards. A player who wants Polish text and original Russian audio would choose the Russian base, Polish text if that combination passes validation, and original voices. English text and the existing English dub would be separate choices. Original assets should remain the default for any component without a verified patch.

## Compatibility policy

Every component should carry a manifest with its source edition, allowed destination editions, source file hashes, expected destination paths, expected original hashes or accepted signatures, and tested status. Installation should compare the exact target files before writing. A file with a different base hash should be shown as unsupported or skipped with an explanation. Do not use filenames alone to identify compatibility.

Keep the statuses simple in the UI:

- **Verified** means tested with this base and component combination.
- **Likely compatible** means file structure and references match, but gameplay testing is incomplete.
- **Unverified** means the launcher can inspect and preview files but does not apply them automatically.
- **Unavailable** means required destination files or source media are missing.

One overlay engine should coordinate component ownership. It should reject conflicting replacements to the same target unless the user chooses a documented order, save the pristine base bytes once, and restore only when the current file still matches the launcher-managed content. Each profile should record which components contributed each file. This avoids two independent restore buttons overwriting one another's work.

## Incremental implementation path

1. Add read-only edition identification for existing game folders using executable and selected resource hashes. Do not widen the Sui fix guard yet.
2. Build manifests for Polish, Czech, Russian, and the English-labelled text revision from user-owned installs. Keep unknown editions inspectable without modifying them.
3. Add a preview-only asset comparison tool that maps source files to target files and reports exact, different, and missing matches. Use it to test language and voice combinations.
4. Add isolated profiles and a single reversible component manager after at least two editions have complete manifests and smoke tests.
5. Enable each component/base combination individually as it passes launch, menu, save/load, dialogue, and representative-map checks.

The install-from-media flow also needs a separate backend for Czech and Russian media. Russian support requires understanding the MDS/MDF tracks and the split cabinet layout. The existing Polish ISO reader only handles 2048-byte ISO 9660 images with the expected MSI and one cabinet.

## Current recommendation

Keep the current verified Polish path intact. Add version-aware profiles around it rather than broadening its executable checks in place. Investigate the Russian cabinets and install tree before selecting a Russian base. The desired combination model is technically feasible, while safe support for each edition and language pair depends on file-level manifests and playtesting.
