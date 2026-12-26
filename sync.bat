@echo off
chcp 65001 >nul
REM ============================================
REM  Avtosinhronizatsiya s GitHub (papa -> git)
REM  Dvoinym klishkom zapustit - vse izmeneniya
REM  otpravlyatsya na GitHub avtomatom.
REM ============================================

REM 1. Perekhodim v papku, gde lezhit etot fail
cd /d "%~dp0"

REM 2. Proveryaem, chto eto git-repozitoriy
if not exist ".git" (
    echo ERROR: V pape %~dp0 net papki .git
    echo Snachala nastroite git init i git remote add origin ...
    pause
    exit /b 1
)

echo === Pull (poluchaem izmeneniya s GitHub) ===
git pull origin master --rebase
if errorlevel 1 (
    echo.
    echo !!! Oshibka pri pull. Proverte set ili sdelayte commit vruchnuyu.
    pause
    exit /b 1
)

echo.
echo === Add + Commit (sohranyaem vse lokalnye izmeneniya) ===
git add .
git commit -m "auto-sync %date% %time%" >nul 2>&1
if errorlevel 1 echo (izmeneniy net - propuskayu commit)

echo.
echo === Push (otpravlyayu na GitHub) ===
git push origin master
if errorlevel 1 (
    echo.
    echo !!! Oshibka pri push. Pobytaetsya eshche raz posle pull...
    git pull origin master --rebase
    git push origin master
)

echo.
echo Gotovo! Otkroyte https://github.com/Zmeny338/blender-agent
pause
