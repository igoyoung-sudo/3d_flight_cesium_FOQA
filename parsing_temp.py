import pandas as pd
import numpy as np
import struct
import xlrd

# --- 1. 파일 경로 설정 (사용자 환경에 맞게 수정) ---
DAT_FILE = "rawdata/REC00020.DAT"
SIL_FILE = "SIL_31-6010_frame_V4_issue00.xls"
OUTPUT_CSV = "HL5264_Flight_Data_REC00020.csv"

# HL5264에 적용된 MOD 리스트 (이전 분석 결과 기반)
APPLIED_MODS = ['6521', '6748', '6977', '7137', '7181', '7182', 
                '7204', '7205', '7586', '7736', '7783', '7975', 
                '10470', '7123', '7381', '7474']

def read_and_align_data(file_path):
    """
    MOD 10470 항공기의 특이 구조(Padding)를 고려하여 데이터를 로드하고 정렬합니다.
    """
    print("Reading binary file...")
    with open(file_path, 'rb') as f:
        data = f.read()
    
    # 16-bit Little Endian으로 읽기
    words = np.frombuffer(data, dtype='<u2') & 0x0FFF
    
    # 구조: [256 words Data] + [768 words Padding] = 1024 words Block
    total_words = len(words)
    num_blocks = total_words // 1024
    
    # 블록 단위로 reshape 후 앞쪽 256개만 추출
    blocks = words[:num_blocks*1024].reshape(num_blocks, 1024)
    valid_subframes = blocks[:, :256]
    
    # 1차원 스트림으로 병합
    continuous_stream = valid_subframes.flatten()
    
    # 1초(4개 서브프레임 = 1024워드) 단위로 Reshape (Logical Frame)
    num_seconds = len(continuous_stream) // 1024
    df_raw = pd.DataFrame(continuous_stream[:num_seconds*1024].reshape(num_seconds, 1024))
    
    print(f"Data Loaded: {num_seconds} seconds of flight data.")
    return df_raw

def load_parameter_def(sil_path, applied_mods):
    """
    SIL 파일에서 HL5264 구성(MOD)에 맞는 파라미터만 필터링합니다.
    """
    print("Loading Parameter Definitions...")
    # xlrd를 직접 사용하여 Excel 파일 읽기
    workbook = xlrd.open_workbook(sil_path)

    # 시트 찾기 ('DFDR Parameters Table V4' 또는 첫 번째 시트)
    sheet = None
    for sheet_name in workbook.sheet_names():
        if 'DFDR' in sheet_name or 'Parameters' in sheet_name:
            sheet = workbook.sheet_by_name(sheet_name)
            print(f"Using sheet: {sheet_name}")
            break

    if sheet is None:
        sheet = workbook.sheet_by_index(0)
        print(f"Using first sheet: {workbook.sheet_names()[0]}")

    # 헤더를 3번째 줄(인덱스 2)로 가정하고 데이터 읽기
    headers = [str(cell.value).strip() for cell in sheet.row(2)]

    # 중복된 컬럼명 처리 (EMBODIED, NOT EMBODIED가 여러 개 있음)
    # 필요한 컬럼만 선택: Col 15 (EMBODIED), Col 16 (NOT EMBODIED)
    # 컬럼명에 번호를 붙여 구분
    seen = {}
    unique_headers = []
    for h in headers:
        if h in seen:
            seen[h] += 1
            unique_headers.append(f"{h}_{seen[h]}")
        else:
            seen[h] = 0
            unique_headers.append(h)

    data = []
    for row_idx in range(3, sheet.nrows):
        row_data = [cell.value for cell in sheet.row(row_idx)]
        data.append(row_data)

    df_param = pd.DataFrame(data, columns=unique_headers)
    
    valid_params = []
    
    for idx, row in df_param.iterrows():
        # 필수 필드 확인
        if pd.isna(row['PARAMETERS NAME']) or pd.isna(row['Wpos']):
            continue

        # 빈 문자열 체크
        if str(row['Wpos']).strip() == '' or str(row['PARAMETERS NAME']).strip() == '':
            continue

        # MOD 조건 확인 (EMBODIED)
        embodied = str(row['EMBODIED']).split('.')[0] if pd.notna(row['EMBODIED']) else None
        not_embodied = str(row['NOT EMBODIED']).split('.')[0] if pd.notna(row['NOT EMBODIED']) else None
        
        # 1. EMBODIED 조건: 명시된 MOD가 적용되어야 함
        if embodied and embodied not in applied_mods:
            continue # 해당 MOD가 없으므로 이 파라미터는 사용 불가
            
        # 2. NOT EMBODIED 조건: 명시된 MOD가 없어야 함
        if not_embodied and not_embodied in applied_mods:
            continue # 해당 MOD가 있으므로 이 파라미터는 사용 불가 (구형 파라미터 등)
            
        valid_params.append(row)
        
    print(f"Parameters Filtered: {len(valid_params)} valid parameters found for this aircraft.")
    return pd.DataFrame(valid_params)

def parse_bits(raw_series, bit_start, bit_end, total_bits_in_word=12):
    """
    비트 위치 정보를 해석하여 값을 추출합니다.
    ATR SIL: 'Bits 1 to 8' -> 1이 LSB
    """
    # 1-based index -> 0-based index
    # Bit 1 (LSB) -> shift 0
    shift = bit_start - 1
    num_bits = bit_end - bit_start + 1
    mask = (1 << num_bits) - 1

    # Series의 값을 numpy array로 변환하여 비트 연산 수행
    values = raw_series.values if isinstance(raw_series, pd.Series) else raw_series
    return (values >> shift) & mask

def apply_sign(series, num_bits):
    """
    2's Complement 서명 처리
    """
    max_val = 1 << (num_bits - 1)
    mask = (1 << num_bits)
    # 값이 max_val 이상이면 음수로 변환
    return np.where(series >= max_val, series - mask, series)

def main():
    # 1. 데이터 로드
    df_raw = read_and_align_data(DAT_FILE)
    
    # 2. 파라미터 정의 로드
    df_params = load_parameter_def(SIL_FILE, APPLIED_MODS)
    
    # 3. 파싱 및 변환
    results = {}
    
    print("Parsing parameters... (This may take a moment)")
    
    # 인덱스 최적화를 위해 미리 컬럼 매핑
    # SIL의 'Wpos'는 1부터 시작, DataFrame 컬럼은 0부터 시작
    
    for _, row in df_params.iterrows():
        name = row['PARAMETERS NAME']

        # Wpos 값 검증
        try:
            wpos_val = str(row['Wpos']).strip()
            if wpos_val == '' or wpos_val == 'nan':
                continue
            word_pos = int(float(wpos_val)) - 1 # 0-based index
        except (ValueError, TypeError):
            continue

        if word_pos >= 1024 or word_pos < 0:
            continue # 유효하지 않은 워드 위치
            
        # 비트 정보 파싱 (예: "S/F 1 to 4; W 703; Bits 1 to 8")
        # 간단히 'Bits X to Y' 부분만 추출하거나, SIL에 별도 컬럼이 있다면 사용
        # 여기서는 'PCM POSITION ' 컬럼 문자열 파싱 대신, 만약 SIL 파일에 
        # 명시적인 비트 시작/끝 컬럼이 없다면 문자열 처리가 필요합니다.
        # *첨부된 SIL 파일 스니펫에는 'PCM POSITION'에 텍스트로 적혀있음*
        
        # 문자열에서 비트 범위 추출 로직
        pcm_str = str(row['PCM POSITION'])
        if 'Bits' in pcm_str:
            try:
                bit_part = pcm_str.split('Bits')[1].strip()
                start_s, end_s = bit_part.split(' to ')
                bit_start = int(start_s)
                bit_end = int(end_s.split(';')[0]) # 뒤에 세미콜론이 붙을 경우 대비
            except:
                # 파싱 실패 시 기본값 (전체 워드)
                bit_start, bit_end = 1, 12
        else:
            bit_start, bit_end = 1, 12
            
        # Raw 값 추출
        raw_values = parse_bits(df_raw[word_pos], bit_start, bit_end)
        
        # 부호 처리 (Sign)
        if str(row['Sign']).strip().upper() in ['YES', 'Y']:
            num_bits = bit_end - bit_start + 1
            raw_values = apply_sign(raw_values, num_bits)
            
        # 공학 단위 변환 (y = ax + b)
        # a1, b1 컬럼 사용
        try:
            a = float(row['a1']) if pd.notna(row['a1']) else 1.0
            b = float(row['b1']) if pd.notna(row['b1']) else 0.0
            eng_values = raw_values * a + b
        except:
            eng_values = raw_values # 변환 실패 시 Raw 유지
            
        results[name] = eng_values

    # 4. 결과 저장
    df_result = pd.DataFrame(results)
    
    # 시간 컬럼을 맨 앞으로 (존재한다면)
    time_cols = [c for c in df_result.columns if 'UTC' in c]
    other_cols = [c for c in df_result.columns if c not in time_cols]
    df_result = df_result[time_cols + other_cols]
    
    print(f"Saving to {OUTPUT_CSV}...")
    df_result.to_csv(OUTPUT_CSV, index=False)
    print("Done!")

if __name__ == "__main__":
    main()