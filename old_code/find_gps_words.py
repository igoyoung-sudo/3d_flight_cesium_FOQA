"""
GPS1, GPS2 Latitude/Longitude Word 위치 정확히 찾기
"""
import pandas as pd

excel_path = '/Users/youngchoi/Desktop/data/FOQA/ref_document/SIL_31-6010_frame_V4_issue00.xls'

df = pd.read_excel(excel_path, sheet_name=0)

print("=== GPS Latitude/Longitude Word 위치 확인 ===\n")

# 파라미터 이름과 Word 위치를 찾기 위한 컬럼 확인
param_col = df.columns[0]  # 첫 번째 컬럼: 파라미터 이름
word_col = df.columns[7]   # Word 위치 컬럼 (일반적으로 7번째)

# GPS 관련 파라미터만 필터링
gps_params = ['LATITUDE', 'LONGITUDE']

for keyword in gps_params:
    print(f"\n{'='*80}")
    print(f"{keyword} 파라미터:")
    print(f"{'='*80}\n")

    mask = df[param_col].astype(str).str.contains(keyword, case=False, na=False)
    matching = df[mask]

    for idx, row in matching.iterrows():
        param_name = row[param_col]
        source = row[df.columns[1]]  # 소스 컬럼
        word_pos = row[word_col]
        bits = row[df.columns[8]]  # Bits
        scale_info = row[df.columns[13]]  # Resolution

        # GPS1, GPS2만 출력
        if 'GPS' in str(source):
            print(f"파라미터: {param_name}")
            print(f"  소스: {source}")
            print(f"  Word: {word_pos}")
            print(f"  Bits: {bits}")
            print(f"  Resolution: {scale_info}")
            print()

print("\n" + "="*80)
print("요약")
print("="*80)

# 요약 테이블 생성
summary_data = []

for keyword in ['LAT', 'LON']:
    mask = df[param_col].astype(str).str.contains(keyword, case=False, na=False)
    matching = df[mask]

    for idx, row in matching.iterrows():
        param_name = str(row[param_col])
        source = str(row[df.columns[1]])

        if 'GPS' in source and (keyword in param_name.upper()):
            word_pos = row[word_col]
            bits = row[df.columns[8]]
            scale = row[df.columns[13]]

            summary_data.append({
                'Parameter': param_name,
                'Source': source,
                'Word': word_pos,
                'Bits': bits,
                'Scale': scale
            })

summary_df = pd.DataFrame(summary_data)
print(summary_df.to_string(index=False))

print("\n" + "="*80)
print("파싱에 사용할 Word 위치 (GPS2 기준):")
print("="*80)

for _, row in summary_df.iterrows():
    if 'GPS2' in row['Source'] and 'MSB' in row['Parameter']:
        print(f"{row['Parameter']}: Word {int(row['Word'])}")
    if 'GPS2' in row['Source'] and 'LSB' in row['Parameter']:
        print(f"{row['Parameter']}: Word {int(row['Word'])}")
