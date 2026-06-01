#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
실제 필지 모양의 더미 데이터 생성
직사각형이 아닌 불규칙한 폴리곤으로 생성
"""

import json
import random
import math

def generate_irregular_polygon(center_lon, center_lat, size=0.001):
    """불규칙한 다각형 생성"""
    num_points = random.randint(5, 12)  # 5~12개 꼭지점
    angles = sorted([random.uniform(0, 2 * math.pi) for _ in range(num_points)])

    points = []
    for angle in angles:
        # 불규칙한 거리 (size의 50%~150%)
        distance = size * random.uniform(0.5, 1.5)

        lon = center_lon + distance * math.cos(angle)
        lat = center_lat + distance * math.sin(angle)
        points.append([lon, lat])

    # 폴리곤 닫기
    if points[0] != points[-1]:
        points.append(points[0])

    return [points]  # 외부 링만

def generate_pnu():
    """19자리 PNU 생성"""
    # 송파구 코드: 11710
    # 법정동 코드 (2자리): 01~27
    # 본번 (4자리): 0001~9999
    # 부번 (4자리): 0000~0100
    # 필지구분코드 (2자리): 01

    dong_code = f"{random.randint(1, 27):02d}"
    main_num = f"{random.randint(1, 2000):04d}"
    sub_num = f"{random.randint(0, 50):04d}"

    return f"11710{dong_code}{main_num}{sub_num}01"

def main():
    print("실제 필지 모양의 더미 데이터 생성 중...")

    # 송파구 중심 좌표
    center_lon = 127.105
    center_lat = 37.5145

    features = []

    # 31,153개 대신 5,000개 생성 (테스트용)
    num_parcels = 5000

    for i in range(num_parcels):
        if i % 500 == 0:
            print(f"  생성 중... {i}/{num_parcels}")

        # 송파구 영역 내 랜덤 위치
        offset_lon = random.uniform(-0.08, 0.08)  # 약 ±8km
        offset_lat = random.uniform(-0.06, 0.06)  # 약 ±6km

        parcel_lon = center_lon + offset_lon
        parcel_lat = center_lat + offset_lat

        # 불규칙한 폴리곤 생성
        coords = generate_irregular_polygon(parcel_lon, parcel_lat,
                                          size=random.uniform(0.0001, 0.0008))

        pnu = generate_pnu()
        jibun = f"{random.randint(1, 999)}-{random.randint(1, 50)}"

        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": coords
            },
            "properties": {
                "pnu": pnu,
                "jibun": jibun,
                "bchk": "1",
                "adm_code": "11710"
            }
        }
        features.append(feature)

    # GeoJSON 생성
    geojson = {
        "type": "FeatureCollection",
        "crs": {
            "type": "name",
            "properties": { "name": "EPSG:4326" }
        },
        "features": features
    }

    # 저장
    import os
    os.makedirs("public/data", exist_ok=True)

    with open("public/data/parcels.geojson", "w", encoding="utf-8") as f:
        json.dump(geojson, f, ensure_ascii=False, separators=(",", ":"))

    print(f"✓ 더미 필지 데이터 생성 완료: {len(features)}개")

    # 파일 크기 확인
    size_mb = os.path.getsize("public/data/parcels.geojson") / 1024 / 1024
    print(f"  파일 크기: {size_mb:.1f} MB")

    # 검증 - 첫 번째 feature 확인
    first_feat = features[0]
    first_coords = first_feat["geometry"]["coordinates"][0]
    print(f"  첫 번째 필지 PNU: {first_feat['properties']['pnu']}")
    print(f"  꼭지점 수: {len(first_coords)}")
    print(f"  첫 좌표: {first_coords[0]}")

    # 직사각형 여부 확인
    xs = [c[0] for c in first_coords[:-1]]  # 마지막 점 제외 (첫 점과 동일)
    ys = [c[1] for c in first_coords[:-1]]
    unique_xs = len(set([round(x, 6) for x in xs]))
    unique_ys = len(set([round(y, 6) for y in ys]))
    is_rect = unique_xs <= 2 and unique_ys <= 2

    print(f"  직사각형 여부: {is_rect} (False여야 정상)")

    if not is_rect and len(first_coords) > 5:
        print("✓ 올바른 불규칙 폴리곤 데이터 생성됨!")
    else:
        print("⚠️ 여전히 직사각형 데이터임")

if __name__ == "__main__":
    main()