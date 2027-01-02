#pragma once
#include <windows.h>
#include <cstring>

// Polish 1.0.0.0 only. Skip the camera traversal when the selected nested
// child points to the invalid entity index -1. The game passes it to vector::at.
static const DWORD BloodlineCameraResume = 0x5F111B;
static const DWORD BloodlineCameraSkip = 0x5F181C;
__declspec(naked) static void BloodlineCameraGuard()
{
    __asm {
        mov ecx, dword ptr ds:[0x6D1B6C]
        mov edx, dword ptr [ecx+0x4F0]
        mov eax, dword ptr ds:[0x743D4C]
        cmp eax, -1
        je skip_update
        mov ecx, dword ptr [edx+eax*4]
        mov edx, dword ptr [ecx+0x0C]
        mov eax, dword ptr ds:[0x743D48]
        cmp eax, -1
        je skip_update
        mov ecx, dword ptr [edx+eax*4]
        cmp dword ptr [ecx+0x34], -1
        je skip_update
        mov ecx, dword ptr ds:[0x6D1B6C]
        jmp dword ptr [BloodlineCameraResume]
    skip_update:
        jmp dword ptr [BloodlineCameraSkip]
    }
}

static bool InstallBloodlineStartupGuard()
{
    if ((DWORD)GetModuleHandleW(nullptr) != 0x400000) return false;
    BYTE *site = (BYTE *)0x5F1115;
    const BYTE expected[] = {0x8B, 0x0D, 0x6C, 0x1B, 0x6D, 0x00};
    if (std::memcmp(site, expected, sizeof(expected)) != 0) return false;
    DWORD protection = 0, ignored = 0;
    if (!VirtualProtect(site, sizeof(expected), PAGE_EXECUTE_READWRITE, &protection)) return false;
    BYTE patch[sizeof(expected)] = {0xE9, 0, 0, 0, 0, 0x90};
    DWORD relative = (DWORD)&BloodlineCameraGuard - ((DWORD)site + 5);
    std::memcpy(patch + 1, &relative, sizeof(relative));
    std::memcpy(site, patch, sizeof(patch));
    FlushInstructionCache(GetCurrentProcess(), site, sizeof(patch));
    VirtualProtect(site, sizeof(expected), protection, &ignored);
    return true;
}
