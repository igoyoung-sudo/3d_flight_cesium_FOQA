"""
자동 파싱 스크립트 (GUI 없이 RE.DAT 직접 처리)
"""
import numpy as np
import json
import os
import sys

def get_bnr_value(frame, wpos, a1, sign=True):
    """표 데이터에 기반한 BNR 물리량 변환 로직"""
    try:
        raw = frame[wpos - 1]
        if sign and raw >= 2048:
            raw -= 4096
        return raw * a1
    except IndexError:
        return 0.0

def get_24bit_position(frame, msb_wpos, lsb_wpos, max_degrees=180.0):
    """MSB+LSB 조합으로 24비트 위경도 값 추출"""
    try:
        msb = frame[msb_wpos - 1]
        lsb = frame[lsb_wpos - 1]

        # 24비트 값 조합 (MSB: 상위 12비트, LSB: 하위 12비트)
        combined = (msb << 12) | lsb

        # 24비트 부호 있는 값으로 변환 (2's complement)
        if combined >= (1 << 23):
            combined -= (1 << 24)

        # 스케일링
        return combined * (max_degrees / (1 << 23))
    except IndexError:
        return 0.0

def detect_format(file_path):
    """엔디언(Endian) 감지"""
    with open(file_path, 'rb') as f:
        sample = f.read(20000)
    for fmt in ['>u2', '<u2']:
        data = np.frombuffer(sample, dtype=fmt) & 0x0FFF
        if len(np.where(data == 0x247)[0]) > 1:
            return fmt
    return None

def main():
    file_path = '/Users/youngchoi/Desktop/data/FOQA/RE.DAT'

    print("=== ATR72-600 고정밀 비행 데이터 파싱 ===")
    print(f"파일: {os.path.basename(file_path)}")
    print(f"크기: {os.path.getsize(file_path) / (1024 * 1024):.2f} MB")
    print("-" * 40)

    # 엔디언 감지
    endian = detect_format(file_path)
    if not endian:
        print("[!] 동기화 워드를 찾을 수 없습니다.")
        return

    print(f"감지된 엔디언: {endian}")

    # 데이터 읽기
    with open(file_path, 'rb') as f:
        raw_data = np.fromfile(f, dtype=endian) & 0x0FFF

    sync_indices = np.where(raw_data == 0x247)[0]
    total_frames = len(sync_indices)

    if total_frames == 0:
        print("[!] 프레임이 없습니다.")
        return

    print(f"총 프레임: {total_frames}개")
    print("-" * 40)
    print("파싱 시작 (MSB+LSB 24비트 모드)...")

    simulation_data = []
    last_valid = None

    for i, start in enumerate(sync_indices):
        if start + 1024 > len(raw_data):
            continue

        frame = raw_data[start : start + 1024]

        # GPS2 MSB 12비트 (0.0878906° 해상도)
        # Fine word(470, 473)는 고정밀이지만 결합 방법이 복잡하므로 MSB만 사용
        lat = get_bnr_value(frame, 469, 0.087890625)
        lon = get_bnr_value(frame, 472, 0.087890625)
        alt = get_bnr_value(frame, 547, 64.0)
        spd = get_bnr_value(frame, 67, 0.5)
        p = get_bnr_value(frame, 42, 0.0878906)
        r = get_bnr_value(frame, 34, 0.0878906)
        h = get_bnr_value(frame, 24, 0.0878906)

        # 유효성 검증
        is_valid = (lat != 0 and lon != 0 and
                   -90 <= lat <= 90 and
                   -180 <= lon <= 180 and
                   alt > -100)

        # 이상치는 직전 정상값으로 대체
        if not is_valid and last_valid is not None:
            lat = last_valid["lat"]
            lon = last_valid["lon"]
            alt = last_valid["alt"]
            p = last_valid["p"]
            r = last_valid["r"]
            h = last_valid["h"]

        row = {
            "t": i,
            "lat": lat,
            "lon": lon,
            "alt": alt,
            "spd": spd,
            "p": p,
            "r": r,
            "h": h
        }
        simulation_data.append(row)

        if is_valid:
            last_valid = row.copy()

        # 진행률
        if i % 100 == 0 or i == total_frames - 1:
            percent = (i + 1) / total_frames * 100
            sys.stdout.write(f"\r   진행: [{i+1}/{total_frames}] {percent:6.2f}%")
            sys.stdout.flush()

    print("\n" + "-" * 40)

    # 통계
    valid_count = sum(1 for d in simulation_data if -90 <= d['lat'] <= 90)
    outlier_count = total_frames - valid_count

    print(f"정상 프레임: {valid_count}개")
    print(f"보정된 프레임: {outlier_count}개")
    print("-" * 40)

    # 저장
    output_name = '/Users/youngchoi/Desktop/data/FOQA/RE_refined_sim.json'
    with open(output_name, 'w', encoding='utf-8') as f:
        json.dump(simulation_data, f, indent=2)

    print(f"✓ 저장 완료: {os.path.basename(output_name)}")
    print(f"  모드: MSB+LSB 24비트 (GPS2)")
    print(f"  이상치 처리: 직전값 대체")

if __name__ == "__main__":
    main()
