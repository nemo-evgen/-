# -*- coding: utf-8 -*-
"""Сборка Markdown-версии отчёта (совпадает по составу с DOCX/PDF)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import content  # noqa: E402

HEADER = """# Отчёт по лабораторной работе № 2

**Курс:** «Защита операционных систем»
**Тема:** Управление доступом к объектам: ACL, привилегии, Mandatory Integrity Control

> **Выполнил:** ______________________  **Группа:** ____________  **Проверил:** ______________________
>
> Свидетельства выполнения (скриншоты) вставляются в протокол (раздел 4) по чек-листу
> [screenshots/CHECKLIST.md](../screenshots/CHECKLIST.md). На каждом снимке должно присутствовать окно
> консоли Windows с результатом команды `date /T & time /T`, выполненной в папке пользователя.

## Содержание

1. [Общие сведения](#1-общие-сведения)
2. [Описание выполненных настроек](#2-описание-выполненных-настроек)
3. [Описание проверок](#3-описание-проверок)
4. [Результат выполнения проверок (протокол)](#4-результат-выполнения-проверок-протокол)
5. [Ответы на вопросы задания](#5-ответы-на-вопросы-задания-и-обоснование-результатов)
6. [Возникшие проблемы](#6-возникшие-проблемы-и-способы-их-решения)
7. [Выводы](#7-выводы)
8. [Приложение А](#приложение-а-чек-лист-съёмки-свидетельств)

"""


def md_table(spec, number):
    out = []
    if spec.get("caption"):
        out.append(f"**Таблица {number} — {spec['caption']}**\n")
    header = spec["header"]
    out.append("| " + " | ".join(str(h) for h in header) + " |")
    out.append("|" + "|".join(["---"] * len(header)) + "|")
    for row in spec["rows"]:
        cells = []
        for value in row:
            if isinstance(value, tuple) and value and value[0] == "placeholder":
                code = value[1]
                cells.append(f"[ скриншот {code} ](../screenshots/{code}.png)")
            else:
                cells.append(str(value).replace("\n", "<br>").replace("|", "\\|"))
        out.append("| " + " | ".join(cells) + " |")
    out.append("")
    return "\n".join(out)


def build(out_path):
    lines = [HEADER]
    table_no = 0
    for block in content.build():
        kind = block[0]
        if kind == "h1":
            lines.append(f"\n## {block[1]}\n")
        elif kind == "h2":
            lines.append(f"\n### {block[1]}\n")
        elif kind == "p":
            lines.append(block[1] + "\n")
        elif kind == "note":
            lines.append(f"> {block[1]}\n")
        elif kind == "pn":
            for i, item in enumerate(block[1], start=1):
                lines.append(f"{i}. {item}")
            lines.append("")
        elif kind == "bul":
            for item in block[1]:
                lines.append(f"- {item}")
            lines.append("")
        elif kind == "code":
            lines.append("```bat\n" + block[1] + "\n```\n")
        elif kind == "table":
            table_no += 1
            lines.append(md_table(block[1], table_no))
    text = "\n".join(lines)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return out_path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "REPORT.md"
    print(build(out))
