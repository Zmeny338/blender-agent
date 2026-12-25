@echo off
cd /d "E:\blender-agent-master\blender_agent"
git add .
git commit -m "auto: %date% %time%"
git push origin master
echo Готово! Можно закрыть окно.
pause