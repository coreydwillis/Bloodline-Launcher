// Local diagnostic launcher. Build as x86 to match Bloodline.
#include <windows.h>
#include <dbghelp.h>
#include <psapi.h>
#include <cstdio>
#include <share.h>
#include <string>
#include <vector>

static FILE *logFile;
static HANDLE process;
static std::wstring output;
static void moduleAt(DWORD address);
static void dump(const DEBUG_EVENT &event, const char *name);
struct Breakpoint { BYTE *address; BYTE original; };
static std::vector<Breakpoint> breakpoints;

static void armBoundsCheck()
{
    // The verified Polish executable uses this branch only when its array index is invalid.
    BYTE *address = (BYTE *)0x4179D4, original = 0, trap = 0xCC;
    SIZE_T count = 0;
    DWORD old = 0, ignored = 0;
    if (!ReadProcessMemory(process, address, &original, 1, &count) || original != 0x8B ||
        !VirtualProtectEx(process, address, 1, PAGE_EXECUTE_READWRITE, &old)) return;
    BOOL ok = WriteProcessMemory(process, address, &trap, 1, &count);
    VirtualProtectEx(process, address, 1, old, &ignored);
    FlushInstructionCache(process, address, 1);
    if (ok) breakpoints.push_back({address, original});
}

static void exceptionDetails(const DEBUG_EVENT &event)
{
    const auto &record = event.u.Exception.ExceptionRecord;
    for (DWORD i = 0; i < record.NumberParameters && i < EXCEPTION_MAXIMUM_PARAMETERS; ++i)
        fprintf(logFile, "  parameter[%lu]=0x%08lX\n", i, (DWORD)record.ExceptionInformation[i]);
    if (record.ExceptionCode == 0xE06D7363 && record.NumberParameters >= 3) {
        DWORD array = 0, type = 0, descriptor = 0;
        SIZE_T read = 0;
        auto read32 = [&](DWORD address, DWORD &value) {
            return ReadProcessMemory(process, (void *)(ULONG_PTR)address, &value, sizeof(value), &read) && read == sizeof(value);
        };
        if (read32((DWORD)record.ExceptionInformation[2] + 12, array) && array &&
            read32(array + 4, type) && type && read32(type + 4, descriptor) && descriptor) {
            char name[256] = {};
            ReadProcessMemory(process, (void *)(ULONG_PTR)(descriptor + 8), name, sizeof(name) - 1, &read);
            fprintf(logFile, "  C++ type=%s\n", name);
        }
    }
    HANDLE thread = OpenThread(THREAD_GET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, event.dwThreadId);
    CONTEXT context = {};
    context.ContextFlags = CONTEXT_FULL;
    if (thread && GetThreadContext(thread, &context)) {
        DWORD words[256] = {};
        SIZE_T read = 0;
        if (ReadProcessMemory(process, (void *)(ULONG_PTR)context.Esp, words, sizeof(words), &read)) {
            for (unsigned i = 0; i < read / sizeof(DWORD); ++i) {
                if (words[i] >= 0x400000 && words[i] < 0x800000) {
                    fprintf(logFile, "  esp+0x%X=0x%08lX", i * 4, words[i]);
                    moduleAt(words[i]);
                    fprintf(logFile, "\n");
                }
            }
        }
    }
    if (thread) CloseHandle(thread);
}

static void breakpointAt(HMODULE remote, const char *name)
{
    HMODULE local = GetModuleHandleW(L"user32.dll");
    FARPROC function = local ? GetProcAddress(local, name) : nullptr;
    if (!function) return;
    BYTE *address = (BYTE *)remote + ((BYTE *)function - (BYTE *)local);
    BYTE original = 0, trap = 0xCC;
    SIZE_T count = 0;
    DWORD old = 0;
    if (!ReadProcessMemory(process, address, &original, 1, &count) ||
        !VirtualProtectEx(process, address, 1, PAGE_EXECUTE_READWRITE, &old)) return;
    BOOL ok = WriteProcessMemory(process, address, &trap, 1, &count);
    DWORD ignored;
    VirtualProtectEx(process, address, 1, old, &ignored);
    FlushInstructionCache(process, address, 1);
    if (ok) {
        breakpoints.push_back({address, original});
        fprintf(logFile, "armed %s at 0x%08lX\n", name, (DWORD)(ULONG_PTR)address);
    }
}

static bool handleBreakpoint(const DEBUG_EVENT &event, DWORD address)
{
    for (auto it = breakpoints.begin(); it != breakpoints.end(); ++it) {
        if ((DWORD)(ULONG_PTR)it->address != address) continue;
        HANDLE thread = OpenThread(THREAD_GET_CONTEXT | THREAD_SET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, event.dwThreadId);
        CONTEXT context = {};
        context.ContextFlags = CONTEXT_FULL;
        if (!thread || !GetThreadContext(thread, &context)) {
            if (thread) CloseHandle(thread);
            return false;
        }
        fprintf(logFile, "diagnostic breakpoint=0x%08lX eax=0x%08lX ebp=0x%08lX\n", address, context.Eax, context.Ebp);
        if (address == 0x4179D4) {
            DWORD index = 0, array = 0, activeChild = 0;
            SIZE_T read = 0;
            ReadProcessMemory(process, (void *)(ULONG_PTR)(context.Ebp + 8), &index, 4, &read);
            ReadProcessMemory(process, (void *)(ULONG_PTR)(context.Ebp - 4), &array, 4, &read);
            ReadProcessMemory(process, (void *)(ULONG_PTR)0x743D48, &activeChild, 4, &read);
            fprintf(logFile, "array size=%lu index=%lu array=0x%08lX activeChild=0x%08lX\n",
                    context.Eax, index, array, activeChild);
        }
        DWORD words[64] = {};
        SIZE_T count = 0;
        if (ReadProcessMemory(process, (void *)(ULONG_PTR)context.Esp, words, sizeof(words), &count)) {
            for (unsigned i = 0; i < count / sizeof(DWORD); ++i) {
                // The inspected game image is linked at 0x400000.
                if (words[i] >= 0x400000 && words[i] < 0x800000) {
                    fprintf(logFile, "  esp+0x%X=0x%08lX", i * 4, words[i]);
                    moduleAt(words[i]);
                    fprintf(logFile, "\n");
                }
            }
        }
        dump(event, "exception");
        SIZE_T written;
        DWORD old, ignored;
        if (VirtualProtectEx(process, it->address, 1, PAGE_EXECUTE_READWRITE, &old)) {
            WriteProcessMemory(process, it->address, &it->original, 1, &written);
            VirtualProtectEx(process, it->address, 1, old, &ignored);
            FlushInstructionCache(process, it->address, 1);
        }
        context.Eip = address;
        SetThreadContext(thread, &context);
        CloseHandle(thread);
        breakpoints.erase(it);
        return true;
    }
    return false;
}

static void moduleAt(DWORD address)
{
    HMODULE modules[1024];
    DWORD bytes = 0;
    if (!EnumProcessModules(process, modules, sizeof(modules), &bytes)) return;
    for (DWORD i = 0; i < bytes / sizeof(HMODULE) && i < 1024; ++i) {
        MODULEINFO info = {};
        if (!GetModuleInformation(process, modules[i], &info, sizeof(info))) continue;
        DWORD base = (DWORD)(ULONG_PTR)info.lpBaseOfDll;
        if (address >= base && address - base < info.SizeOfImage) {
            char name[MAX_PATH] = {};
            GetModuleBaseNameA(process, modules[i], name, MAX_PATH);
            fprintf(logFile, " module=%s+0x%lX", name, address - base);
            return;
        }
    }
}

static void dump(const DEBUG_EVENT &event, const char *name)
{
    HANDLE thread = OpenThread(THREAD_GET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, event.dwThreadId);
    CONTEXT context = {};
    context.ContextFlags = CONTEXT_FULL;
    EXCEPTION_RECORD record = event.u.Exception.ExceptionRecord;
    EXCEPTION_POINTERS pointers = { &record, &context };
    MINIDUMP_EXCEPTION_INFORMATION exception = { event.dwThreadId, &pointers, FALSE };
    bool haveContext = thread && GetThreadContext(thread, &context);
    std::wstring path = output + L"\\" + (name[0] == 'e' ? L"exception.dmp" : L"exit.dmp");
    HANDLE file = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file != INVALID_HANDLE_VALUE) {
        BOOL ok = MiniDumpWriteDump(process, event.dwProcessId, file,
            static_cast<MINIDUMP_TYPE>(MiniDumpWithThreadInfo | MiniDumpWithUnloadedModules),
            haveContext && name[0] == 'e' ? &exception : nullptr, nullptr, nullptr);
        fprintf(logFile, "dump %s: %s error=%lu\n", name, ok ? "written" : "failed", ok ? 0 : GetLastError());
        CloseHandle(file);
    } else fprintf(logFile, "dump %s: create failed error=%lu\n", name, GetLastError());
    if (thread) CloseHandle(thread);
}

int wmain(int argc, wchar_t **argv)
{
    if (argc != 3) { fwprintf(stderr, L"Usage: BloodlineDebug.exe GAME_DIR NEW_OUTPUT_DIR\n"); return 2; }
    output = argv[2];
    if (!CreateDirectoryW(output.c_str(), nullptr)) return 3; // Never overwrite a previous capture.
    std::wstring logPath = output + L"\\debug.log";
    logFile = _wfsopen(logPath.c_str(), L"w", _SH_DENYNO);
    if (!logFile) return 4;
    setvbuf(logFile, nullptr, _IONBF, 0);
    std::wstring exe = std::wstring(argv[1]) + L"\\Bloodline.exe";
    STARTUPINFOW startup = {};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION pi = {};
    if (!CreateProcessW(exe.c_str(), nullptr, nullptr, nullptr, FALSE, DEBUG_ONLY_THIS_PROCESS,
                        nullptr, argv[1], &startup, &pi)) {
        fprintf(logFile, "CreateProcess failed: %lu\n", GetLastError()); fclose(logFile); return 5;
    }
    process = pi.hProcess;
    LoadLibraryW(L"user32.dll");
    bool initialBreakpoint = true, done = false, dumped = false;
    while (!done) {
        DEBUG_EVENT event = {};
        if (!WaitForDebugEvent(&event, INFINITE)) {
            fprintf(logFile, "WaitForDebugEvent failed: %lu\n", GetLastError()); break;
        }
        DWORD disposition = DBG_CONTINUE;
        switch (event.dwDebugEventCode) {
        case CREATE_PROCESS_DEBUG_EVENT:
            if (event.u.CreateProcessInfo.hFile) CloseHandle(event.u.CreateProcessInfo.hFile);
            if ((ULONG_PTR)event.u.CreateProcessInfo.lpBaseOfImage == 0x400000) armBoundsCheck();
            break;
        case LOAD_DLL_DEBUG_EVENT:
            {
                char module[MAX_PATH] = {};
                HMODULE base = (HMODULE)event.u.LoadDll.lpBaseOfDll;
                GetModuleBaseNameA(process, base, module, MAX_PATH);
                if (_stricmp(module, "user32.dll") == 0) {
                    breakpointAt(base, "MessageBoxA");
                    breakpointAt(base, "MessageBoxW");
                    breakpointAt(base, "MessageBoxExA");
                    breakpointAt(base, "MessageBoxExW");
                }
            }
            if (event.u.LoadDll.hFile) CloseHandle(event.u.LoadDll.hFile);
            break;
        case EXCEPTION_DEBUG_EVENT: {
            const auto &ex = event.u.Exception;
            DWORD code = ex.ExceptionRecord.ExceptionCode;
            DWORD address = (DWORD)(ULONG_PTR)ex.ExceptionRecord.ExceptionAddress;
            if (initialBreakpoint && code == EXCEPTION_BREAKPOINT) { initialBreakpoint = false; break; }
            if (code == EXCEPTION_BREAKPOINT && handleBreakpoint(event, address)) break;
            fprintf(logFile, "exception code=0x%08lX address=0x%08lX thread=%lu firstChance=%lu",
                    code, address, event.dwThreadId, ex.dwFirstChance);
            moduleAt(address);
            fprintf(logFile, "\n");
            if (!dumped && (code == EXCEPTION_ACCESS_VIOLATION || !ex.dwFirstChance)) {
                exceptionDetails(event);
                dump(event, "exception"); dumped = true;
            }
            disposition = DBG_EXCEPTION_NOT_HANDLED;
            break;
        }
        case EXIT_PROCESS_DEBUG_EVENT:
            fprintf(logFile, "exit code=0x%08lX\n", event.u.ExitProcess.dwExitCode);
            done = true;
            break;
        }
        ContinueDebugEvent(event.dwProcessId, event.dwThreadId, disposition);
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    fclose(logFile);
    return 0;
}
