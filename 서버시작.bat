@echo off
chcp 65001 > nul
title 자운고 급식 서버
echo.
echo  자운고등학교 급식 정보 서버를 시작합니다...
echo.

:: NEIS API 키가 있으면 아래 주석을 해제하고 키를 입력하세요.
:: set NEIS_API_KEY=여기에_API_키_입력

python -X utf8 server.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo  Python 실행 오류가 발생했습니다.
    echo  Python 3이 설치되어 있는지 확인하세요.
    pause
)
