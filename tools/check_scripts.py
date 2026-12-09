#!/usr/bin/env python3
"""Проверка кодировок скриптов ЛР2.

Правила (иначе PowerShell 5.1 / cmd.exe ломаются):

  * .ps1  — UTF-8 с РОВНО ОДНИМ BOM в начале файла.
            Два и более BOM дают ошибку разбора:
                Unexpected attribute 'CmdletBinding'.
  * .cmd  — без BOM и только ASCII (иначе cmd.exe теряет позицию чтения).

Запуск:  python3 tools/check_scripts.py [каталог]
"""
import glob
import os
import sys


def bom_count(data: bytes) -> int:
    n = 0
    while data[n * 3:n * 3 + 3] == b'\xef\xbb\xbf':
        n += 1
    return n


def check_ps1(path: str) -> bool:
    data = open(path, 'rb').read()
    ok = True
    n = bom_count(data)
    if n != 1:
        print(f'  {path}: BOM {n} (должен быть ровно 1)')
        ok = False
    body = data[n * 3:]
    try:
        text = body.decode('utf-8')
    except UnicodeDecodeError as exc:
        print(f'  {path}: не UTF-8 ({exc})')
        return False
    if '\ufeff' in text:
        print(f'  {path}: внутри файла найден символ U+FEFF')
        ok = False
    if text.count('<#') != text.count('#>'):
        print(f'  {path}: непарные <# ... #>')
        ok = False
    return ok


def check_cmd(path: str) -> bool:
    data = open(path, 'rb').read()
    ok = True
    if data.startswith(b'\xef\xbb\xbf'):
        print(f'  {path}: BOM в .cmd (запуск cmd.exe сломается)')
        ok = False
    bad = [i for i, b in enumerate(data) if b > 127]
    if bad:
        print(f'  {path}: {len(bad)} не-ASCII байт (первый на позиции {bad[0]})')
        ok = False
    return ok


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'scripts')
    root = os.path.abspath(root)
    files = sorted(glob.glob(os.path.join(root, '*.ps1'))) + sorted(glob.glob(os.path.join(root, '*.cmd')))
    if not files:
        print(f'нет файлов в {root}')
        return 1
    failed = 0
    for path in files:
        rel = os.path.relpath(path)
        if path.endswith('.ps1'):
            ok = check_ps1(path)
        else:
            ok = check_cmd(path)
        print(('  OK   ' if ok else '  FAIL ') + rel)
        if not ok:
            failed += 1
    print(f'\nвсего файлов: {len(files)}, с ошибками: {failed}')
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
