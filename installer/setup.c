// Per-user bootstrapper. The bundled app archive is extracted to a unique staging
// folder. The existing installation, if any, is never replaced.
#define UNICODE
#define _UNICODE
#define COBJMACROS
#include <windows.h>
#include <shlobj.h>
#include <commctrl.h>
#include <shellapi.h>
#include <wchar.h>
#include <stdio.h>
static const WCHAR title[]=L"Loopnib Setup";
static WCHAR base[MAX_PATH],stage[MAX_PATH],dest[MAX_PATH],sys[MAX_PATH];
static int failure(const WCHAR *reason){
    WCHAR text[1200];
    swprintf(text,1200,L"%ls\n\nSetup folder\n%ls",reason,stage);
    MessageBoxW(NULL,text,title,MB_OK|MB_ICONERROR);
    return 1;
}
static BOOL run(const WCHAR *tool,const WCHAR *args){
    WCHAR exe[512],command[4096];
    swprintf(exe,512,L"%ls\\%ls",sys,tool);
    swprintf(command,4096,L"\"%ls\" %ls",exe,args);
    STARTUPINFOW si={sizeof(si)};
    PROCESS_INFORMATION pi={0};
    if(!CreateProcessW(exe,command,NULL,NULL,FALSE,CREATE_NO_WINDOW,NULL,stage,&si,&pi))return FALSE;
    DWORD code=1;
    MSG msg;
    while(MsgWaitForMultipleObjects(1,&pi.hProcess,FALSE,INFINITE,QS_ALLINPUT)==WAIT_OBJECT_0+1){
        while(PeekMessageW(&msg,NULL,0,0,PM_REMOVE)){TranslateMessage(&msg);DispatchMessageW(&msg);}
    }
    GetExitCodeProcess(pi.hProcess,&code);
    CloseHandle(pi.hProcess);CloseHandle(pi.hThread);
    return code==0;
}
static INT_PTR CALLBACK ui(HWND window,UINT msg,WPARAM wp,LPARAM lp){
    if(msg==WM_INITDIALOG){SendDlgItemMessageW(window,101,PBM_SETMARQUEE,TRUE,35);return TRUE;}
    return msg==WM_CLOSE;
}
int WINAPI WinMain(HINSTANCE app,HINSTANCE prev,LPSTR unused,int show){
    if(SHGetFolderPathW(NULL,CSIDL_LOCAL_APPDATA,NULL,SHGFP_TYPE_CURRENT,base)!=S_OK ||
       wcslen(base)>155 || !GetSystemDirectoryW(sys,MAX_PATH))return failure(L"Cannot locate local app folders.");
    wcscat(base,L"\\Programs");
    swprintf(dest,MAX_PATH,L"%ls\\Loopnib-1.0.0",base);
    if(GetFileAttributesW(dest)!=INVALID_FILE_ATTRIBUTES)
        return failure(L"Loopnib 1.0.0 already has an installation folder. Use the Start menu or rename the existing folder before reinstalling.");
    if(MessageBoxW(NULL,L"Install Loopnib 1.0.0 for this Windows account?\n\nSetup will install the editor under Local AppData / Programs and create a Start menu shortcut.\n\nAllow about 200 MB of downloads and 1 GB free disk space. No administrator access is needed.",title,MB_OKCANCEL|MB_ICONINFORMATION)!=IDOK)return 0;
    CreateDirectoryW(base,NULL);
    swprintf(stage,MAX_PATH,L"%ls\\Loopnib-stage-%lu-%lu",base,GetCurrentProcessId(),GetTickCount());
    if(!CreateDirectoryW(stage,NULL))return failure(L"Cannot create setup folder.");
    WCHAR payload[MAX_PATH];
    swprintf(payload,MAX_PATH,L"%ls\\app.zip",stage);
    HRSRC res=FindResourceW(app,MAKEINTRESOURCEW(200),RT_RCDATA);
    if(!res)return failure(L"Missing app package.");
    DWORD len=SizeofResource(app,res),written=0;
    const void *ptr=LockResource(LoadResource(app,res));
    HANDLE file=CreateFileW(payload,GENERIC_WRITE,0,NULL,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
    if(!ptr||file==INVALID_HANDLE_VALUE)return failure(L"Cannot prepare app package.");
    BOOL ok=WriteFile(file,ptr,len,&written,NULL);
    CloseHandle(file);
    if(!ok||written!=len)return failure(L"Cannot write app package.");
    INITCOMMONCONTROLSEX controls={sizeof(controls),ICC_PROGRESS_CLASS};
    InitCommonControlsEx(&controls);
    HWND dialog=CreateDialogParamW(app,MAKEINTRESOURCEW(201),NULL,ui,0);
    if(dialog)ShowWindow(dialog,SW_SHOW);
    const WCHAR *ps=L"WindowsPowerShell\\v1.0\\powershell.exe";
    ok=run(ps,L"-NoProfile -NonInteractive -Command \"$ErrorActionPreference='Stop'; Expand-Archive -LiteralPath app.zip -DestinationPath . -Force\"");
    if(ok){
        DeleteFileW(payload);
        SetEnvironmentVariableW(L"LOOPNIB_SETUP",L"1");
        ok=run(L"cmd.exe",L"/d /c build.cmd > setup.log 2>&1");
        SetEnvironmentVariableW(L"LOOPNIB_SETUP",NULL);
    }
    if(dialog)DestroyWindow(dialog);
    if(!ok)return failure(L"Installation failed. Check your internet connection and setup.log if present. No previous version was changed.");
    if(!MoveFileW(stage,dest))return failure(L"Could not finalize installation. The staged files remain available.");
    wcscpy(stage,dest);
    if(!run(ps,L"-NoProfile -NonInteractive -Command \"$ErrorActionPreference='Stop'; $s=New-Object -ComObject WScript.Shell; $p=Join-Path ($s.SpecialFolders.Item('Programs')) 'Loopnib 1.0.0.lnk'; if(Test-Path -LiteralPath $p){throw 'Shortcut exists'}; $l=$s.CreateShortcut($p); $l.TargetPath=(Resolve-Path -LiteralPath '.\\Loopnib.exe').Path; $l.WorkingDirectory=(Get-Location).Path; $l.Save()\""))
        return failure(L"Loopnib is installed but the Start menu shortcut could not be created. Open Loopnib.exe in the folder below.");
    if(MessageBoxW(NULL,L"Loopnib is ready. Open the editor now?",title,MB_YESNO|MB_ICONINFORMATION)==IDYES){
        WCHAR exe[MAX_PATH];swprintf(exe,MAX_PATH,L"%ls\\Loopnib.exe",dest);
        if((INT_PTR)ShellExecuteW(NULL,L"open",exe,NULL,dest,SW_SHOW)<=32)return failure(L"Could not open the installed app.");
    }
    return 0;
}
