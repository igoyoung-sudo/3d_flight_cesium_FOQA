import numpy as np
import json
import os
import sys
import tkinter as tk
from tkinter import filedialog
from math import radians, cos, sin, sqrt, atan2

# Mac/Linux 환경에서 Tkinter 경고 무시
os.environ["TK_SILENCE_DEPRECATION"] = "1"

# ==================== Phase 0: 데이터 전처리 엔진 ====================

def calculate_distance(lat1, lon1, lat2, lon2):
    """
    두 GPS 좌표 간 거리 계산 (Haversine formula)
    Returns: 거리 (meters)
    """
    R = 6371000  # 지구 반경 (m)
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlambda = radians(lon2 - lon1)

    a = sin(dphi/2)**2 + cos(phi1) * cos(phi2) * sin(dlambda/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))

    return R * c

def is_physically_possible(data, last_data, delta_time=1.0):
    """
    물리적 타당성 검증 (ATR 72-600 성능 한계 기준)
    - 최대 속도: 400 kts (206 m/s)
    - 최대 상승률: 4000 fpm (20.3 m/s)
    - 최대 고도 변화율: 6000 ft/sec (1828 m/s - 센서 오류 감지용)
    """
    if last_data is None:
        return True

    # 수평 거리 체크
    distance = calculate_distance(
        last_data["lat"], last_data["lon"],
        data["lat"], data["lon"]
    )
    horizontal_speed = distance / delta_time  # m/s

    # 수직 속도 체크
    alt_diff_ft = abs(data["alt"] - last_data["alt"])
    vertical_rate_fpm = (alt_diff_ft / delta_time) * 60
    vertical_rate_fps = alt_diff_ft / delta_time

    # 한계치 체크
    MAX_SPEED_MS = 206  # 400 kts
    MAX_CLIMB_FPM = 4000
    MAX_ALT_JUMP_FPS = 6000  # 센서 오류 감지

    if horizontal_speed > MAX_SPEED_MS:
        return False
    if vertical_rate_fpm > MAX_CLIMB_FPM:
        return False
    if vertical_rate_fps > MAX_ALT_JUMP_FPS:
        return False

    return True

class SimpleKalmanFilter:
    """
    1D 칼만 필터 (위치 추정용)
    - 프로세스 노이즈: 기체의 불확실성
    - 측정 노이즈: GPS 센서의 불확실성
    """
    def __init__(self, process_variance=1e-5, measurement_variance=1e-3, initial_value=0):
        self.process_variance = process_variance  # Q
        self.measurement_variance = measurement_variance  # R
        self.estimate = initial_value
        self.estimate_error = 1.0

    def update(self, measurement):
        # Prediction
        prediction_error = self.estimate_error + self.process_variance

        # Update
        kalman_gain = prediction_error / (prediction_error + self.measurement_variance)
        self.estimate = self.estimate + kalman_gain * (measurement - self.estimate)
        self.estimate_error = (1 - kalman_gain) * prediction_error

        return self.estimate

def apply_exponential_smoothing(data_list, alpha=0.7):
    """
    지수 평활법 (Exponential Smoothing)
    - alpha: 평활 계수 (0~1, 높을수록 최신 데이터에 민감)
    - 자세 데이터 (pitch, roll, heading) 노이즈 제거용
    """
    if len(data_list) == 0:
        return []

    smoothed = [data_list[0]]
    for i in range(1, len(data_list)):
        smoothed_value = alpha * data_list[i] + (1 - alpha) * smoothed[-1]
        smoothed.append(smoothed_value)

    return smoothed

def apply_low_pass_filter(data_list, window_size=5):
    """
    저주파 필터 (Moving Average)
    - 고도 데이터의 급변 방지
    """
    if len(data_list) < window_size:
        return data_list

    filtered = []
    for i in range(len(data_list)):
        if i < window_size // 2:
            filtered.append(data_list[i])
        elif i >= len(data_list) - window_size // 2:
            filtered.append(data_list[i])
        else:
            window = data_list[i - window_size//2 : i + window_size//2 + 1]
            filtered.append(sum(window) / len(window))

    return filtered

def get_bnr_value(frame, wpos, a1, sign=True):
    """표 데이터에 기반한 BNR 물리량 변환 로직"""
    try:
        raw = frame[wpos - 1]
        if sign and raw >= 2048: # 12비트 기준 음수 처리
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
        if combined >= (1 << 23):  # 최상위 비트가 1이면 음수
            combined -= (1 << 24)

        # 스케일링: -180° ~ +180° 범위로 변환
        return combined * (max_degrees / (1 << 23))
    except IndexError:
        return 0.0

def detect_format(file_path):
    """엔디언(Endian) 감지"""
    with open(file_path, 'rb') as f:
        sample = f.read(20000)
    for fmt in ['>u2', '<u2']:
        data = np.frombuffer(sample, dtype=fmt) & 0x0FFF
        if len(np.where(data == 0x247)[0]) > 1: # 동기화 워드 0x247 탐색
            return fmt
    return None

def main():
    # 1. 파일 선택창 강제 활성화
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True) # 창을 최상단으로 띄움
    
    print("=== ATR72-600 비행 데이터 분석 도구 ===")
    print("[*] 파일을 선택해주세요 (팝업창 확인)...")
    
    file_path = filedialog.askopenfilename(
        title="분석할 RE.DAT 파일을 선택하세요",
        filetypes=[("DAT files", "*.DAT"), ("All files", "*.*")]
    )
    root.destroy() # GUI 종료

    if not file_path:
        print("[!] 파일을 선택하지 않았습니다. 프로그램을 종료합니다.")
        return

    # --- 1. 읽은 파일 정보 출력 ---
    file_name = os.path.basename(file_path)
    file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
    print("-" * 40)
    print(f"1. 읽은 파일명: {file_name}")
    print(f"   파일 크기: {file_size_mb:.2f} MB")
    print("-" * 40)

    # 포맷 감지
    endian = detect_format(file_path)
    if not endian:
        print("[!] 오류: 동기화 워드를 찾을 수 없습니다. DAT 형식을 확인하세요.")
        return

    # --- 2. 파싱 진행 상황 출력 ---
    print("2. 파싱 진행 상황:")
    
    with open(file_path, 'rb') as f:
        raw_data = np.fromfile(f, dtype=endian) & 0x0FFF
    
    sync_indices = np.where(raw_data == 0x247)[0]
    total_frames = len(sync_indices)
    
    if total_frames == 0:
        print("[!] 분석 가능한 프레임이 없습니다.")
        return

    raw_simulation_data = []
    last_valid = None  # 직전 정상 데이터 저장

    # ========== STEP 1: 원시 데이터 파싱 ==========
    print("   [1/2] 원시 데이터 추출 중...")

    for i, start in enumerate(sync_indices):
        if start + 1024 > len(raw_data):
            continue

        frame = raw_data[start : start + 1024]

        # MOD 10470 / 07975 개조에 따른 워드 위치(Wpos) 적용
        # GPS2 MSB+LSB 24비트 고정밀 모드 (권장)
        lat = get_24bit_position(frame, 469, 470, 90.0)     # Latitude 2 MSB+LSB (GPS2)
        lon = get_24bit_position(frame, 472, 473, 180.0)    # Longitude 2 MSB+LSB (GPS2)
        alt = get_bnr_value(frame, 547, 64.0)               # Press Alt 1 gross (MOD 7975)
        spd = get_bnr_value(frame, 67, 0.5)                 # Computed Airspeed MSB (knots)
        p = get_bnr_value(frame, 42, 0.0878906)             # Pitch Attitude 1 (MOD 10470)
        r = get_bnr_value(frame, 34, 0.0878906)             # Roll Attitude 1 (MOD 10470)
        h = get_bnr_value(frame, 24, 0.0878906)             # Magnetic Heading 1 (MOD 10470)

        # 제어면 파라미터 (Control Surfaces) - Phase 2
        aileron = get_bnr_value(frame, 49, 0.7, sign=True)        # Aileron (±107°)
        elevator = get_bnr_value(frame, 6, 0.013, sign=True)      # Elevator (-1.75° to +5.25°)
        rudder = get_bnr_value(frame, 36, 0.059, sign=True)       # Rudder (±30°)
        flap_lh = get_bnr_value(frame, 203, 0.045, sign=False)    # Flaps LH (0° to +33°)
        flap_rh = get_bnr_value(frame, 15, 0.024, sign=True)      # Flaps RH (-49° to +49°)
        roll_trim = get_bnr_value(frame, 187, 0.0195, sign=True)  # Roll Trim (±4°)
        yaw_trim = get_bnr_value(frame, 123, 0.0163, sign=True)   # Yaw Trim (-19.7° to +13.7°)

        # Spoilers (discrete bits from Word 448)
        spoilers_raw = frame[447] if len(frame) > 447 else 0  # 0-indexed
        spoilers_left = (spoilers_raw >> 2) & 0x01   # bit 2: 0=extend, 1=retract
        spoilers_right = (spoilers_raw >> 3) & 0x01  # bit 3: 0=extend, 1=retract

        # 기본 범위 검증
        is_valid = (lat != 0 and lon != 0 and
                   -90 <= lat <= 90 and
                   -180 <= lon <= 180 and
                   alt > -100)

        row = {
            "t": i,
            "lat": lat,
            "lon": lon,
            "alt": alt,
            "spd": spd,
            "p": p,
            "r": r,
            "h": h,
            "aileron": aileron,
            "elevator": elevator,
            "rudder": rudder,
            "flap_lh": flap_lh,
            "flap_rh": flap_rh,
            "roll_trim": roll_trim,
            "yaw_trim": yaw_trim,
            "spoilers_l": spoilers_left,
            "spoilers_r": spoilers_right,
            "is_valid": is_valid
        }
        raw_simulation_data.append(row)

        if is_valid:
            last_valid = row.copy()

        # 진행률 출력
        if i % 100 == 0 or i == total_frames - 1:
            percent = (i + 1) / total_frames * 100
            sys.stdout.write(f"\r      ▶ [{i+1}/{total_frames}] {percent:6.2f}% 완료")
            sys.stdout.flush()

    print()

    # ========== STEP 2: Phase 0 데이터 전처리 ==========
    print("   [2/2] Phase 0 전처리 엔진 적용 중...")

    # 2-1: 물리적 타당성 검증 및 이상치 제거
    print("      - 속도/고도 한계치 검증...")
    outlier_count = 0
    physics_outlier_count = 0

    for i in range(len(raw_simulation_data)):
        current = raw_simulation_data[i]

        # 기본 유효성 체크
        if not current["is_valid"]:
            outlier_count += 1
            if last_valid:
                for key in ["lat", "lon", "alt", "p", "r", "h", "aileron", "elevator", "rudder"]:
                    current[key] = last_valid[key]
            continue

        # 물리적 타당성 체크 (Phase 0 신규)
        if not is_physically_possible(current, last_valid, delta_time=1.0):
            physics_outlier_count += 1
            if last_valid:
                for key in ["lat", "lon", "alt", "p", "r", "h"]:
                    current[key] = last_valid[key]
        else:
            last_valid = current.copy()

    print(f"      ✓ 기본 이상치: {outlier_count}개 제거")
    print(f"      ✓ 물리적 이상치: {physics_outlier_count}개 제거 (속도/고도 한계 초과)")

    # 2-2: 칼만 필터 적용 (GPS 위치)
    print("      - 칼만 필터 적용 (GPS 위치 스무딩)...")
    lat_filter = SimpleKalmanFilter(process_variance=1e-5, measurement_variance=1e-3,
                                     initial_value=raw_simulation_data[0]["lat"])
    lon_filter = SimpleKalmanFilter(process_variance=1e-5, measurement_variance=1e-3,
                                     initial_value=raw_simulation_data[0]["lon"])

    for data in raw_simulation_data:
        data["lat"] = lat_filter.update(data["lat"])
        data["lon"] = lon_filter.update(data["lon"])

    print("      ✓ 칼만 필터 완료 (위경도 스무딩)")

    # 2-3: 저주파 필터 적용 (고도)
    print("      - 저주파 필터 적용 (고도 점프 방지)...")
    altitude_list = [d["alt"] for d in raw_simulation_data]
    smoothed_altitude = apply_low_pass_filter(altitude_list, window_size=5)
    for i, data in enumerate(raw_simulation_data):
        data["alt"] = smoothed_altitude[i]

    print("      ✓ 저주파 필터 완료 (고도 스무딩)")

    # 2-4: 지수 평활법 적용 (자세 데이터)
    print("      - 지수 평활법 적용 (자세 노이즈 제거)...")
    for attitude_key in ["p", "r", "h"]:
        attitude_list = [d[attitude_key] for d in raw_simulation_data]
        smoothed_attitude = apply_exponential_smoothing(attitude_list, alpha=0.7)
        for i, data in enumerate(raw_simulation_data):
            data[attitude_key] = smoothed_attitude[i]

    print("      ✓ 지수 평활법 완료 (Pitch/Roll/Heading 스무딩)")

    # 최종 데이터 생성 (is_valid 플래그 제거)
    simulation_data = []
    for data in raw_simulation_data:
        cleaned_data = {k: v for k, v in data.items() if k != "is_valid"}
        simulation_data.append(cleaned_data)

    print("-" * 40)

    # Phase 0 전처리 통계
    print(f"3. Phase 0 데이터 품질 보고:")
    print(f"   - 총 프레임 수: {len(simulation_data)}개")
    print(f"   - 기본 이상치 제거: {outlier_count}개 (GPS 범위 초과)")
    print(f"   - 물리적 이상치 제거: {physics_outlier_count}개 (속도/고도 한계 초과)")
    print(f"   - 칼만 필터: GPS 위경도 스무딩 완료")
    print(f"   - 저주파 필터: 고도 점프 방지 완료 (window=5)")
    print(f"   - 지수 평활법: 자세 노이즈 제거 완료 (alpha=0.7)")
    print("-" * 40)

    # JSON 저장 (고정밀 모드)
    output_name = os.path.splitext(file_path)[0] + "_refined_sim.json"
    with open(output_name, 'w', encoding='utf-8') as f:
        json.dump(simulation_data, f, indent=2)

    print(f"[*] Phase 0 전처리가 완료된 고정밀 데이터가 저장되었습니다!")
    print(f"    파일명: {output_name}")
    print(f"    모드: MSB+LSB 24비트 결합 (GPS2)")
    print(f"    전처리: Phase 0 엔진 (Kalman + Low-pass + Exp-smoothing)")
    print(f"    이상치 처리: 물리적 한계치 검증 + 스무딩")

if __name__ == "__main__":
    main()