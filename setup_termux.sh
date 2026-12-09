#!/data/data/com.termux/files/usr/bin/bash
# DroneGuard - Termux (Android) kurulum ve calistirma
pkg update -y && pkg install -y python rust binutils
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
