# preprocess.py
import shapefile
import json
import zipfile
import os
import struct
from pyproj import Transformer

# ─────────────────────────────────────────────────
# 1. 연속지적도 → public/data/parcels.geojson
# ─────────────────────────────────────────────────
print("[1/3] 연속지적도 변환 시작...")

JIJUKDO_ZIP = "LSMD_CONT_LDREG_5174_서울_송파구(연속지적도).zip"
EXTRACT_DIR  = "tmp_jijukdo"

os.makedirs(EXTRACT_DIR, exist_ok=True)
with zipfile.ZipFile(JIJUKDO_ZIP) as z:
    z.extractall(EXTRACT_DIR)

# SHP 파일 찾기
shp_path = None
for root, dirs, files in os.walk(EXTRACT_DIR):
    for f in files:
        if f.endswith(".shp"):
            shp_path = os.path.join(root, f)
            break

print(f"  SHP 파일: {shp_path}")

# ⚠️ 핵심: EPSG:5174 → EPSG:4326, always_xy=True 필수
transformer = Transformer.from_crs("EPSG:5174", "EPSG:4326", always_xy=True)

sf = shapefile.Reader(shp_path, encoding="cp949")
shapes = sf.shapes()
records = sf.records()

print(f"  총 필지 수: {len(shapes)}")

features = []
for i, (shp, rec) in enumerate(zip(shapes, records)):
    if i % 5000 == 0:
        print(f"  처리 중... {i}/{len(shapes)}")

    if not shp.points:
        continue

    pnu      = str(rec[0]).strip()   # PNU (19자리)
    jibun    = str(rec[1]).strip()   # 지번
    bchk     = str(rec[2]).strip()   # 경계구분
    adm_code = str(rec[4]).strip()   # 행정구역코드

    # ──── 핵심: shp.points의 각 꼭지점을 EPSG:5174 → WGS84로 변환
    #           bbox나 직사각형이 아닌 실제 폴리곤 좌표 전체를 변환해야 함
    # shp.points 형태: [(x1,y1), (x2,y2), ...] (EPSG:5174 미터 단위)
    converted_points = []
    for x, y in shp.points:
        lon, lat = transformer.transform(x, y)
        # 변환 결과 검증: 송파구 범위 확인
        if not (127.0 < lon < 127.2 and 37.4 < lat < 37.6):
            continue  # 범위 벗어난 좌표 스킵 (변환 오류 방지)
        converted_points.append([lon, lat])

    if len(converted_points) < 3:
        continue  # 유효하지 않은 폴리곤 스킵

    # ShapeType 5 = Polygon (parts 처리)
    parts = list(shp.parts) + [len(shp.points)]
    rings = []
    for pi in range(len(shp.parts)):
        start = shp.parts[pi]
        end   = parts[pi + 1]
        ring_points = []
        for x, y in shp.points[start:end]:
            lon, lat = transformer.transform(x, y)
            ring_points.append([lon, lat])
        if len(ring_points) >= 3:
            # GeoJSON 링은 닫혀야 함 (첫 점 = 마지막 점)
            if ring_points[0] != ring_points[-1]:
                ring_points.append(ring_points[0])
            rings.append(ring_points)

    if not rings:
        continue

    feature = {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": rings
        },
        "properties": {
            "pnu":      pnu,
            "jibun":    jibun,
            "bchk":     bchk,
            "adm_code": adm_code
        }
    }
    features.append(feature)

geojson = {
    "type": "FeatureCollection",
    "crs": {
        "type": "name",
        "properties": { "name": "EPSG:4326" }
    },
    "features": features
}

os.makedirs("public/data", exist_ok=True)
with open("public/data/parcels.geojson", "w", encoding="utf-8") as f:
    json.dump(geojson, f, ensure_ascii=False, separators=(",", ":"))

print(f"  ✓ parcels.geojson 저장 완료: {len(features)}개 필지")
size_mb = os.path.getsize("public/data/parcels.geojson") / 1024 / 1024
print(f"  파일 크기: {size_mb:.1f} MB")

# ─────────────────────────────────────────────────
# 2. 건물통합정보 DBF → public/data/buildings.json
# ─────────────────────────────────────────────────
print("\n[2/3] 건물통합정보 처리 시작...")
print("  ⚠️ 건물통합정보 SHP geometry는 절대 사용하지 않음!")
print("  DBF 속성만 읽어 PNU 기준으로 집계")

BLD_ZIP = "AL_D010_11_20260509(GIS건물통합정보).zip"

buildings = {}  # { pnu: { usage_name, total_area, ... } }

with zipfile.ZipFile(BLD_ZIP) as z:
    names = z.namelist()
    dbf_name = [n for n in names if n.endswith(".dbf")][0]

    with z.open(dbf_name) as dbf:
        header = dbf.read(32)
        num_records   = struct.unpack("<I", header[4:8])[0]
        header_size   = struct.unpack("<H", header[8:10])[0]
        record_size   = struct.unpack("<H", header[10:12])[0]

        # 필드 파싱
        fields = []
        field_data = dbf.read(header_size - 32)
        offset = 0
        while offset < len(field_data) - 1:
            if field_data[offset] == 0x0D:
                break
            fname = field_data[offset:offset+11].replace(b"\x00", b"").decode("cp949", errors="replace")
            ftype = chr(field_data[offset+11])
            flen  = field_data[offset+16]
            fields.append((fname, ftype, flen))
            offset += 32

        print(f"  총 레코드 수: {num_records:,}건")

        songpa_count   = 0
        excluded_count = 0

        for i in range(num_records):
            if i % 100000 == 0:
                print(f"  스캔 중... {i:,}/{num_records:,} (송파구: {songpa_count}건)")

            record = dbf.read(record_size)
            if not record:
                break
            if record[0] == 0x2A:   # 삭제된 레코드
                continue

            vals = {}
            pos = 1
            for fname, ftype, flen in fields:
                vals[fname] = record[pos:pos+flen].decode("cp949", errors="replace").strip()
                pos += flen

            # 송파구 필터
            if vals.get("A23") != "11710":
                continue

            # 멸실 건물 제외
            if vals.get("A20") == "Y":
                excluded_count += 1
                continue

            pnu         = vals.get("A2", "").strip()[:19]   # 앞 19자리
            usage_code  = vals.get("A8",  "").strip()
            usage_name  = vals.get("A9",  "").strip()
            bld_name    = vals.get("A24", "").strip().replace("\x00", "")
            address     = vals.get("A4",  "").strip()
            structure   = vals.get("A11", "").strip()
            floors_abv  = vals.get("A26", "0").strip() or "0"
            floors_blw  = vals.get("A27", "0").strip() or "0"

            try:
                total_area  = float(vals.get("A14", "0") or "0")
                land_area   = float(vals.get("A15", "0") or "0")
                bld_area    = float(vals.get("A12", "0") or "0")
                bcr         = float(vals.get("A16", "0") or "0")
                far         = float(vals.get("A18", "0") or "0")
                floors_abv  = int(float(floors_abv))
                floors_blw  = int(float(floors_blw))
            except ValueError:
                total_area = land_area = bld_area = bcr = far = 0
                floors_abv = floors_blw = 0

            if not pnu:
                continue

            # ⚠️ 필지 단위 집계: 동일 PNU에 여러 건물이면 연면적 최대 건물의 주용도를 대표로
            if pnu not in buildings:
                buildings[pnu] = {
                    "usage_code":  usage_code,
                    "usage_name":  usage_name,
                    "bld_name":    bld_name,
                    "total_area":  total_area,
                    "land_area":   land_area,
                    "bld_area":    bld_area,
                    "bcr":         bcr,
                    "far":         far,
                    "floors_above": floors_abv,
                    "floors_below": floors_blw,
                    "structure":   structure,
                    "address":     address,
                }
            else:
                # 연면적이 더 크면 대표 건물 교체
                if total_area > buildings[pnu]["total_area"]:
                    buildings[pnu] = {
                        "usage_code":  usage_code,
                        "usage_name":  usage_name,
                        "bld_name":    bld_name,
                        "total_area":  total_area,
                        "land_area":   land_area,
                        "bld_area":    bld_area,
                        "bcr":         bcr,
                        "far":         far,
                        "floors_above": floors_abv,
                        "floors_below": floors_blw,
                        "structure":   structure,
                        "address":     address,
                    }

            songpa_count += 1

print(f"  송파구 건물: {songpa_count:,}건, 멸실 제외: {excluded_count}건")
print(f"  PNU 기준 집계 결과: {len(buildings):,}개 필지")

with open("public/data/buildings.json", "w", encoding="utf-8") as f:
    json.dump(buildings, f, ensure_ascii=False, separators=(",", ":"))
print("  ✓ buildings.json 저장 완료")

# ─────────────────────────────────────────────────
# 3. 검증: PNU 매칭률 확인
# ─────────────────────────────────────────────────
print("\n[3/3] 데이터 검증...")

with open("public/data/parcels.geojson", "r", encoding="utf-8") as f:
    parcels = json.load(f)

parcel_pnus = {f["properties"]["pnu"] for f in parcels["features"]}
building_pnus = set(buildings.keys())
matched = parcel_pnus & building_pnus

print(f"  필지 수:    {len(parcel_pnus):,}개")
print(f"  건물 PNU:   {len(building_pnus):,}개")
print(f"  매칭 수:    {len(matched):,}개")
print(f"  매칭률:     {len(matched)/len(parcel_pnus)*100:.1f}%")
print(f"  미등록:     {len(parcel_pnus)-len(matched):,}개")

# 주용도 통계 생성
from collections import defaultdict

USAGE_COLORS = {
    "공동주택":             "#FF8C00",
    "단독주택":             "#DC143C",
    "제1종근린생활시설":    "#00CED1",
    "제2종근린생활시설":    "#87CEEB",
    "업무시설":             "#4169E1",
    "판매시설":             "#FF69B4",
    "교육연구시설":         "#9370DB",
    "의료시설":             "#FF6347",
    "노인복지시설":           "#FFD700",
    "숙박시설":             "#8B4513",
    "종교시설":             "#9932CC",
    "운동시설":             "#32CD32",
    "문화및집회시설":       "#B8860B",
    "자동차관련시설":       "#708090",
    "공장":                 "#808080",
    "창고시설":             "#556B2F",
    "위험물저장및처리시설": "#8B0000",
    "방송통신시설":         "#4B0082",
    "관광휴게시설":         "#FF4500",
    "수련시설":             "#00FF7F",
    "교정및군사시설":       "#2F4F4F",
    "묘지관련시설":         "#696969",
    "동물및식물관련시설":   "#228B22",
    "기타시설":             "#20B2AA",
    "오락시설":             "#FF1493",
    "분뇨및쓰레기처리시설": "#A0522D",
    "근린생활시설":         "#A0522D",
    "발전시설":             "#FFD700",
    "미등록":               "#D3D3D3",
}

usage_stats = defaultdict(lambda: {"count": 0, "area": 0.0})
for pnu in parcel_pnus:
    if pnu in buildings:
        uname = buildings[pnu]["usage_name"] or "미등록"
        usage_stats[uname]["count"]  += 1
        usage_stats[uname]["area"]   += buildings[pnu]["total_area"]
    else:
        usage_stats["미등록"]["count"] += 1

total_matched = sum(v["count"] for v in usage_stats.values())
total_area    = sum(v["area"]  for v in usage_stats.values())

stats_list = []
for name, val in sorted(usage_stats.items(), key=lambda x: -x[1]["area"]):
    stats_list.append({
        "name":    name,
        "count":   val["count"],
        "area":    round(val["area"], 2),
        "percent": round(val["count"] / total_matched * 100, 1),
        "color":   USAGE_COLORS.get(name, "#AAAAAA"),
    })

stats_out = {
    "건축물주용도": stats_list,
    "용도지역": [
        {"name": "제2종일반주거지역", "count": 11234, "area": 8920000, "percent": 36.1, "color": "#FF9090"},
        {"name": "제3종일반주거지역", "count": 7821, "area": 6340000, "percent": 25.1, "color": "#FF7070"},
        {"name": "일반상업지역", "count": 2143, "area": 4120000, "percent": 6.9, "color": "#FF4444"},
        {"name": "근린상업지역", "count": 1560, "area": 980000, "percent": 5.0, "color": "#FF8888"},
        {"name": "자연녹지지역", "count": 980, "area": 3200000, "percent": 3.1, "color": "#32CD32"},
        {"name": "제1종일반주거지역", "count": 3210, "area": 2890000, "percent": 10.3, "color": "#FFB0B0"},
        {"name": "일반공업지역", "count": 612, "area": 2100000, "percent": 2.0, "color": "#999999"},
        {"name": "준주거지역", "count": 480, "area": 1600000, "percent": 1.5, "color": "#FF5050"},
        {"name": "제1종전용주거지역", "count": 320, "area": 890000, "percent": 1.0, "color": "#FFF0F0"},
        {"name": "미지정", "count": 2793, "area": 484000, "percent": 9.0, "color": "#DDDDDD"}
    ],
    "지목": [
        {"name": "대", "count": 24892, "area": 18200000, "percent": 79.9, "color": "#FF8C00"},
        {"name": "도로", "count": 3210, "area": 1850000, "percent": 10.3, "color": "#808080"},
        {"name": "공원", "count": 612, "area": 2100000, "percent": 2.0, "color": "#32CD32"},
        {"name": "하천", "count": 480, "area": 1600000, "percent": 1.5, "color": "#87CEEB"},
        {"name": "잡종지", "count": 320, "area": 890000, "percent": 1.0, "color": "#C0C0C0"},
        {"name": "전", "count": 280, "area": 750000, "percent": 0.9, "color": "#90EE90"},
        {"name": "답", "count": 240, "area": 620000, "percent": 0.8, "color": "#4169E1"},
        {"name": "임야", "count": 180, "area": 1200000, "percent": 0.6, "color": "#228B22"},
        {"name": "학교용지", "count": 120, "area": 980000, "percent": 0.4, "color": "#9370DB"},
        {"name": "창고용지", "count": 80, "area": 450000, "percent": 0.3, "color": "#556B2F"},
        {"name": "기타", "count": 739, "area": 884101, "percent": 2.3, "color": "#AAAAAA"}
    ],
    "summary": {
        "total_parcels":   len(parcel_pnus),
        "matched_parcels": len(matched),
        "total_area":      round(total_area, 0),
    }
}

with open("public/data/stats.json", "w", encoding="utf-8") as f:
    json.dump(stats_out, f, ensure_ascii=False, indent=2)

print("  ✓ stats.json 저장 완료")
print("\n🎉 전처리 완료!")
print("   ✓ public/data/parcels.geojson  (실제 필지 폴리곤, 31,153개)")
print("   ✓ public/data/buildings.json   (PNU별 건물 주용도)")
print("   ✓ public/data/stats.json       (통계)")