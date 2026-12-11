; Claude Usage Monitor: the installer's and the uninstaller's own messages, in Spanish (#105).
;
; The same names as en.isl beside this file, each in Spanish, following en.isl's rules and the note above each of its
; messages. A name this file lacks shows en.isl's English: ISCC warns once for it, and tests/test_installer_words.py
; lists it as this language's to do (and fails for it once the release build offers Spanish, #107). Plain UTF-8
; without a byte order mark, NFC. No placeholders: a name is here only once it is translated.

[CustomMessages]

StartupTask=&Iniciar con Windows (iniciar el monitor al iniciar sesión)

LaunchNow=Ejecutar Claude Usage Monitor ahora

WebView2Offer=La ventana del panel necesita Microsoft Edge WebView2 Runtime, y no está instalado en este equipo.%n%nSin él, el panel se abre en tu navegador web. Todo lo demás funciona igual.%n%n¿Quieres descargar el instalador de Microsoft correspondiente (unos 2 MB) y ejecutarlo después de la instalación?

WebView2Downloading=Descargando Microsoft Edge WebView2 Runtime

WebView2DownloadingWhy=El programa de instalación está descargando el instalador del runtime que necesita la ventana del panel.

WebView2NotDownloaded=No se pudo descargar el instalador de WebView2, así que la instalación continúa sin él.%n%nEl panel se abrirá en tu navegador web. Puedes instalar WebView2 Runtime más tarde desde microsoft.com y se usará automáticamente.

WebView2Checking=Comprobando el instalador de Microsoft Edge WebView2...

WebView2NotVerified=No se pudo verificar que el instalador de WebView2 descargado sea de Microsoft, así que no se ejecutó.%n%nClaude Usage Monitor está instalado y su panel se abrirá en tu navegador web. Puedes instalar WebView2 Runtime más tarde desde microsoft.com y se usará automáticamente.

WebView2Installing=Instalando Microsoft Edge WebView2 Runtime...

WebView2NotInstalled=No se pudo instalar Microsoft Edge WebView2 Runtime. Claude Usage Monitor está instalado y su panel se abrirá en tu navegador web.

StillRunningSetup=Claude Usage Monitor sigue en ejecución. No se cerró cuando el programa de instalación se lo pidió.%n%nCiérralo desde su icono junto al reloj (haz clic con el botón derecho y elige Salir) y haz clic en Reintentar.

StillRunningUninstall=Claude Usage Monitor sigue en ejecución. No se cerró cuando el desinstalador se lo pidió.%n%nCiérralo desde su icono junto al reloj (haz clic con el botón derecho y elige Salir) y haz clic en Reintentar.

StillRunningStopped=Claude Usage Monitor sigue en ejecución, así que el programa de instalación se detuvo sin cambiar nada. Cierra el monitor y vuelve a ejecutar el programa de instalación.

EndedToolsOne=El programa de instalación cerró la herramienta del monitor en una sesión de Claude Code. Si esa sesión muestra un error, escribe /mcp en ella o vuelve a abrirla.

EndedToolsOther=El programa de instalación cerró la herramienta del monitor en %1 sesiones de Claude Code. Si alguna muestra un error, escribe /mcp en ella o vuelve a abrirla.

EndedWaitsOne=Una sesión en espera del vigía de uso se liberó antes de tiempo.

EndedWaitsOther=%1 sesiones en espera del vigía de uso se liberaron antes de tiempo.

InUse=Claude Usage Monitor no se puede actualizar porque se está usando %1. No se cambió nada.%n%nCierra ese programa y vuelve a ejecutar el programa de instalación.

NotMovedBack=El programa de instalación movió %1 a %2 y no pudo deshacer el cambio.%n%nVuelve a poner el nombre original a mano y ejecuta de nuevo el programa de instalación.

NotPutBack=El programa de instalación no terminó y no pudo restaurar la versión anterior.%n%nVuelve a ejecutar el programa de instalación para instalar Claude Usage Monitor.

DeleteUserData=¿Quieres eliminar también la configuración y el historial de uso de Claude Usage Monitor?%n%nSe eliminarán la configuración, la base de datos de uso y los registros en:%n%1%n%nElige No para conservarlos, por ejemplo para volver a instalar más tarde.

TakingOutOfClaudeCode=Quitando Claude Usage Monitor de Claude Code...

LeftInClaudeCode=Una parte de esta aplicación sigue en Claude Code:%n%n%1%nLa desinstalación continúa.

MaybeLeftInClaudeCode=Si configuraste el vigía de uso, es posible que sus hooks y su herramienta MCP sigan ahí. En https://github.com/Godimas101/claude-usage-monitor/blob/main/docs/AGENT_HOOK.md se explica cómo quitarlos.
