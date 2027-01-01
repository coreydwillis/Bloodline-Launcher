# PsyNet UI preview

[PsyNet UI](https://github.com/coreydwillis/psynet-ui) provides the in-game UI core used by the Brain Tumbler work. Psylaunch provides the pre-game launcher. The pinned PsyNet UI revision is `9bb1ed15ecde12fac2840e69a6fb743565c5311a`.

The [headless preview](../tools/psynet-preview/preview.cpp) links the real C++17 core, configures the single-player quick menu, supplies a disabled compatibility row, and builds a draw list. Its test checks that multiplayer tabs are absent and the draw list is populated.

The [Windows OpenGL renderer](../tools/psynet-preview/overlay_gl.cpp) is a separate static library. It draws the core's geometry and font atlas into the current compatibility context, clips text, and restores the fixed-function state it changes. A hidden, test-owned WGL context verifies pixels, clipping, state restoration and a real single-player menu draw list. It does not open or modify Bloodline.

The [menu bridge](../tools/psynet-preview/bloodline_menu.h) provides a single-player gamma menu. It queues one request at a time for the game integration to apply and acknowledge. It never writes files or changes game state itself. Gamma controls remain disabled until the host supplies a valid observed value and declares support. Tests cover request completion, limits and focus loss. The host must marshal calls to the owning thread and implement input capture and persistence.

```powershell
.\tools\Build-PsyUIPreview.ps1
```

This requires CMake, Python 3, Git and the Visual Studio x86 C++ tools. The script uses an ignored checkout and build directory. The preview has no game hook or graphics backend. It does not change the game or provide an in-game menu.

Sui's source uses a `SwapBuffers` detour for gamma. The renderer is not connected to that detour. A game integration still needs to confirm the correct framebuffer and context at the hook, route input without disrupting the game, and implement supported host actions. Call the renderer only on the context's owning thread and release its texture while that context is current. Test focus loss, resizing, context recreation and game exit before enabling an overlay in play. Launcher settings remain available independently.
