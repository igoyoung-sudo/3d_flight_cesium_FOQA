"""
원본 DAT 파일의 특정 프레임을 상세 분석하여 파싱 문제인지 데이터 문제인지 확인
"""
import numpy as np
import json

def detect_format(file_path):
    """엔디언(Endian) 감지"""
    with open(file_path, 'rb') as f:
        sample = f.read(20000)
    for fmt in ['>u2', '<u2']:
        data = np.frombuffer(sample, dtype=fmt) & 0x0FFF
        if len(np.where(data == 0x247)[0]) > 1:
            return fmt
    return None

def get_bnr_value(frame, wpos, a1, sign=True):
    """BNR 변환 (상세 로그 포함)"""
    try:
        raw = frame[wpos - 1]
        raw_orig = raw
        if sign and raw >= 2048:
            raw -= 4096
        result = raw * a1
        print(f"    Word {wpos}: raw=0x{raw_orig:03X} ({raw_orig}) → signed={raw} → scaled={result:.6f}")
        return result
    except IndexError:
        print(f"    Word {wpos}: INDEX ERROR")
        return 0.0

def analyze_frame(raw_data, frame_index, sync_indices):
    """특정 프레임 상세 분석"""
    if frame_index >= len(sync_indices):
        print(f"프레임 {frame_index}는 존재하지 않습니다.")
        return

    start = sync_indices[frame_index]
    if start + 1024 > len(raw_data):
        print(f"프레임 {frame_index}는 불완전합니다.")
        return

    frame = raw_data[start : start + 1024]

    print(f"\n{'='*60}")
    print(f"프레임 {frame_index} 분석 (Sync word at byte offset {start})")
    print(f"{'='*60}")
    print(f"Sync word: 0x{frame[0]:03X} (should be 0x247)")
    print()

    print("GPS2 데이터 (현재 사용 중):")
    lat = get_bnr_value(frame, 469, 0.087890625)
    lon = get_bnr_value(frame, 472, 0.087890625)
    print(f"  → Latitude 2:  {lat:.6f}°")
    print(f"  → Longitude 2: {lon:.6f}°")
    print()

    print("GPS1 데이터 (참고):")
    lat1 = get_bnr_value(frame, 450, 0.087890625)
    lon1 = get_bnr_value(frame, 405, 0.087890625)
    print(f"  → Latitude 1:  {lat1:.6f}°")
    print(f"  → Longitude 1: {lon1:.6f}°")
    print()

    print("기타 파라미터:")
    alt = get_bnr_value(frame, 547, 64.0)
    spd = get_bnr_value(frame, 67, 0.5)
    p = get_bnr_value(frame, 42, 0.0878906)
    r = get_bnr_value(frame, 34, 0.0878906)
    h = get_bnr_value(frame, 24, 0.0878906)
    print(f"  → Altitude: {alt:.1f} ft")
    print(f"  → Speed: {spd:.1f} kts")
    print(f"  → Pitch: {p:.2f}°")
    print(f"  → Roll: {r:.2f}°")
    print(f"  → Heading: {h:.2f}°")
    print()

def main():
    file_path = '/Users/youngchoi/Desktop/data/FOQA/RE.DAT'

    print("=== 바이너리 DAT 파일 진단 도구 ===")
    print(f"파일: {file_path}")

    # 엔디언 감지
    endian = detect_format(file_path)
    if not endian:
        print("엔디언을 감지할 수 없습니다.")
        return

    print(f"감지된 엔디언: {endian}")

    # 데이터 읽기
    with open(file_path, 'rb') as f:
        raw_data = np.fromfile(f, dtype=endian) & 0x0FFF

    sync_indices = np.where(raw_data == 0x247)[0]
    print(f"총 프레임 수: {len(sync_indices)}")
    print()

    # JSON 데이터 읽기
    with open('/Users/youngchoi/Desktop/data/FOQA/RE_sim.json', 'r') as f:
        json_data = json.load(f)

    # 문제가 있는 프레임 찾기
    print("비정상 GPS 값을 가진 프레임 검색 중...")
    abnormal_frames = []
    for item in json_data[:100]:  # 처음 100개만 확인
        if abs(item['lat']) > 90 or abs(item['lon']) > 180:
            abnormal_frames.append(item['t'])
            print(f"  프레임 {item['t']}: lat={item['lat']:.2f}°, lon={item['lon']:.2f}°")

    if not abnormal_frames:
        print("  → 처음 100개 프레임에서 비정상 값을 찾지 못했습니다.")
        print("  → 정상 프레임 몇 개를 분석하겠습니다.")
        abnormal_frames = [0, 1, 2]

    # 각 비정상 프레임 상세 분석
    for frame_idx in abnormal_frames[:5]:  # 최대 5개만
        analyze_frame(raw_data, frame_idx, sync_indices)

    print("\n" + "="*60)
    print("진단 완료")
    print("="*60)
    print("\n[분석 결과 해석]")
    print("1. Word 값이 0x800(2048) 이상이면 음수로 처리됨 (2's complement)")
    print("2. Latitude/Longitude 유효 범위: -90~90° / -180~180°")
    print("3. 범위를 벗어나면 GPS 신호가 유효하지 않은 상태")
    print("4. GPS1과 GPS2 중 하나만 유효할 수 있음")

if __name__ == "__main__":
    main()
