@echo off
echo Creating a public link to your running Zipcart app...
echo Keep start_windows.bat running in its own window.
echo Look for a line ending in .trycloudflare.com below, then add  /?mode=participant  to it.
cloudflared tunnel --url http://localhost:8501
pause
