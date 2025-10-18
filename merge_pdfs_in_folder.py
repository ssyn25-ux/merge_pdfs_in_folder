# file: merge_pdfs_in_folder.py
# 目的:
#   - 実行ファイル(.exe)と同じフォルダにある .pdf を自然順で結合して1つのPDFを作成
#   - 出力: merged_YYYYMMDD_HHMMSS[_NN].pdf（同秒実行でも追番でユニーク化）
#   - ログ: merge_log_YYYYMMDD_HHMMSS.txt（毎回新規ファイル）
#   - UI: WindowsのMessageBox（--noconsoleでも通知）

import os
import sys
import re
import datetime
import traceback
from pathlib import Path
from typing import List

try:
    from pypdf import PdfMerger, PdfReader
except Exception:
    try:
        from PyPDF2 import PdfMerger, PdfReader  # fallback
    except Exception as e:
        raise RuntimeError("pypdf (または PyPDF2) が見つかりません。ビルド環境にインストールしてください。") from e

def msgbox(text: str, title: str = "PDF Merge Tool"):
    """Windowsのメッセージボックス"""
    try:
        import ctypes
        MB_OK = 0x00000000
        ctypes.windll.user32.MessageBoxW(0, str(text), str(title), MB_OK)
    except Exception:
        print(f"[{title}] {text}")

def get_base_dir() -> Path:
    """exeの場合はexeの親、.py実行の場合はこのファイルの親"""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent

def natural_key(s: str):
    """'file2.pdf' と 'file10.pdf' を人間感覚で並べるキー"""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', s)]

def find_target_pdfs(folder: Path) -> List[Path]:
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"]
    # 生成物や一時ファイルを除外
    files = [p for p in files if not p.name.lower().startswith("merged_")]
    files = [p for p in files if not p.name.startswith("~")]
    files.sort(key=lambda p: natural_key(p.name))
    return files

def unique_output_path(base: Path, ts: str) -> Path:
    """同一秒でも上書きしないよう _01, _02… を付けてユニーク化"""
    candidate = base / f"merged_{ts}.pdf"
    if not candidate.exists():
        return candidate
    i = 1
    while True:
        c = base / f"merged_{ts}_{i:02d}.pdf"
        if not c.exists():
            return c
        i += 1

def merge_pdfs(pdfs: List[Path], out_path: Path) -> List[str]:
    logs: List[str] = []
    merger = PdfMerger(strict=False)
    total_pages = 0
    added_any = False

    for pdf in pdfs:
        try:
            with open(pdf, "rb") as f:
                reader = PdfReader(f)
                if getattr(reader, "is_encrypted", False):
                    try:
                        reader.decrypt("")  # 空パスワード解除
                    except Exception:
                        logs.append(f"SKIP(復号不可): {pdf.name}")
                        continue
                merger.append(reader)
                try:
                    pg = len(reader.pages)
                except Exception:
                    pg = -1
                total_pages += max(pg, 0)
                added_any = True
                logs.append(f"ADD: {pdf.name} ({'N/A' if pg < 0 else str(pg)+'頁'})")
        except Exception as e:
            logs.append(f"SKIP(読込失敗): {pdf.name} -> {e}")

    if not added_any or total_pages == 0:
        raise RuntimeError("結合可能な PDF がありませんでした。")

    with out_path.open("wb") as fw:
        merger.write(fw)
    merger.close()
    logs.append(f"OK: 出力 {out_path.name}（合計 {total_pages} 頁）")
    return logs

def main():
    base = get_base_dir()
    os.chdir(base)

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_pdf = unique_output_path(base, ts)
    log_file = base / f"merge_log_{ts}.txt"

    try:
        pdfs = find_target_pdfs(base)
        if len(pdfs) == 0:
            msgbox("同じフォルダに .pdf が見つかりません。", "PDF Merge Tool")
            return

        logs = merge_pdfs(pdfs, out_pdf)

        # ログ保存（毎回新規）
        try:
            log_file.write_text("\n".join(logs), encoding="utf-8")
        except Exception:
            pass

        msgbox(f"結合が完了しました。\n\n出力: {out_pdf.name}\n詳細ログ: {log_file.name}", "PDF Merge Tool")
    except Exception as e:
        try:
            tb = traceback.format_exc()
            log_file.write_text(tb, encoding="utf-8")
        except Exception:
            pass
        msgbox(f"エラーが発生しました。\n{e}\n\n詳細は {log_file.name} をご確認ください。", "PDF Merge Tool")

if __name__ == "__main__":
    main()
