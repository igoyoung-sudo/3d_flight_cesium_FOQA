import pandas as pd
import sys

print("=== SIL_31-6010 프레임 정의 분석 ===\n")

# 엑셀 파일 읽기
try:
    xls = pd.ExcelFile('ref_document/SIL_31-6010_frame_V4_issue00.xls')
    print(f"시트 목록: {xls.sheet_names}\n")

    # 각 시트 확인
    for sheet_name in xls.sheet_names:
        print(f"\n{'='*60}")
        print(f"시트: {sheet_name}")
        print('='*60)

        df = pd.read_excel(xls, sheet_name=sheet_name)
        print(f"행 수: {len(df)}, 열 수: {len(df.columns)}")
        print(f"\n컬럼명: {list(df.columns)}\n")

        # 처음 20행 출력
        print(df.head(20).to_string())

        # 위경도 관련 파라미터 검색
        print(f"\n\n--- 위경도 관련 파라미터 검색 ---")
        for col in df.columns:
            lat_rows = df[df[col].astype(str).str.contains('atitude', case=False, na=False)]
            lon_rows = df[df[col].astype(str).str.contains('ongitude', case=False, na=False)]

            if not lat_rows.empty:
                print(f"\n[Latitude 발견 in {col}]")
                print(lat_rows.to_string())

            if not lon_rows.empty:
                print(f"\n[Longitude 발견 in {col}]")
                print(lon_rows.to_string())

        print(f"\n\n--- 워드 450, 451, 461, 462 검색 ---")
        for col in df.columns:
            word_rows = df[df[col].astype(str).str.contains('450|451|461|462', case=False, na=False)]
            if not word_rows.empty:
                print(f"\n[워드 위치 발견 in {col}]")
                print(word_rows.to_string())

except Exception as e:
    print(f"오류: {e}")
    print("\n대체 방법으로 읽기 시도...")

    # xlrd를 사용한 로우레벨 읽기
    try:
        import xlrd
        workbook = xlrd.open_workbook('ref_document/SIL_31-6010_frame_V4_issue00.xls')

        print(f"\n시트 수: {workbook.nsheets}")
        print(f"시트 이름: {workbook.sheet_names()}")

        for sheet in workbook.sheets():
            print(f"\n\n{'='*60}")
            print(f"시트: {sheet.name}")
            print(f"행 수: {sheet.nrows}, 열 수: {sheet.ncols}")
            print('='*60)

            # 처음 30행 출력
            for row_idx in range(min(30, sheet.nrows)):
                row_values = []
                for col_idx in range(sheet.ncols):
                    cell = sheet.cell(row_idx, col_idx)
                    row_values.append(str(cell.value))
                print(f"행 {row_idx:3d}: {' | '.join(row_values)}")

            # 위경도 검색
            print(f"\n\n--- 위경도 관련 검색 ---")
            for row_idx in range(sheet.nrows):
                for col_idx in range(sheet.ncols):
                    cell_value = str(sheet.cell(row_idx, col_idx).value).lower()
                    if 'latitude' in cell_value or 'longitude' in cell_value:
                        print(f"행 {row_idx}, 열 {col_idx}: {sheet.cell(row_idx, col_idx).value}")
                        # 주변 데이터도 출력
                        if row_idx < sheet.nrows - 1:
                            row_vals = [str(sheet.cell(row_idx, c).value) for c in range(min(10, sheet.ncols))]
                            print(f"  → {' | '.join(row_vals)}")

    except ImportError:
        print("xlrd 라이브러리가 필요합니다: pip install xlrd")
    except Exception as e2:
        print(f"xlrd 오류: {e2}")
