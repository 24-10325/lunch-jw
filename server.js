require('dotenv').config();
const express = require('express');
const axios = require('axios');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3000;

// 자운고등학교 정보
const SCHOOL_CONFIG = {
  ATPT_OFCDC_SC_CODE: 'B10',    // 서울특별시교육청
  SD_SCHUL_CODE: '7011650',     // 자운고등학교
  SCHOOL_NAME: '서울 자운고등학교',
};

const NEIS_API_BASE = 'https://open.neis.go.kr/hub';
const API_KEY = process.env.NEIS_API_KEY || 'sample key';

// 정적 파일 서빙
app.use(express.static(path.join(__dirname, 'public')));

// 날짜를 YYYYMMDD 형식으로 변환
function toYMD(year, month, day) {
  const mm = String(month).padStart(2, '0');
  const dd = day ? String(day).padStart(2, '0') : '01';
  return `${year}${mm}${dd}`;
}

// 해당 월의 마지막 날 계산
function getLastDayOfMonth(year, month) {
  return new Date(year, month, 0).getDate();
}

// 급식 정보 API 엔드포인트 (월별 조회)
app.get('/api/meals', async (req, res) => {
  const { year, month } = req.query;

  if (!year || !month) {
    return res.status(400).json({ error: 'year와 month 파라미터가 필요합니다.' });
  }

  const y = parseInt(year);
  const m = parseInt(month);

  if (isNaN(y) || isNaN(m) || m < 1 || m > 12) {
    return res.status(400).json({ error: '유효하지 않은 year 또는 month입니다.' });
  }

  const fromYMD = toYMD(y, m, 1);
  const toYMD_ = toYMD(y, m, getLastDayOfMonth(y, m));

  try {
    const params = {
      KEY: API_KEY,
      Type: 'json',
      pIndex: 1,
      pSize: 200,
      ATPT_OFCDC_SC_CODE: SCHOOL_CONFIG.ATPT_OFCDC_SC_CODE,
      SD_SCHUL_CODE: SCHOOL_CONFIG.SD_SCHUL_CODE,
      MLSV_FROM_YMD: fromYMD,
      MLSV_TO_YMD: toYMD_,
    };

    const response = await axios.get(`${NEIS_API_BASE}/mealServiceDietInfo`, {
      params,
      timeout: 10000,
    });

    const data = response.data;

    // 에러 처리: 데이터가 없거나 API 오류
    if (!data.mealServiceDietInfo) {
      // NEIS API 에러 응답 체크
      if (data.RESULT) {
        const code = data.RESULT.CODE;
        const message = data.RESULT.MESSAGE;
        if (code === 'INFO-200') {
          return res.json({ meals: [] }); // 데이터 없음 (정상)
        }
        return res.status(500).json({ error: message || 'NEIS API 오류' });
      }
      return res.json({ meals: [] });
    }

    const apiResult = data.mealServiceDietInfo;
    const header = apiResult[0]?.head;
    const resultCode = header?.[1]?.RESULT?.CODE;

    if (resultCode === 'INFO-200') {
      return res.json({ meals: [] });
    }

    const rows = apiResult[1]?.row || [];

    // 데이터 정제 및 응답
    const meals = rows.map(row => ({
      date: row.MLSV_YMD,           // 급식일자 YYYYMMDD
      mealType: row.MMEAL_SC_CODE,  // 1:조식 2:중식 3:석식
      mealTypeName: row.MMEAL_SC_NM,
      dishes: row.DDISH_NM,          // 요리명 (br/ 구분)
      origins: row.ORPLC_INFO || '', // 원산지 정보
      calories: row.CAL_INFO || '',   // 칼로리 정보
      nutrients: row.NTR_INFO || '',  // 영양소 정보
      servings: row.MLSV_FGR || '',  // 급식 인원수
    }));

    res.json({
      school: SCHOOL_CONFIG.SCHOOL_NAME,
      year: y,
      month: m,
      meals,
    });
  } catch (error) {
    console.error('[NEIS API Error]', error.message);
    if (error.response) {
      res.status(502).json({ error: 'NEIS API 응답 오류', detail: error.response.status });
    } else if (error.code === 'ECONNABORTED') {
      res.status(504).json({ error: 'NEIS API 요청 시간 초과' });
    } else {
      res.status(500).json({ error: '서버 내부 오류', detail: error.message });
    }
  }
});

// SPA fallback
app.get('*', (req, res) => {
  res.sendFile(path.join(__dirname, 'public', 'index.html'));
});

app.listen(PORT, () => {
  console.log(`✅ 자운고 급식 서버가 시작되었습니다: http://localhost:${PORT}`);
  console.log(`   학교: ${SCHOOL_CONFIG.SCHOOL_NAME}`);
  console.log(`   API KEY: ${API_KEY === 'sample key' ? '샘플 키 (기본값)' : '사용자 지정 키'}`);
});
