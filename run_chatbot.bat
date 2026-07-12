@echo off
title RAG Chatbot Launcher
echo ===================================================
echo   Starting RAG Chatbot Backend Server...
echo ===================================================

:: Navigate to the directory
cd /d "d:\rag"

:: Launch FastAPI backend in a new cmd window so it stays running
start "RAG Chatbot Backend" cmd /k ".\venv\Scripts\python -m uvicorn backend.main:app --port 8000"

:: Wait 3 seconds for server to initialize
echo Waiting for server to start...
timeout /t 3 >nul

:: Launch the frontend index.html in the default browser
echo Opening Chatbot Frontend...
start "" "d:\rag\frontend\index.html"

echo Launcher complete. You can close this window.
exit
