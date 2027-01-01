# PsyNet UI preview

[PsyNet UI](https://github.com/coreydwillis/psynet-ui) provides the in-game UI core used by the Brain Tumbler work. Psylaunch provides the pre-game launcher. The pinned PsyNet UI revision is `9bb1ed15ecde12fac2840e69a6fb743565c5311a`.

The [headless preview](../tools/psynet-preview/preview.cpp) links the real C++17 core, configures the single-player quick menu, supplies a disabled compatibility row, and builds a draw list. Its test checks that multiplayer tabs are absent and the draw list is populated.

```powershell
.\tools\Build-PsyUIPreview.ps1
```

This requires CMake, Python 3, Git and the Visual Studio x86 C++ tools. The script uses an ignored checkout and build directory. The preview has no game hook or graphics backend. It does not change the game or provide an in-game menu.

An in-game integration needs a verified render/input boundary for the Polish executable, a compatible graphics backend, and a host implementation for supported actions. Keep the launcher settings usable independently. Validate input capture and restore graphics state before enabling an overlay in play.
