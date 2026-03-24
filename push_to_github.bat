@echo off
chcp 65001 >nul
git init && git add . && git commit -m "Initial commit: VFS Appointment Bot with GPM and Firefox support" && git remote add origin https://github.com/code-root/vfs-appointment-bot.git 2>nul || git remote set-url origin https://github.com/code-root/vfs-appointment-bot.git && git branch -M main && git push -u origin main
pause









