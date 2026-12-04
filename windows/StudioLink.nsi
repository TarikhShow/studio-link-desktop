Unicode true
!include "MUI2.nsh"

!ifndef APP_VERSION
  !define APP_VERSION "0.4.0"
!endif
!ifndef REPO_ROOT
  !define REPO_ROOT "."
!endif
!define APP_NAME "Studio Link"
!define APP_EXE "StudioLink.exe"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\StudioLink"

Name "استودیو لینک ${APP_VERSION}"
OutFile "${REPO_ROOT}\dist\StudioLink-Setup-${APP_VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\Studio Link"
InstallDirRegKey HKCU "Software\TarikhShow\StudioLink" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 32
ShowInstDetails nevershow
ShowUninstDetails nevershow

!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "اجرای استودیو لینک"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Farsi"

Section "Studio Link" SecMain
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File "${REPO_ROOT}\dist\${APP_EXE}"
  File "${REPO_ROOT}\desktop\README_FA.md"
  File "${REPO_ROOT}\desktop\GITHUB_LOGIN_FA.md"
  File /oname=Vazirmatn-OFL.txt "${REPO_ROOT}\desktop\web\fonts\OFL.txt"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\Studio Link"
  CreateShortcut "$SMPROGRAMS\Studio Link\استودیو لینک.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  CreateShortcut "$SMPROGRAMS\Studio Link\راهنمای فارسی.lnk" "$INSTDIR\README_FA.md"
  CreateShortcut "$SMPROGRAMS\Studio Link\راهنمای ورود GitHub.lnk" "$INSTDIR\GITHUB_LOGIN_FA.md"
  CreateShortcut "$SMPROGRAMS\Studio Link\مجوز فونت Vazirmatn.lnk" "$INSTDIR\Vazirmatn-OFL.txt"
  CreateShortcut "$SMPROGRAMS\Studio Link\حذف نصب.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\استودیو لینک.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  WriteRegStr HKCU "Software\TarikhShow\StudioLink" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "استودیو لینک ${APP_VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "TarikhShow"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINSTALL_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\استودیو لینک.lnk"
  Delete "$SMPROGRAMS\Studio Link\استودیو لینک.lnk"
  Delete "$SMPROGRAMS\Studio Link\راهنمای فارسی.lnk"
  Delete "$SMPROGRAMS\Studio Link\راهنمای ورود GitHub.lnk"
  Delete "$SMPROGRAMS\Studio Link\مجوز فونت Vazirmatn.lnk"
  Delete "$SMPROGRAMS\Studio Link\حذف نصب.lnk"
  RMDir "$SMPROGRAMS\Studio Link"
  Delete "$INSTDIR\${APP_EXE}"
  Delete "$INSTDIR\README_FA.md"
  Delete "$INSTDIR\GITHUB_LOGIN_FA.md"
  Delete "$INSTDIR\Vazirmatn-OFL.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\TarikhShow\StudioLink"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  ; User data in %LOCALAPPDATA%\TarikhShowBridge is intentionally retained.
SectionEnd
