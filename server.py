#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
자운고등학교 급식 정보 서버 (Python 3)
NEIS Open API 프록시 + 정적 파일 서버
"""

import os
import sys
import json
import urllib.request
import urllib.parse
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.error import URLError, HTTPError
import datetime

# ─── 설정 ─────────────────────────────────────────────────────────────────────

PORT = 3000
PUBLIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'public')

# 자운고등학교 코드
ATPT_OFCDC_SC_CODE = 'B10'   # 서울특별시교육청
SD_SCHUL_CODE = '7011650'    # 자운고등학교

NEIS_API_BASE = 'https://open.neis.go.kr/hub/mealServiceDietInfo'

# API 키: 환경변수 > 커맨드라인 인자 > 기본값
def get_api_key():
    # 환경변수 확인
    key = os.environ.get('NEIS_API_KEY', '').strip()
    if key:
        return key
    # 커맨드라인 인자
    for arg in sys.argv[1:]:
        if arg.startswith('--key='):
            return arg.split('=', 1)[1].strip()
    return 'sample key'

API_KEY = get_api_key()


# ─── 핸들러 ───────────────────────────────────────────────────────────────────

class MealHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=PUBLIC_DIR, **kwargs)

    def log_message(self, format, *args):
        # 간결한 로그
        print(f"  [{datetime.datetime.now().strftime('%H:%M:%S')}] {format % args}")

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/api/meals':
            self.handle_meals_api(parsed.query)
        else:
            super().do_GET()

    def handle_meals_api(self, query_string):
        params = urllib.parse.parse_qs(query_string)
        year  = params.get('year',  [None])[0]
        month = params.get('month', [None])[0]
        # 클라이언트가 브라우저에 저장된 API 키를 전달할 수 있음
        user_key = params.get('user_api_key', [None])[0]
        effective_key = user_key.strip() if user_key else API_KEY

        if not year or not month:
            self.send_json(400, {'error': 'year와 month 파라미터가 필요합니다.'})
            return

        try:
            y, m = int(year), int(month)
        except ValueError:
            self.send_json(400, {'error': '유효하지 않은 숫자입니다.'})
            return

        if not (1 <= m <= 12):
            self.send_json(400, {'error': '월은 1~12 사이여야 합니다.'})
            return

        # 시작일 / 종료일 계산
        from_ymd = f'{y}{m:02d}01'
        import calendar
        last_day = calendar.monthrange(y, m)[1]
        to_ymd   = f'{y}{m:02d}{last_day:02d}'

        # NEIS API 호출
        api_params = urllib.parse.urlencode({
            'KEY':               effective_key,
            'Type':              'json',
            'pIndex':            1,
            'pSize':             200,
            'ATPT_OFCDC_SC_CODE': ATPT_OFCDC_SC_CODE,
            'SD_SCHUL_CODE':     SD_SCHUL_CODE,
            'MLSV_FROM_YMD':    from_ymd,
            'MLSV_TO_YMD':      to_ymd,
        })
        url = f'{NEIS_API_BASE}?{api_params}'

        try:
            with urllib.request.urlopen(url, timeout=15) as resp:
                raw = resp.read().decode('utf-8')
            data = json.loads(raw)
        except HTTPError as e:
            self.send_json(502, {'error': f'NEIS API HTTP 오류: {e.code}'})
            return
        except URLError as e:
            self.send_json(504, {'error': f'NEIS API 연결 오류: {str(e.reason)}'})
            return
        except Exception as e:
            self.send_json(500, {'error': f'서버 오류: {str(e)}'})
            return

        # 응답 파싱
        if 'mealServiceDietInfo' not in data:
            result = data.get('RESULT', {})
            code = result.get('CODE', '')
            msg  = result.get('MESSAGE', '')
            if code == 'INFO-200':
                self.send_json(200, {'school': '서울 자운고등학교', 'year': y, 'month': m, 'meals': []})
            elif code.startswith('ERROR-290'):
                self.send_json(401, {'error': msg, 'need_api_key': True})
            else:
                self.send_json(200, {'school': '서울 자운고등학교', 'year': y, 'month': m, 'meals': [], 'message': msg})
            return

        api_result = data['mealServiceDietInfo']
        header = api_result[0].get('head', [])
        result_info = next((h.get('RESULT', {}) for h in header if 'RESULT' in h), {})
        result_code = result_info.get('CODE', '')

        if result_code == 'INFO-200':
            self.send_json(200, {'school': '서울 자운고등학교', 'year': y, 'month': m, 'meals': []})
            return

        rows = api_result[1].get('row', []) if len(api_result) > 1 else []

        meals = []
        for row in rows:
            meals.append({
                'date':         row.get('MLSV_YMD', ''),
                'mealType':     row.get('MMEAL_SC_CODE', '2'),
                'mealTypeName': row.get('MMEAL_SC_NM', '중식'),
                'dishes':       row.get('DDISH_NM', ''),
                'origins':      row.get('ORPLC_INFO', ''),
                'calories':     row.get('CAL_INFO', ''),
                'nutrients':    row.get('NTR_INFO', ''),
                'servings':     row.get('MLSV_FGR', ''),
            })

        self.send_json(200, {
            'school': '서울 자운고등학교',
            'year':   y,
            'month':  m,
            'meals':  meals,
        })

    def send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)


# ─── 실행 ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    key_display = API_KEY if API_KEY != 'sample key' else '샘플 키 (기본값)'
    print('=' * 55)
    print('  [자운고등학교 급식 정보 서버]')
    print('=' * 55)
    print('  학교코드  :', SD_SCHUL_CODE, '(서울특별시교육청', ATPT_OFCDC_SC_CODE + ')')
    print('  API KEY   :', key_display)
    print('  정적 파일 :', PUBLIC_DIR)
    print('  서버 주소 : http://localhost:{}'.format(PORT))
    print('=' * 55)
    print('  브라우저에서 위 주소를 열어 확인하세요.')
    print('  종료하려면 Ctrl+C를 누르세요.')
    print('=' * 55)

    try:
        server = HTTPServer(('0.0.0.0', PORT), MealHandler)
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n  서버가 종료되었습니다.')
    except OSError as e:
        if 'Address already in use' in str(e) or '10048' in str(e):
            print(f'\n  오류: 포트 {PORT}이(가) 이미 사용 중입니다.')
            print(f'  다른 포트를 사용하려면 server.py의 PORT 값을 변경하세요.')
        else:
            raise
