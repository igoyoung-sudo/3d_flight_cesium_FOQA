"""
ATR 72-600 DFDR 프레임 정의 Excel 파일 읽기
"""
import pandas as pd
import sys

try:
    # Excel 파일 읽기
    excel_path = '/Users/youngchoi/Desktop/data/FOQA/ref_document/SIL_31-6010_frame_V4_issue00.xls'

    print("=== ATR 72-600 DFDR Frame 정의 파일 분석 ===")
    print(f"파일: {excel_path}\n")

    # 시트 이름 확인
    xls = pd.ExcelFile(excel_path)
    print(f"사용 가능한 시트: {xls.sheet_names}\n")

    # 첫 번째 시트 읽기
    df = pd.read_excel(excel_path, sheet_name=0)

    print(f"총 {len(df)}개 행, {len(df.columns)}개 열\n")
    print("컬럼 목록:")
    for i, col in enumerate(df.columns):
        print(f"  [{i}] {col}")

    print("\n" + "="*80)
    print("GPS 관련 파라미터 검색 중...\n")

    # GPS, Latitude, Longitude 관련 행 찾기
    keywords = ['LAT', 'LON', 'GPS', 'POSITION']

    for keyword in keywords:
        print(f"\n[{keyword}] 검색 결과:")
        # 모든 열에서 검색
        for col in df.columns:
            mask = df[col].astype(str).str.contains(keyword, case=False, na=False)
            if mask.any():
                matching_rows = df[mask]
                print(f"\n  컬럼 '{col}'에서 발견:")
                for idx, row in matching_rows.iterrows():
                    print(f"    행 {idx}: {row.to_dict()}")

    print("\n" + "="*80)
    print("Word 450, 469, 472 근처 데이터 확인...\n")

    # Word position 컬럼 찾기
    word_col = None
    for col in df.columns:
        if 'word' in str(col).lower() or 'wpos' in str(col).lower() or 'position' in str(col).lower():
            word_col = col
            break

    if word_col:
        print(f"Word 위치 컬럼: {word_col}\n")
        target_words = [405, 450, 451, 461, 462, 469, 470, 472, 473]

        for word_num in target_words:
            mask = df[word_col] == word_num
            if mask.any():
                row = df[mask].iloc[0]
                print(f"Word {word_num}:")
                print(f"  {row.to_dict()}\n")
    else:
        print("Word 위치 컬럼을 찾을 수 없습니다.")
        print("\n처음 20행 출력:")
        print(df.head(20))

except Exception as e:
    print(f"오류 발생: {e}")
    print(f"타입: {type(e)}")
    import traceback
    traceback.print_exc()

    print("\n\n대안: openpyxl 사용 시도...")
    try:
        df = pd.read_excel(excel_path, sheet_name=0, engine='openpyxl')
        print("openpyxl로 성공!")
        print(df.head(20))
    except Exception as e2:
        print(f"openpyxl도 실패: {e2}")
