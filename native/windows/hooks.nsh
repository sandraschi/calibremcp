; Fleet Tauri: kill UI + backend before install/uninstall (backend locks resources/*.exe).
; Client registration: mcp-clients.nsh (vendored fleet canonical) registers the
; stdio backend in detected AI tools (Claude/Cursor/Antigravity/OpenCode).
!define MCP_REG_NAME "calibre-mcp"
!define MCP_REG_EXE "calibre-mcp-backend.exe"
!include "${__FILEDIR__}\mcp-clients.nsh"

!macro KillFleetSidecars
  DetailPrint "Stopping fleet processes..."
  ExecWait 'taskkill /F /IM calibre-mcp-backend.exe /T' $0
  ExecWait 'taskkill /F /IM calibre-mcp-native.exe /T' $0
  !if "${INSTALLMODE}" == "currentUser"
    nsis_tauri_utils::KillProcessCurrentUser "calibre-mcp-backend.exe"
    Pop $0
    nsis_tauri_utils::KillProcessCurrentUser "calibre-mcp-native.exe"
    Pop $0
  !else
    nsis_tauri_utils::KillProcess "calibre-mcp-backend.exe"
    Pop $0
    nsis_tauri_utils::KillProcess "calibre-mcp-native.exe"
    Pop $0
  !endif
  Sleep 2000
!macroend

!macro NSIS_HOOK_PREINSTALL
  !insertmacro KillFleetSidecars
!macroend

!macro NSIS_HOOK_POSTINSTALL
  !insertmacro McpClientsRegister
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  !insertmacro KillFleetSidecars
  !insertmacro McpClientsUnregister
!macroend
