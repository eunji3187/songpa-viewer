import './style.css';
import Map from 'ol/Map';
import View from 'ol/View';
import TileLayer from 'ol/layer/Tile';
import VectorLayer from 'ol/layer/Vector';
import VectorSource from 'ol/source/Vector';
import XYZ from 'ol/source/XYZ';
import GeoJSON from 'ol/format/GeoJSON';
import { Style, Fill, Stroke, Text } from 'ol/style';
import Overlay from 'ol/Overlay';
import { fromLonLat } from 'ol/proj';

// 상수 및 설정
const VWORLD_KEY = 'A1C2C5AC-E8FD-30F0-9BA6-FCFB7A8BD290';
const SONGPA_CENTER = fromLonLat([127.105, 37.5145]);

// 용도별 색상 팔레트
const USAGE_COLORS = {
  '공동주택': '#FF8C00',
  '단독주택': '#DC143C',
  '제1종근린생활시설': '#00CED1',
  '제2종근린생활시설': '#87CEEB',
  '업무시설': '#4169E1',
  '판매시설': '#FF69B4',
  '교육연구시설': '#9370DB',
  '의료시설': '#FF6347',
  '노인복지시설': '#FFD700',
  '숙박시설': '#8B4513',
  '종교시설': '#9932CC',
  '운동시설': '#32CD32',
  '문화및집회시설': '#B8860B',
  '자동차관련시설': '#708090',
  '공장': '#808080',
  '창고시설': '#556B2F',
  '위험물저장및처리시설': '#8B0000',
  '방송통신시설': '#4B0082',
  '관광휴게시설': '#FF4500',
  '수련시설': '#00FF7F',
  '교정및군사시설': '#2F4F4F',
  '묘지관련시설': '#696969',
  '동물및식물관련시설': '#228B22',
  '기타시설': '#20B2AA',
  '오락시설': '#FF1493',
  '분뇨및쓰레기처리시설': '#A0522D',
  '근린생활시설': '#A0522D',
  '발전시설': '#FFD700',
  '미등록': '#D3D3D3',
  'default': '#AAAAAA'
};

// 용도지역 색상 팔레트
const ZONING_COLORS = {
  '제1종전용주거지역': '#FFF0F0',
  '제2종전용주거지역': '#FFD0D0',
  '제1종일반주거지역': '#FFB0B0',
  '제2종일반주거지역': '#FF9090',
  '제3종일반주거지역': '#FF7070',
  '준주거지역': '#FF5050',
  '중심상업지역': '#FF0000',
  '일반상업지역': '#FF4444',
  '근린상업지역': '#FF8888',
  '유통상업지역': '#FFB3B3',
  '전용공업지역': '#808080',
  '일반공업지역': '#999999',
  '준공업지역': '#BBBBBB',
  '녹지지역': '#90EE90',
  '자연녹지지역': '#32CD32',
  '생산녹지지역': '#228B22',
  '보전녹지지역': '#006400',
  '미지정': '#DDDDDD',
  'default': '#CCCCCC'
};

// 지목 색상 팔레트
const JMOK_COLORS = {
  '대': '#FF8C00',
  '전': '#90EE90',
  '답': '#4169E1',
  '임야': '#228B22',
  '도로': '#808080',
  '공원': '#32CD32',
  '학교용지': '#9370DB',
  '하천': '#87CEEB',
  '구거': '#4682B4',
  '제방': '#DEB887',
  '유지': '#00CED1',
  '잡종지': '#C0C0C0',
  '창고용지': '#556B2F',
  '주차장': '#708090',
  '기타': '#AAAAAA',
  'default': '#CCCCCC'
};

// 전역 변수
let map;
let parcelLayer;
let adminLayer;
let censusLayer;
let buildingsData = {};
let landUseData = {};
let statsData = {};
let currentOpacity = 0.8;
let showLabels = true;
let currentMode = 'usage';

// 유틸리티 함수
function hexToRgba(hex, alpha = 1) {
  const r = parseInt(hex.slice(1,3), 16);
  const g = parseInt(hex.slice(3,5), 16);
  const b = parseInt(hex.slice(5,7), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}

function formatNumber(n) {
  return Math.round(n).toLocaleString('ko-KR');
}

// 로딩 스피너 표시/숨김
function showLoading(message = '데이터 로딩 중...') {
  document.body.insertAdjacentHTML('beforeend',
    `<div id="loading">${message}</div>`
  );
}

function hideLoading() {
  const loading = document.getElementById('loading');
  if (loading) loading.remove();
}

// 지도 초기화
function initMap() {
  // V-World 배경지도
  const vworldLayer = new TileLayer({
    source: new XYZ({
      url: `https://api.vworld.kr/req/wmts/1.0.0/${VWORLD_KEY}/Base/{z}/{y}/{x}.png`,
      crossOrigin: 'anonymous',
    }),
    zIndex: 0,
  });

  map = new Map({
    target: 'map',
    layers: [vworldLayer],
    view: new View({
      center: SONGPA_CENTER,
      zoom: 13,
      minZoom: 11,
      maxZoom: 19,
    }),
  });
}

// 데이터 로드
async function loadAllData() {
  try {
    showLoading();

    const [parcelsGeoJSON, buildingsJSON, adminGeoJSON, landUseJSON, censusGeoJSON, statsJSON] = await Promise.all([
      fetch('./data/parcels.geojson').then(r => r.json()),
      fetch('./data/buildings.json').then(r => r.json()),
      fetch('./data/admin_boundary.geojson').then(r => r.json()),
      fetch('./data/land_use.json').then(r => r.json()),
      fetch('./data/census_tracts.geojson').then(r => r.json()),
      fetch('./data/stats.json').then(r => r.json()),
    ]);

    buildingsData = buildingsJSON;
    landUseData = landUseJSON;
    statsData = statsJSON;

    createLayers(parcelsGeoJSON, adminGeoJSON, censusGeoJSON);
    setupEventListeners();
    updateStats();
    renderLegend();

    hideLoading();
  } catch (error) {
    console.error('데이터 로드 실패:', error);
    hideLoading();
  }
}

// 필지 스타일 함수 - ⚠️ 실제 PNU 기반으로 수정
function parcelStyleFn(feature, resolution) {
  const pnu = feature.get('pnu');  // 실제 필지 PNU 사용
  let color = USAGE_COLORS['미등록'];
  let categoryName = '미등록';

  // 모드별 스타일링
  if (currentMode === 'usage') {
    // PNU로 buildings.json에서 건물 정보 lookup
    const building = buildingsData[pnu];
    if (building) {
      const usage_name = building.usage_name || '미등록';
      color = USAGE_COLORS[usage_name] || USAGE_COLORS['default'];
      categoryName = usage_name;
    } else {
      categoryName = '미등록';
      color = USAGE_COLORS['미등록'];
    }
  } else if (currentMode === 'zoning') {
    // PNU로 토지특성 정보 lookup
    const landInfo = landUseData[pnu];
    if (landInfo) {
      const zoning_name = landInfo.zoning_name || '미지정';
      color = ZONING_COLORS[zoning_name] || ZONING_COLORS['default'];
      categoryName = zoning_name;
    } else {
      categoryName = '미지정';
      color = ZONING_COLORS['미지정'];
    }
  } else if (currentMode === 'jmok') {
    // PNU로 지목 정보 lookup
    const landInfo = landUseData[pnu];
    if (landInfo) {
      const jmok_name = landInfo.jmok_name || '기타';
      color = JMOK_COLORS[jmok_name] || JMOK_COLORS['default'];
      categoryName = jmok_name;
    } else {
      categoryName = '기타';
      color = JMOK_COLORS['기타'];
    }
  }

  // 캐싱을 위해 feature에 저장
  feature.set('_category', categoryName, true);
  feature.set('_color', color, true);

  return new Style({
    fill: new Fill({ color: hexToRgba(color, currentOpacity) }),
    stroke: new Stroke({
      color: resolution > 50 ? 'transparent' : 'rgba(0,0,0,0.3)',
      width: 0.4
    }),
  });
}

// 행정구역 스타일 함수
function adminStyleFn(feature, resolution) {
  const name = feature.get('emd_nm');
  const styles = [
    new Style({
      stroke: new Stroke({ color: '#000', width: 2.5 }),
    }),
  ];

  // 이름 라벨 (해상도가 충분히 작을 때만 표시)
  if (showLabels && resolution < 30) {
    styles.push(new Style({
      text: new Text({
        text: name,
        font: 'bold 13px Noto Sans KR, sans-serif',
        fill: new Fill({ color: '#fff' }),
        stroke: new Stroke({ color: '#000', width: 3 }),
        overflow: true,
      }),
    }));
  }
  return styles;
}

// 집계구 스타일 함수
function censusStyleFn(feature, resolution) {
  const pop_density = feature.get('pop_density') || 0;
  const min_density = 5000;
  const max_density = 20000;

  // 인구밀도에 따른 단계구분도 색상
  function getCensusColor(value, min, max) {
    const ratio = Math.max(0, Math.min(1, (value - min) / (max - min)));
    if (ratio < 0.2) return '#FFF5F0';
    if (ratio < 0.4) return '#FDCAB5';
    if (ratio < 0.6) return '#FC8A6B';
    if (ratio < 0.8) return '#F24632';
    return '#BD1316';
  }

  const color = getCensusColor(pop_density, min_density, max_density);

  return new Style({
    fill: new Fill({ color: hexToRgba(color, 0.6) }),
    stroke: new Stroke({ color: '#333', width: 1 }),
  });
}

// 레이어 생성
function createLayers(parcelsGeoJSON, adminGeoJSON, censusGeoJSON) {
  // 필지 레이어 - ⚠️ 올바른 좌표계 변환 설정
  const parcelFeatures = new GeoJSON().readFeatures(parcelsGeoJSON, {
    dataProjection: 'EPSG:4326',       // GeoJSON 원본 좌표계 (WGS84)
    featureProjection: 'EPSG:3857',    // OpenLayers 지도 좌표계 (Web Mercator)
  });

  const parcelSource = new VectorSource({
    features: parcelFeatures,
  });

  parcelLayer = new VectorLayer({
    source: parcelSource,
    style: parcelStyleFn,
    zIndex: 1,
    opacity: 1,
  });
  map.addLayer(parcelLayer);

  // 집계구 레이어 (기본적으로 숨김)
  const censusFeatures = new GeoJSON().readFeatures(censusGeoJSON, {
    dataProjection: 'EPSG:4326',
    featureProjection: 'EPSG:3857',
  });

  const censusSource = new VectorSource({
    features: censusFeatures,
  });

  censusLayer = new VectorLayer({
    source: censusSource,
    style: censusStyleFn,
    zIndex: 1.5,
    visible: false,
  });
  map.addLayer(censusLayer);

  // 행정구역 경계 레이어
  const adminFeatures = new GeoJSON().readFeatures(adminGeoJSON, {
    dataProjection: 'EPSG:4326',
    featureProjection: 'EPSG:3857',
  });

  const adminSource = new VectorSource({
    features: adminFeatures,
  });

  adminLayer = new VectorLayer({
    source: adminSource,
    style: adminStyleFn,
    zIndex: 2,
  });
  map.addLayer(adminLayer);
}

// 팝업 클릭 이벤트
function setupMapInteraction() {
  map.on('singleclick', (evt) => {
    // 집계구 레이어 먼저 확인
    const censusFeature = map.forEachFeatureAtPixel(evt.pixel, f => f, {
      layerFilter: l => l === censusLayer,
    });

    if (censusFeature && censusLayer.getVisible()) {
      const tot_cd = censusFeature.get('tot_cd');
      const emd_nm = censusFeature.get('emd_nm');
      const pop_total = censusFeature.get('pop_total') || 0;
      const household = censusFeature.get('household') || 0;
      const pop_density = censusFeature.get('pop_density') || 0;

      const content = `
        <div class="popup-row"><strong>집계구 ${tot_cd}</strong></div>
        <div class="popup-row">
          <span class="popup-label">법정동:</span>${emd_nm}
        </div>
        <div class="popup-row">
          <span class="popup-label">총 인구:</span>${formatNumber(pop_total)} 명
        </div>
        <div class="popup-row">
          <span class="popup-label">가구수:</span>${formatNumber(household)} 가구 · 밀도 ${formatNumber(pop_density)} 인/km²
        </div>
      `;

      document.getElementById('popup-content').innerHTML = content;

      const popupEl = document.getElementById('popup');
      popupEl.classList.remove('hidden');
      popupEl.style.left = (evt.pixel[0] + 10) + 'px';
      popupEl.style.top = (evt.pixel[1] - 60) + 'px';
      return;
    }

    // 필지 레이어 확인
    const feature = map.forEachFeatureAtPixel(evt.pixel, f => f, {
      layerFilter: l => l === parcelLayer,
    });

    if (feature) {
      const pnu = feature.get('pnu');
      const jibun = feature.get('jibun') || '-';

      // PNU로 건물 정보 lookup
      const building = buildingsData[pnu] || {};
      const usage_name = building.usage_name || '미등록';
      const land_area = building.land_area || 0;

      // PNU로 토지특성 정보 lookup
      const landInfo = landUseData[pnu] || {};
      const zoning_name = landInfo.zoning_name || '-';
      const jmok_name = landInfo.jmok_name || '-';

      const content = `
        <div class="popup-row"><strong>필지 ${pnu}</strong></div>
        <div class="popup-row">
          <span class="popup-label">용도지역:</span>${zoning_name}
        </div>
        <div class="popup-row">
          <span class="popup-label">주용도:</span>${usage_name}
        </div>
        <div class="popup-row">
          <span class="popup-label">지목:</span>${jmok_name} · 토지 ${formatNumber(land_area)} m²
        </div>
      `;

      document.getElementById('popup-content').innerHTML = content;

      const popupEl = document.getElementById('popup');
      popupEl.classList.remove('hidden');
      popupEl.style.left = (evt.pixel[0] + 10) + 'px';
      popupEl.style.top = (evt.pixel[1] - 60) + 'px';
    } else {
      document.getElementById('popup').classList.add('hidden');
    }
  });
}

// 도넛차트 그리기
function drawDonutChart(canvas, data) {
  const ctx = canvas.getContext('2d');
  const cx = canvas.width / 2;
  const cy = canvas.height / 2;
  const outerR = 78;
  const innerR = 48;

  ctx.clearRect(0, 0, canvas.width, canvas.height);

  if (!data || data.length === 0) return;

  let startAngle = -Math.PI / 2;
  const total = data.reduce((s, d) => s + d.count, 0);

  if (total === 0) return;

  for (const item of data) {
    if (item.count > 0) {
      const slice = (item.count / total) * 2 * Math.PI;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, outerR, startAngle, startAngle + slice);
      ctx.closePath();
      ctx.fillStyle = item.color;
      ctx.fill();
      startAngle += slice;
    }
  }

  // 가운데 구멍 (도넛 모양)
  ctx.beginPath();
  ctx.arc(cx, cy, innerR, 0, 2 * Math.PI);
  ctx.fillStyle = 'rgba(15,20,40,0.92)';
  ctx.fill();

  // 중앙 텍스트: 최대 항목 이름 + 비율
  const top = data.find(d => d.count > 0) || data[0];
  if (top) {
    ctx.fillStyle = '#fff';
    ctx.font = 'bold 12px Noto Sans KR, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    // 텍스트 길이에 따라 잘라서 표시
    const maxLength = 8;
    const displayName = top.name.length > maxLength ? top.name.substring(0, maxLength) + '...' : top.name;

    ctx.fillText(displayName, cx, cy - 8);
    ctx.font = '11px Noto Sans KR, sans-serif';
    ctx.fillStyle = '#aaa';
    ctx.fillText(`${top.percent.toFixed(1)}%`, cx, cy + 10);
  }
}

// 통계 테이블 렌더링
function renderStatsTable(data) {
  const tbody = document.getElementById('stats-tbody');
  tbody.innerHTML = '';

  for (const item of data) {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>
        <div class="td-category">
          <div class="td-color" style="background:${item.color}"></div>
          <span>${item.name}</span>
        </div>
      </td>
      <td>${formatNumber(item.count)}</td>
      <td>${formatNumber(item.area)}</td>
      <td>${item.percent.toFixed(1)}%</td>
    `;
    tbody.appendChild(tr);
  }
}

// 범례 렌더링
function renderLegend() {
  let data = [];

  switch (currentMode) {
    case 'usage':
      data = statsData['건축물주용도'] || [];
      break;
    case 'zoning':
      data = statsData['용도지역'] || [];
      break;
    case 'jmok':
      data = statsData['지목'] || [];
      break;
    default:
      data = statsData['건축물주용도'] || [];
  }

  const legend = document.getElementById('legend');
  legend.innerHTML = '';

  for (const item of data.slice(0, 10)) { // 상위 10개만 표시
    const div = document.createElement('div');
    div.className = 'legend-item';
    div.innerHTML = `
      <div class="legend-color" style="background:${item.color}"></div>
      <span>${item.name}</span>
    `;
    legend.appendChild(div);
  }
}

// 통계 업데이트
function updateStats(tab = 'usage') {
  let data = [];
  let subtitle = '';

  switch (tab) {
    case 'usage':
      data = statsData['건축물주용도'] || [];
      subtitle = '건축물대장 국토부 · 연면적 가중';
      break;
    case 'zoning':
      data = statsData['용도지역'] || [];
      subtitle = '국토의 계획 및 이용에 관한 법률 · 필지 수 기준';
      break;
    case 'jmok':
      data = statsData['지목'] || [];
      subtitle = '지적법 · 토지 면적 기준';
      break;
    case 'jipgye':
      // 집계구 통계 - 추후 구현
      data = [
        { name: '집계구 데이터', count: 1278, area: 0, percent: 100, color: '#4da6ff' },
        { name: '통계청 SGIS API 키가', count: 0, area: 0, percent: 0, color: '#888' },
        { name: '필요합니다', count: 0, area: 0, percent: 0, color: '#666' }
      ];
      subtitle = 'SGIS API 연동 필요';
      break;
  }

  // 부제목 업데이트
  document.querySelector('.tab-subtitle').textContent = subtitle;

  // 도넛차트 그리기
  const canvas = document.getElementById('donut-chart');
  drawDonutChart(canvas, data);

  // 테이블 업데이트
  renderStatsTable(data);

  // 요약 정보 업데이트
  const summary = statsData.summary || {};
  document.getElementById('total-parcels').textContent = formatNumber(summary.total_parcels || 0);
  document.getElementById('total-area').textContent = formatNumber(summary.total_area || 0);
  document.getElementById('matched-count').textContent = formatNumber(summary.matched_parcels || 0);
}

// 이벤트 리스너 설정
function setupEventListeners() {
  // 법정동 경계 토글
  document.getElementById('chk-admin').addEventListener('change', e => {
    adminLayer.setVisible(e.target.checked);
  });

  // 이름 라벨 토글
  document.getElementById('chk-label').addEventListener('change', e => {
    showLabels = e.target.checked;
    adminLayer.changed(); // 스타일 재적용
  });

  // 집계구 통계 토글
  document.getElementById('chk-jipgye').addEventListener('change', e => {
    censusLayer.setVisible(e.target.checked);
  });

  // 필지 토글
  document.getElementById('chk-parcel').addEventListener('change', e => {
    parcelLayer.setVisible(e.target.checked);
    document.getElementById('parcel-controls').style.display =
      e.target.checked ? 'block' : 'none';
  });

  // 투명도 슬라이더
  document.getElementById('opacity-slider').addEventListener('input', e => {
    currentOpacity = e.target.value / 100;
    document.getElementById('opacity-label').textContent = e.target.value + '%';
    parcelLayer.changed(); // 스타일 함수 재실행
  });

  // 드롭다운: 건축물 주용도 / 용도지역 / 지목 선택
  document.getElementById('parcel-mode').addEventListener('change', e => {
    currentMode = e.target.value;
    parcelLayer.changed();
    renderLegend();
    // 현재 탭도 모드에 맞게 변경
    const tabMap = {
      'usage': 'usage',
      'zoning': 'zoning',
      'jmok': 'jmok'
    };
    updateStats(tabMap[currentMode] || 'usage');
  });

  // 통계 패널 탭 선택
  document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      updateStats(tab.dataset.tab);
    });
  });

  // 통계 패널 닫기
  document.getElementById('close-stats').addEventListener('click', () => {
    document.getElementById('stats-panel').style.display = 'none';
  });

  // 맵 상호작용 설정
  setupMapInteraction();
}

// 초기화
async function init() {
  initMap();
  await loadAllData();
}

// 앱 시작
init().catch(console.error);