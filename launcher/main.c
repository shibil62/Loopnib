// Native Windows entry point. Keep user paths out of the setup shell.
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <shellapi.h>
#include <wchar.h>

static int fail(const wchar_t *message){
    MessageBoxW(NULL,message,L"Loopnib",MB_ICONERROR|MB_OK);
    return 1;
}
int WINAPI WinMain(HINSTANCE app,HINSTANCE prior,LPSTR unused,int show){
    static wchar_t root[32768], command[32768], shell[32768], project[32768];
    int argc;
    LPWSTR *args=CommandLineToArgvW(GetCommandLineW(),&argc);
    if(!args) return fail(L"Could not parse launch arguments.");
    if(argc>1){
        DWORD n=GetFullPathNameW(args[1],32768,project,NULL);
        if(!n || n>32000 || wcschr(project,L'"') || GetFileAttributesW(project)==INVALID_FILE_ATTRIBUTES)
            return fail(L"Cannot find that project. Open Loopnib and use Open.");
    }
    LocalFree(args);
    DWORD n=GetModuleFileNameW(NULL,root,32768);
    if(!n || n>=32768 || !wcsrchr(root,L'\\'))return fail(L"Cannot locate application folder.");
    *wcsrchr(root,L'\\')=0;
    if(!SetCurrentDirectoryW(root)||GetFileAttributesW(L"src\\main.py")==INVALID_FILE_ATTRIBUTES)
        return fail(L"Extract the full ZIP first. Keep Loopnib.exe alongside src and resources.");
    SetEnvironmentVariableW(L"PYTHONHOME",NULL);
    SetEnvironmentVariableW(L"PYTHONPATH",NULL);
    SetEnvironmentVariableW(L"PYTHONNOUSERSITE",L"1");
    STARTUPINFOW si={sizeof(si)};
    PROCESS_INFORMATION pi={0};
    if(GetFileAttributesW(L".runtime\\ready")==INVALID_FILE_ATTRIBUTES ||
       GetFileAttributesW(L".runtime\\tools\\pythonw.exe")==INVALID_FILE_ATTRIBUTES){
        n=GetSystemDirectoryW(shell,32768);
        if(!n||n>32750)return fail(L"Cannot locate Windows command processor.");
        wcscat(shell,L"\\cmd.exe");
        wcscpy(command,L"cmd.exe /d /c build.cmd");
        if(!CreateProcessW(shell,command,NULL,NULL,FALSE,CREATE_NEW_CONSOLE,NULL,root,&si,&pi))
            return fail(L"Cannot start setup. Run build.cmd in the extracted folder.");
        WaitForSingleObject(pi.hProcess,INFINITE);
        DWORD result=1;
        GetExitCodeProcess(pi.hProcess,&result);
        CloseHandle(pi.hProcess); CloseHandle(pi.hThread);
        if(result || GetFileAttributesW(L".runtime\\ready")==INVALID_FILE_ATTRIBUTES)
            return fail(L"Setup failed. Check your connection and retry build.cmd.");
    }
    wcscpy(command,L"\".runtime\\tools\\pythonw.exe\" src\\main.py");
    if(*project){wcscat(command,L" \"");wcscat(command,project);wcscat(command,L"\"");}
    if(!CreateProcessW(L".runtime\\tools\\pythonw.exe",command,NULL,NULL,FALSE,0,NULL,root,&si,&pi))
        return fail(L"Could not start Loopnib. Run build.cmd to repair setup.");
    CloseHandle(pi.hThread);CloseHandle(pi.hProcess);
    return 0;
}
