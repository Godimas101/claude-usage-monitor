; Claude Usage Monitor: the installer's and the uninstaller's own messages, in French (#104).
;
; The same names as en.isl beside this file, each in French, following en.isl's rules and the note above each of its
; messages. A name this file lacks shows en.isl's English: ISCC warns once for it, and tests/test_installer_words.py
; lists it as this language's to do (and fails for it once the release build offers French, #107). Plain UTF-8
; without a byte order mark, NFC. No placeholders: a name is here only once it is translated.

[CustomMessages]

StartupTask=&Démarrer avec Windows (lancer le moniteur lorsque je me connecte)

LaunchNow=Lancer Claude Usage Monitor maintenant

WebView2Offer=La fenêtre du tableau de bord nécessite le runtime Microsoft Edge WebView2, qui n’est pas installé sur ce PC.%n%nSans lui, le tableau de bord s’ouvre à la place dans votre navigateur web. Tout le reste fonctionne de la même façon.%n%nVoulez-vous télécharger son programme d’installation fourni par Microsoft (environ 2 Mo) et l’exécuter après l’installation ?

WebView2Downloading=Téléchargement du runtime Microsoft Edge WebView2

WebView2DownloadingWhy=L’assistant d’installation télécharge le programme d’installation du runtime dont la fenêtre du tableau de bord a besoin.

WebView2NotDownloaded=Le programme d’installation de WebView2 n’a pas pu être téléchargé : l’installation continue donc sans lui.%n%nLe tableau de bord s’ouvrira dans votre navigateur web. Vous pourrez installer le runtime WebView2 plus tard depuis microsoft.com, et il sera utilisé automatiquement.

WebView2Checking=Vérification du programme d’installation de Microsoft Edge WebView2...

WebView2NotVerified=Impossible de vérifier que le programme d’installation de WebView2 téléchargé provient de Microsoft : il n’a donc pas été exécuté.%n%nClaude Usage Monitor est installé et son tableau de bord s’ouvrira dans votre navigateur web. Vous pourrez installer le runtime WebView2 plus tard depuis microsoft.com, et il sera utilisé automatiquement.

WebView2Installing=Installation du runtime Microsoft Edge WebView2...

WebView2NotInstalled=Le runtime Microsoft Edge WebView2 n’a pas pu être installé. Claude Usage Monitor est installé et son tableau de bord s’ouvrira dans votre navigateur web.

StillRunningSetup=Claude Usage Monitor est toujours en cours d’exécution. Il ne s’est pas fermé quand l’assistant d’installation le lui a demandé.%n%nFermez-le depuis son icône près de l’horloge (clic droit dessus, puis Quitter) et cliquez sur Recommencer.

StillRunningUninstall=Claude Usage Monitor est toujours en cours d’exécution. Il ne s’est pas fermé quand la procédure de désinstallation le lui a demandé.%n%nFermez-le depuis son icône près de l’horloge (clic droit dessus, puis Quitter) et cliquez sur Recommencer.

StillRunningStopped=Claude Usage Monitor est toujours en cours d’exécution : l’assistant d’installation s’est donc arrêté sans rien modifier. Fermez le moniteur, puis relancez l’assistant d’installation.

EndedToolsOne=L’assistant d’installation a fermé l’outil du moniteur dans une session Claude Code. Si cette session affiche une erreur, tapez-y /mcp ou redémarrez-la.

EndedToolsOther=L’assistant d’installation a fermé l’outil du moniteur dans %1 sessions Claude Code. Si l’une d’elles affiche une erreur, tapez-y /mcp ou redémarrez-la.

EndedWaitsOne=Une session mise en attente par la garde d’utilisation a été libérée plus tôt.

EndedWaitsOther=%1 sessions mises en attente par la garde d’utilisation ont été libérées plus tôt.

InUse=Impossible de mettre à jour Claude Usage Monitor, car %1 est en cours d’utilisation. Rien n’a été modifié.%n%nFermez le programme et relancez l’assistant d’installation.

NotMovedBack=L’assistant d’installation a déplacé %1 vers %2 et n’a pas pu le remettre en place.%n%nRedonnez-lui son nom d’origine à la main et relancez l’assistant d’installation.

NotPutBack=L’assistant d’installation n’a pas abouti et n’a pas pu remettre l’ancienne version en place.%n%nRelancez l’assistant d’installation pour installer Claude Usage Monitor.

DeleteUserData=Voulez-vous aussi supprimer vos paramètres et votre historique d’utilisation de Claude Usage Monitor ?%n%nCela supprime les paramètres, la base de données d’utilisation et les journaux situés dans :%n%1%n%nChoisissez Non pour les conserver, par exemple pour réinstaller plus tard.

TakingOutOfClaudeCode=Retrait de Claude Usage Monitor de Claude Code...

LeftInClaudeCode=Une partie de cette application est toujours dans Claude Code :%n%n%1%nLa désinstallation continue.

MaybeLeftInClaudeCode=Si vous avez configuré la garde d’utilisation, ses hooks et son outil MCP sont peut-être toujours présents. https://github.com/Godimas101/claude-usage-monitor/blob/main/docs/AGENT_HOOK.md explique comment les supprimer.
