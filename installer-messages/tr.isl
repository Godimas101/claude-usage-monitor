; Claude Usage Monitor: the installer's and the uninstaller's own messages, in Turkish (#106).
;
; The same names as en.isl beside this file, each in Turkish, following en.isl's rules and the note above each of its
; messages. A name this file lacks shows en.isl's English: ISCC warns once for it, and tests/test_installer_words.py
; lists it as this language's to do (and fails for it once the release build offers Turkish, #107). Plain UTF-8
; without a byte order mark, NFC. No placeholders: a name is here only once it is translated.

[CustomMessages]

StartupTask=&Windows ile başlat (Windows'a giriş yaptığımda izleyiciyi başlat)

LaunchNow=Claude Usage Monitor uygulamasını şimdi başlat

WebView2Offer=Pano penceresi için Microsoft Edge WebView2 Runtime gerekiyor ve bu bilgisayarda kurulu değil.%n%nOlmadan pano web tarayıcınızda açılır. Diğer her şey aynı şekilde çalışır.%n%nMicrosoft'un bunun için hazırladığı kurulum programı (yaklaşık 2 MB) indirilip kurulumdan sonra çalıştırılsın mı?

WebView2Downloading=Microsoft Edge WebView2 Runtime indiriliyor

WebView2DownloadingWhy=Kurulum yardımcısı, pano penceresinin gerektirdiği çalışma zamanının kurulum programını indiriyor.

WebView2NotDownloaded=WebView2 kurulum programı indirilemedi, bu yüzden kurulum onsuz sürüyor.%n%nPano web tarayıcınızda açılacak. WebView2 Runtime bileşenini daha sonra microsoft.com adresinden kurabilirsiniz; otomatik olarak kullanılır.

WebView2Checking=Microsoft Edge WebView2 kurulum programı denetleniyor...

WebView2NotVerified=İndirilen WebView2 kurulum programının Microsoft'a ait olduğu doğrulanamadı, bu yüzden çalıştırılmadı.%n%nClaude Usage Monitor kuruldu ve panosu web tarayıcınızda açılacak. WebView2 Runtime bileşenini daha sonra microsoft.com adresinden kurabilirsiniz; otomatik olarak kullanılır.

WebView2Installing=Microsoft Edge WebView2 Runtime kuruluyor...

WebView2NotInstalled=Microsoft Edge WebView2 Runtime kurulamadı. Claude Usage Monitor kuruldu ve panosu web tarayıcınızda açılacak.

StillRunningSetup=Claude Usage Monitor hâlâ çalışıyor. Kurulum yardımcısı kapanmasını istediğinde kapanmadı.%n%nSaatin yanındaki simgesinden kapatın (sağ tıklayıp Çıkış öğesini seçin) ve Yeniden dene öğesine tıklayın.

StillRunningUninstall=Claude Usage Monitor hâlâ çalışıyor. Kaldırma yardımcısı kapanmasını istediğinde kapanmadı.%n%nSaatin yanındaki simgesinden kapatın (sağ tıklayıp Çıkış öğesini seçin) ve Yeniden dene öğesine tıklayın.

StillRunningStopped=Claude Usage Monitor hâlâ çalışıyor, bu yüzden kurulum yardımcısı hiçbir şeyi değiştirmeden durdu. İzleyiciyi kapatın, sonra kurulum yardımcısını yeniden çalıştırın.

EndedToolsOne=Kurulum yardımcısı, izleyicinin aracını bir Claude Code oturumunda kapattı. Oturum hata gösteriyorsa orada /mcp yazın veya oturumu yeniden başlatın.

EndedToolsOther=Kurulum yardımcısı, izleyicinin aracını %1 Claude Code oturumunda kapattı. Bunlardan biri hata gösteriyorsa orada /mcp yazın veya oturumu yeniden başlatın.

EndedWaitsOne=Kullanım bekçisinde bekleyen bir oturum erken bırakıldı.

EndedWaitsOther=Kullanım bekçisinde bekleyen %1 oturum erken bırakıldı.

InUse=%1 kullanımda olduğu için Claude Usage Monitor güncelleştirilemiyor. Hiçbir şey değiştirilmedi.%n%nProgramı kapatın ve kurulum yardımcısını yeniden çalıştırın.

NotMovedBack=Kurulum yardımcısı %1 öğesini %2 adına taşıdı ve geri taşıyamadı.%n%nLütfen adını el ile geri değiştirin ve kurulum yardımcısını yeniden çalıştırın.

NotPutBack=Kurulum yardımcısı tamamlanamadı ve eski sürümü geri koyamadı.%n%nClaude Usage Monitor uygulamasını kurmak için kurulum yardımcısını yeniden çalıştırın.

DeleteUserData=Claude Usage Monitor ayarlarınızı ve kullanım geçmişinizi de silmek istiyor musunuz?%n%nBu işlem, şu konumdaki ayarları, kullanım veritabanını ve günlükleri siler:%n%1%n%nSaklamak için (örneğin daha sonra yeniden kurmak için) Hayır öğesini seçin.

TakingOutOfClaudeCode=Claude Usage Monitor, Claude Code içinden çıkarılıyor...

LeftInClaudeCode=Bu uygulamanın bir kısmı hâlâ Claude Code içinde:%n%n%1%nKaldırma işlemi sürüyor.

MaybeLeftInClaudeCode=Kullanım bekçisini yapılandırdıysanız, kancaları ve MCP aracı hâlâ orada olabilir. Nasıl kaldırılacağı https://github.com/Godimas101/claude-usage-monitor/blob/main/docs/AGENT_HOOK.md adresinde anlatılıyor.
