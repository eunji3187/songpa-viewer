#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
생성된 필지 PNU에 맞는 buildings.json 업데이트
"""

import json
import random

# 주용도 리스트 (실제 비중 고려)
USAGE_TYPES = [
    ("공동주택", 0.60),
    ("단독주택", 0.15),
    ("제1종근린생활시설", 0.08),
    ("제2종근린생활시설", 0.05),
    ("업무시설", 0.04),
    ("판매시설", 0.02),
    ("교육연구시설", 0.02),
    ("의료시설", 0.01),
    ("종교시설", 0.01),
    ("운동시설", 0.005),
    ("문화및집회시설", 0.005),
    ("자동차관련시설", 0.003),
    ("숙박시설", 0.002),
]

def generate_building_data(pnu, usage_name):
    """PNU와 주용도에 맞는 건물 데이터 생성"""

    # 용도별 연면적 범위
    area_ranges = {
        "공동주택": (800, 3000),
        "단독주택": (100, 400),
        "제1종근린생활시설": (50, 300),
        "제2종근린생활시설": (80, 500),
        "업무시설": (200, 2000),
        "판매시설": (150, 1500),
        "교육연구시설": (500, 5000),
        "의료시설": (200, 1000),
        "종교시설": (300, 1200),
        "운동시설": (400, 2000),
        "문화및집회시설": (300, 1500),
        "자동차관련시설": (100, 600),
        "숙박시설": (400, 1800),
    }

    min_area, max_area = area_ranges.get(usage_name, (100, 500))
    total_area = round(random.uniform(min_area, max_area), 2)
    land_area = round(total_area * random.uniform(0.3, 0.8), 2)
    bld_area = round(total_area * random.uniform(0.4, 0.7), 2)

    # 층수 결정
    if usage_name == "공동주택":
        floors = random.randint(10, 25)
    elif usage_name in ["단독주택"]:
        floors = random.randint(1, 3)
    elif usage_name in ["교육연구시설", "업무시설"]:
        floors = random.randint(3, 15)
    else:
        floors = random.randint(1, 8)

    return {
        "usage_code": f"{random.randint(1, 30):02d}000",
        "usage_name": usage_name,
        "bld_name": f"{usage_name[:-2] if usage_name.endswith('시설') else usage_name} 건물",
        "total_area": total_area,
        "land_area": land_area,
        "bld_area": bld_area,
        "bcr": round(random.uniform(40, 80), 1),
        "far": round(random.uniform(100, 300), 1),
        "floors_above": floors,
        "floors_below": random.randint(0, 2),
        "structure": random.choice(["철근콘크리트조", "철골조", "철골철근콘크리트조", "벽돌조", "목조"]),
        "address": f"서울특별시 송파구 테스트로 {random.randint(1, 999)}"
    }

def main():
    print("buildings.json 업데이트 중...")

    # parcels.geojson 로드
    with open("public/data/parcels.geojson", "r", encoding="utf-8") as f:
        parcels = json.load(f)

    pnu_list = [f["properties"]["pnu"] for f in parcels["features"]]
    print(f"총 {len(pnu_list)}개 필지 PNU 확인")

    buildings = {}

    # 전체 필지의 약 70%에만 건물 정보 생성 (나머지는 미등록)
    num_with_buildings = int(len(pnu_list) * 0.7)
    selected_pnus = random.sample(pnu_list, num_with_buildings)

    # 주용도별 누적 확률 계산
    cumulative_prob = []
    total = 0
    for usage, prob in USAGE_TYPES:
        total += prob
        cumulative_prob.append((usage, total))

    for i, pnu in enumerate(selected_pnus):
        if i % 500 == 0:
            print(f"  처리 중... {i}/{len(selected_pnus)}")

        # 주용도 결정
        rand = random.random()
        usage_name = "미등록"
        for usage, cum_prob in cumulative_prob:
            if rand <= cum_prob:
                usage_name = usage
                break

        buildings[pnu] = generate_building_data(pnu, usage_name)

    # 저장
    with open("public/data/buildings.json", "w", encoding="utf-8") as f:
        json.dump(buildings, f, ensure_ascii=False, separators=(",", ":"))

    print(f"건물 정보 생성 완료: {len(buildings)}개")

    # 통계 출력
    usage_counts = {}
    for building in buildings.values():
        usage = building["usage_name"]
        usage_counts[usage] = usage_counts.get(usage, 0) + 1

    print("\n주용도별 분포:")
    for usage, count in sorted(usage_counts.items(), key=lambda x: -x[1]):
        percent = count / len(buildings) * 100
        print(f"  {usage}: {count}개 ({percent:.1f}%)")

if __name__ == "__main__":
    main()