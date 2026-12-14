@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title AudioVision Studio - Moteur vocal
cd /d "%~dp0"

echo.
echo  ============================================
echo     AudioVision Studio - Moteur vocal
echo  ============================================
echo.

rem Les programmes installés par winget sont rangés ici
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"

rem ---------------------------------------------------------------
rem 1. Python 3.10 ou plus récent
rem ---------------------------------------------------------------
set "PY="
call :tester_python "py -3"
if not defined PY call :tester_python "python"
if not defined PY (
    for %%v in (313 312 311 310) do (
        if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe" (
            call :tester_python "%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe"
        )
    )
)
if not defined PY (
    echo  [1/5] Python est absent : installation en cours...
    call :verifier_winget || goto :fin_erreur
    winget install -e --id Python.Python.3.11 --scope user --silent --accept-package-agreements --accept-source-agreements
    if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
        call :tester_python "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    )
)
if not defined PY (
    echo.
    echo  Impossible d'installer Python automatiquement.
    echo  Installez-le depuis https://www.python.org/downloads/
    echo  en cochant "Add Python to PATH", puis relancez ce fichier.
    start "" "https://www.python.org/downloads/"
    goto :fin_erreur
)
echo  [1/5] Python : OK

rem ---------------------------------------------------------------
rem 2. FFmpeg (lecture des MP3, M4A, ...)
rem ---------------------------------------------------------------
where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo  [2/5] FFmpeg est absent : installation en cours...
    call :verifier_winget || goto :fin_erreur
    winget install -e --id Gyan.FFmpeg --silent --accept-package-agreements --accept-source-agreements
    where ffmpeg >nul 2>nul
    if errorlevel 1 (
        echo.
        echo  FFmpeg n'a pas pu être installé automatiquement.
        echo  Fermez cette fenêtre, redémarrez l'ordinateur et relancez ce fichier.
        goto :fin_erreur
    )
)
echo  [2/5] FFmpeg : OK

rem ---------------------------------------------------------------
rem 3. Environnement Python propre à l'application (.venv)
rem ---------------------------------------------------------------
if not exist ".venv\Scripts\python.exe" (
    echo  [3/5] Création de l'environnement de l'application...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo  Impossible de créer l'environnement Python.
        goto :fin_erreur
    )
)
set "VPY=%CD%\.venv\Scripts\python.exe"
echo  [3/5] Environnement : OK

rem ---------------------------------------------------------------
rem 4. Bibliothèques : installées au premier lancement, puis
rem    seulement si un fichier requirements a changé (après git pull)
rem ---------------------------------------------------------------
set "REQS="
for %%f in (requirements-*.txt) do set "REQS=!REQS! -r %%f"
if not defined REQS (
    echo  Aucun fichier requirements trouvé : faites un "git pull".
    goto :fin_erreur
)
copy /b requirements-*.txt ".venv\besoins_actuels.txt" >nul
set "A_INSTALLER=1"
if exist ".venv\besoins_installes.txt" (
    fc /b ".venv\besoins_actuels.txt" ".venv\besoins_installes.txt" >nul 2>nul && set "A_INSTALLER=0"
)
if "!A_INSTALLER!"=="1" (
    echo  [4/5] Installation des bibliothèques : cela peut prendre 5 à 15 minutes
    echo        la première fois ^(la bibliothèque d'IA est volumineuse^)...
    "%VPY%" -m pip install --upgrade pip --quiet
    "%VPY%" -m pip install !REQS!
    if errorlevel 1 (
        echo.
        echo  L'installation des bibliothèques a échoué.
        echo  Vérifiez la connexion Internet et relancez ce fichier.
        goto :fin_erreur
    )
    echo        Téléchargement du modèle de séparation des voix...
    "%VPY%" -c "from moteur_vocal.separation import charger_modele; charger_modele()" >nul 2>nul
    if errorlevel 1 (
        echo        Modèle non téléchargé pour l'instant : il le sera à la première séparation.
    )
    copy /y ".venv\besoins_actuels.txt" ".venv\besoins_installes.txt" >nul
)
echo  [4/5] Bibliothèques : OK

rem ---------------------------------------------------------------
rem 5. Lancement
rem ---------------------------------------------------------------
"%VPY%" -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo  L'interface ^(PySide6^) n'est pas installée correctement.
    del ".venv\besoins_installes.txt" >nul 2>nul
    echo  Relancez ce fichier pour réessayer l'installation.
    goto :fin_erreur
)
echo  [5/5] Lancement de l'application...
if /i "%~1"=="--console" (
    "%VPY%" lancer_interface.py
    pause
) else (
    start "" "%CD%\.venv\Scripts\pythonw.exe" lancer_interface.py
)
exit /b 0

rem ---------------------------------------------------------------
:tester_python
rem Une commande ("py -3", "python") ou le chemin complet d'un python.exe
if exist "%~1" (
    "%~1" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 set PY="%~1"
) else (
    %~1 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=%~1"
)
exit /b 0

:verifier_winget
where winget >nul 2>nul
if errorlevel 1 (
    echo.
    echo  L'installateur de Windows ^(winget^) est introuvable.
    echo  Mettez à jour "App Installer" depuis le Microsoft Store, puis relancez.
    start "" "ms-windows-store://pdp/?productid=9NBLGGH4NNS1"
    exit /b 1
)
exit /b 0

:fin_erreur
echo.
echo  Appuyez sur une touche pour fermer cette fenêtre.
pause >nul
exit /b 1
