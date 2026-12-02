@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   TxPix F4GOP - fabrication du .exe Windows
echo ============================================
echo.
echo 1/2 Installation des modules Python (une seule fois)...
py -m pip install -r ..\requirements-build.txt
if errorlevel 1 goto erreur
echo.
echo 2/2 Fabrication du programme (1 a 3 minutes)...
rem 0.23 : programme en dossier (demarrage et fermeture rapides) ; l'ancien .exe seul est retire
rem 0.27 : GMSKPix s'appelle maintenant TxPix ; l'ancien raccourci du bureau est retire
powershell -NoProfile -Command "$p=[Environment]::GetFolderPath('Desktop')+'\GMSKPix F4GOP.lnk'; if (Test-Path $p) { Remove-Item $p }" >nul 2>&1
py -m PyInstaller --noconfirm TxPix.spec
if errorlevel 1 goto erreur
echo.
echo C'est fait : le programme est dans  dist\TxPix_F4GOP\TxPix_F4GOP.exe
echo (garder tout le dossier TxPix_F4GOP : le .exe a besoin des fichiers a cote de lui)
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\TxPix F4GOP.lnk'); $s.TargetPath='%~dp0dist\TxPix_F4GOP\TxPix_F4GOP.exe'; $s.WorkingDirectory='%~dp0dist\TxPix_F4GOP'; $s.Save()" >nul 2>&1
echo Un raccourci "TxPix F4GOP" a ete mis sur le bureau.
start "" "%~dp0dist\TxPix_F4GOP"
pause
exit /b 0

:erreur
echo.
echo Il y a eu une erreur : envoie-moi le texte affiche ci-dessus.
pause
exit /b 1
