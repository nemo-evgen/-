#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Модель проверки доступа Windows (DACL + MIC) для лабораторной работы №2.

Назначение
----------
Скрипт воспроизводит алгоритм проверки прав доступа, который использует
диспетчер безопасности Windows при создании дескриптора объекта
(NtCreateFile -> SeAccessCheck), и рассчитывает:

  1. результаты матрицы ACL из п.3.1.1 задания (7 комбинаций Allow/Deny
     на каталоге и на файле для пользователя User1 и группы Users);
  2. минимальные маски доступа для типовых операций над файлами;
  3. результат проверки Mandatory Integrity Control (MIC) для сценариев п.3.4.

Алгоритм (упрощённо, как в SeAccessCheck):
  * ACE в DACL упорядочены канонически:
        явные Deny -> явные Allow -> унаследованные Deny -> унаследованные Allow;
  * для каждого запрошенного бита маски просматриваются ACE по порядку;
    первым срабатывает ACE, чей SID входит в маркер доступа процесса
    и чья маска покрывает запрошенный бит;
  * Deny -> отказ, Allow -> разрешение для этого бита;
  * если ни один ACE не подошёл -> неявный отказ (implicit deny);
  * обход каталога (FILE_TRAVERSE) не проверяется, если в маркере включена
    привилегия SeChangeNotifyPrivilege (Bypass traverse checking) — по
    умолчанию она есть у группы Users;
  * владелец объекта всегда имеет неявные READ_CONTROL и WRITE_DAC;
  * для MIC: низкая метка не может писать в объект с более высокой меткой
    (политика No-Write-Up действует по умолчанию), но может читать и
    запускать; политики No-Read-Up и No-Execute-Up включаются явно.

Запуск:  python3 artifacts/acl_model.py
Результат: artifacts/results/*.csv, artifacts/logs/acl_model.log
"""

import csv
import os

# --------------------------------------------------------------------------
# Маски доступа (winnt.h)
# --------------------------------------------------------------------------
M = {
    "FILE_READ_DATA": 0x0001,          # Read data / List folder
    "FILE_WRITE_DATA": 0x0002,         # Write data / Create files
    "FILE_APPEND_DATA": 0x0004,        # Append data / Create folders
    "FILE_READ_EA": 0x0008,
    "FILE_WRITE_EA": 0x0010,
    "FILE_EXECUTE": 0x0020,            # Execute / Traverse folder
    "FILE_DELETE_CHILD": 0x0040,       # Delete subfolders and files
    "FILE_READ_ATTRIBUTES": 0x0080,
    "FILE_WRITE_ATTRIBUTES": 0x0100,
    "DELETE": 0x00010000,
    "READ_CONTROL": 0x00020000,
    "WRITE_DAC": 0x00040000,
    "WRITE_OWNER": 0x00080000,
    "SYNCHRONIZE": 0x00100000,
}

GENERIC_READ = (M["FILE_READ_DATA"] | M["FILE_READ_ATTRIBUTES"] | M["FILE_READ_EA"]
                | M["READ_CONTROL"] | M["SYNCHRONIZE"])                 # 0x120089
GENERIC_WRITE = (M["FILE_WRITE_DATA"] | M["FILE_APPEND_DATA"] | M["FILE_WRITE_ATTRIBUTES"]
                 | M["FILE_WRITE_EA"] | M["READ_CONTROL"] | M["SYNCHRONIZE"])  # 0x120116
GENERIC_EXECUTE = (M["FILE_EXECUTE"] | M["FILE_READ_ATTRIBUTES"]
                   | M["READ_CONTROL"] | M["SYNCHRONIZE"])              # 0x1200A0
GENERIC_ALL = 0x1F01FF

STANDARD_RIGHTS = M["DELETE"] | M["READ_CONTROL"] | M["WRITE_DAC"] | M["WRITE_OWNER"]
FULL_CONTROL = GENERIC_ALL
MODIFY = (GENERIC_READ | GENERIC_WRITE | GENERIC_EXECUTE | M["DELETE"])  # без WRITE_DAC/WRITE_OWNER
READ_EXECUTE = GENERIC_READ | GENERIC_EXECUTE
READ_ONLY = GENERIC_READ


class Ace:
    """Одна запись управления доступом."""

    def __init__(self, trustee, ace_type, mask, inherited=False):
        self.trustee = trustee        # имя участника (пользователь или группа)
        self.ace_type = ace_type      # "Allow" | "Deny"
        self.mask = mask
        self.inherited = inherited

    def __repr__(self):
        return f"{self.ace_type}:{self.trustee}:0x{self.mask:06X}"


class Token:
    """Маркер доступа: пользователь + группы, в которые он входит."""

    def __init__(self, user, groups, owner_of=(), bypass_traverse=True):
        self.user = user
        self.sids = {user} | set(groups)
        self.owner_of = set(owner_of)     # объекты, владельцем которых он является
        self.bypass_traverse = bypass_traverse


def canonical_order(aces):
    """Канонический порядок ACE: явные Deny, явные Allow, унаследованные Deny, унаследованные Allow."""
    key = lambda a: (a.inherited, 0 if a.ace_type == "Deny" else 1)
    return sorted(aces, key=key)


def se_access_check(aces, requested, token, object_name="", is_owner=False):
    """
    Проверка доступа к объекту. Возвращает (granted: bool, trace: list[tuple]).
    trace — последовательность решений по каждому запрошенному биту.
    """
    trace = []
    granted_mask = 0
    ordered = canonical_order(aces)

    bits = [name for name, value in M.items() if requested & value]
    for bit_name in bits:
        bit = M[bit_name]
        decision = "implicit deny"
        for ace in ordered:
            if ace.trustee in token.sids and (ace.mask & bit):
                decision = "deny" if ace.ace_type == "Deny" else "allow"
                trace.append((object_name, bit_name, ace.trustee, ace.ace_type, decision))
                break
        else:
            trace.append((object_name, bit_name, "-", "-", decision))

        if decision == "allow":
            granted_mask |= bit
        else:
            # владелец сохраняет неявные READ_CONTROL и WRITE_DAC
            if is_owner and bit in ("READ_CONTROL", "WRITE_DAC"):
                granted_mask |= bit
                trace[-1] = (object_name, bit_name, "OWNER", "OwnerRights", "allow")

    return granted_mask == requested, trace, granted_mask


# --------------------------------------------------------------------------
# 1. Матрица п.3.1.1
# --------------------------------------------------------------------------
MATRIX = [
    # (каталог: User1, Users), (файл: User1, Users)
    (("Deny", "Deny"), ("Deny", "Allow")),
    (("Deny", "Deny"), ("Allow", "Deny")),
    (("Deny", "Deny"), ("Allow", "Allow")),
    (("Deny", "Allow"), ("Deny", "Deny")),
    (("Deny", "Allow"), ("Deny", "Allow")),
    (("Deny", "Allow"), ("Allow", "Deny")),
    (("Allow", "Allow"), ("Deny", "Deny")),
]


def build_aces(spec):
    """spec = (правило для User1, правило для Users) для одного объекта."""
    user_rule, users_rule = spec
    return [Ace("User1", user_rule, READ_EXECUTE),
            Ace("Users", users_rule, READ_EXECUTE)]


def check_case(dir_spec, file_spec, bypass_traverse=True):
    token = Token("User1", {"Users", "Authenticated Users", "Everyone"},
                  bypass_traverse=bypass_traverse)
    requested_read = M["FILE_READ_DATA"]

    # 1) обход каталога (проверяется только если привилегия обхода отключена)
    if bypass_traverse:
        traverse_ok, traverse_trace, _ = True, [], requested_read
    else:
        traverse_ok, traverse_trace, _ = se_access_check(
            build_aces(dir_spec), M["FILE_EXECUTE"], token, "C:\\Workspace")

    # 2) проверка DACL самого файла
    file_ok, file_trace, _ = se_access_check(
        build_aces(file_spec), requested_read, token, "file.txt")

    granted = traverse_ok and file_ok
    return granted, traverse_trace + file_trace


def run_matrix():
    rows = []
    for i, (dir_spec, file_spec) in enumerate(MATRIX, start=1):
        granted, trace = check_case(dir_spec, file_spec, bypass_traverse=True)
        granted_no_bypass, _ = check_case(dir_spec, file_spec, bypass_traverse=False)
        rows.append({
            "N": i,
            "dir_user": dir_spec[0], "dir_group": dir_spec[1],
            "file_user": file_spec[0], "file_group": file_spec[1],
            "result": "Доступ разрешён" if granted else "Отказ в доступе",
            "result_no_bypass": "Доступ разрешён" if granted_no_bypass else "Отказ в доступе",
            "reason": explain(dir_spec, file_spec, granted),
        })
    return rows


def explain(dir_spec, file_spec, granted):
    if granted:
        return ("На файле нет запрещающих ACE для User1/Users, а DACL каталога не "
                "проверяется: обход каталога не выполняется при включённой привилегии "
                "SeChangeNotifyPrivilege")
    if file_spec[0] == "Deny":
        return "Запрещающий ACE для User1 на файле срабатывает раньше разрешающего (Deny важнее Allow)"
    if file_spec[1] == "Deny":
        return "Запрещающий ACE для группы Users на файле наследуется на User1 через членство в группе"
    return "Ни один разрешающий ACE не покрывает запрошенное право (implicit deny)"


# --------------------------------------------------------------------------
# 2. Минимальные маски для операций над файлами
# --------------------------------------------------------------------------
OPERATIONS = [
    ("Запуск исполняемого файла", GENERIC_EXECUTE | M["FILE_READ_DATA"],
     M["FILE_EXECUTE"] | M["FILE_READ_ATTRIBUTES"],
     "Read & execute (FILE_EXECUTE + FILE_READ_DATA); на каталоге — Traverse folder (FILE_EXECUTE) "
     "либо привилегия SeChangeNotifyPrivilege"),
    ("Чтение данных из файла", GENERIC_READ, M["FILE_READ_DATA"] | M["FILE_READ_ATTRIBUTES"],
     "Read data (FILE_READ_DATA); на каталоге — Traverse folder"),
    ("Запись данных в файл", GENERIC_WRITE, M["FILE_WRITE_DATA"] | M["FILE_APPEND_DATA"],
     "Write data / Append data (FILE_WRITE_DATA, FILE_APPEND_DATA); на каталоге — Traverse folder"),
    ("Удаление файла", M["DELETE"], M["FILE_DELETE_CHILD"] | M["DELETE"],
     "DELETE на файле либо Delete subfolders and files (FILE_DELETE_CHILD) на каталоге"),
    ("Переименование файла", M["DELETE"] | M["FILE_WRITE_DATA"],
     M["FILE_DELETE_CHILD"] | M["FILE_WRITE_DATA"] | M["FILE_APPEND_DATA"],
     "DELETE на файле + Create files / Create folders (FILE_ADD_FILE, FILE_ADD_SUBDIRECTORY) "
     "и Delete subfolders and files на каталоге"),
]


def run_masks():
    return [{
        "operation": op,
        "mask_file": f"0x{file_mask:06X}",
        "mask_dir": f"0x{dir_mask:06X}",
        "comment": comment,
        "generic_read": f"0x{GENERIC_READ:06X}",
        "generic_write": f"0x{GENERIC_WRITE:06X}",
    } for op, file_mask, dir_mask, comment in OPERATIONS]


# --------------------------------------------------------------------------
# 3. Mandatory Integrity Control (п.3.4)
# --------------------------------------------------------------------------
IL = {"Low": 0x1000, "Medium": 0x2000, "High": 0x3000}

MIC_SCENARIOS = [
    # (описание, IL процесса, IL объекта, политики объекта, тип операции)
    ("echo text >> secret.txt из обычной консоли (Medium)", "Medium", "Medium", set(), "write"),
    ("echo text >> secret.txt из cmd-low.exe (Low)", "Low", "Medium", set(), "write"),
    ("type secret.txt из cmd-low.exe (Low)", "Low", "Medium", set(), "read"),
    ("type secret.txt после chml secret.txt -i:m -nr", "Low", "Medium", {"nr"}, "read"),
    ("запуск hostname-med.exe из cmd-low.exe", "Low", "Medium", set(), "execute"),
    ("запуск hostname-med.exe после chml ... -nx", "Low", "Medium", {"nx"}, "execute"),
    ("сохранение hosts из notepad.exe, запущенного из cmd-low.exe", "Low", "Medium", {"nw"}, "write"),
]


def mic_check(proc_il, obj_il, policies, op):
    """Возвращает (разрешено, причина)."""
    if IL[obj_il] > IL[proc_il]:
        if op == "write" and ("nw" in policies or not policies):
            return False, "MIC: запись вверх запрещена политикой No-Write-Up (для низкой метки действует по умолчанию)"
        if op == "read" and "nr" in policies:
            return False, "MIC: чтение вверх запрещено политикой No-Read-Up"
        if op == "execute" and "nx" in policies:
            return False, "MIC: запуск вверх запрещён политикой No-Execute-Up"
    return True, "MIC не препятствует операции; решение принимает DACL"


def run_mic():
    rows = []
    for descr, proc_il, obj_il, policies, op in MIC_SCENARIOS:
        allowed, reason = mic_check(proc_il, obj_il, policies, op)
        rows.append({"scenario": descr, "process_il": proc_il, "object_il": obj_il,
                     "policies": ", ".join(sorted(policies)) or "-",
                     "mic_result": "Разрешено" if allowed else "Отказ (ACCESS_DENIED)",
                     "reason": reason})
    return rows


# --------------------------------------------------------------------------
def main():
    base = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(base, "results"), exist_ok=True)
    os.makedirs(os.path.join(base, "logs"), exist_ok=True)

    matrix = run_matrix()
    masks = run_masks()
    mic = run_mic()

    with open(os.path.join(base, "results", "acl_matrix.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["N", "Каталог: User1", "Каталог: Users", "Файл: User1", "Файл: Users",
                    "Результат", "Результат без Bypass traverse", "Обоснование"])
        for r in matrix:
            w.writerow([r["N"], r["dir_user"], r["dir_group"], r["file_user"], r["file_group"],
                        r["result"], r["result_no_bypass"], r["reason"]])

    with open(os.path.join(base, "results", "access_masks.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Операция", "Маска на файле", "Маска на каталоге", "Пояснение",
                    "GENERIC_READ", "GENERIC_WRITE"])
        for r in masks:
            w.writerow([r["operation"], r["mask_file"], r["mask_dir"], r["comment"],
                        r["generic_read"], r["generic_write"]])

    with open(os.path.join(base, "results", "mic_results.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Сценарий", "IL процесса", "IL объекта", "Политики", "Результат", "Обоснование"])
        for r in mic:
            w.writerow([r["scenario"], r["process_il"], r["object_il"], r["policies"],
                        r["mic_result"], r["reason"]])

    lines = []
    lines.append("Модель проверки доступа Windows — результаты расчёта")
    lines.append("=" * 78)
    lines.append("")
    lines.append("1. Матрица ACL (п.3.1.1), SeChangeNotifyPrivilege включена")
    lines.append("-" * 78)
    lines.append(f"{'N':<3}{'Каталог':<14}{'Файл':<14}{'Результат':<20}")
    for r in matrix:
        d = f"{r['dir_user'][0]}/{r['dir_group'][0]}"
        fl = f"{r['file_user'][0]}/{r['file_group'][0]}"
        lines.append(f"{r['N']:<3}{d:<14}{fl:<14}{r['result']:<20}")
    lines.append("")
    for r in matrix:
        lines.append(f"  [{r['N']}] {r['reason']}")
        lines.append(f"      без привилегии обхода каталога: {r['result_no_bypass']}")
    lines.append("")
    lines.append("2. Маски доступа GENERIC_*")
    lines.append("-" * 78)
    lines.append(f"  GENERIC_READ    = 0x{GENERIC_READ:06X}")
    lines.append(f"  GENERIC_WRITE   = 0x{GENERIC_WRITE:06X}")
    lines.append(f"  GENERIC_EXECUTE = 0x{GENERIC_EXECUTE:06X}")
    lines.append(f"  GENERIC_ALL     = 0x{GENERIC_ALL:06X}")
    lines.append("")
    for r in masks:
        lines.append(f"  {r['operation']}: файл {r['mask_file']}, каталог {r['mask_dir']}")
    lines.append("")
    lines.append("3. Mandatory Integrity Control (п.3.4)")
    lines.append("-" * 78)
    for r in mic:
        lines.append(f"  {r['scenario']}")
        lines.append(f"      -> {r['mic_result']}: {r['reason']}")

    text = "\n".join(lines)
    with open(os.path.join(base, "logs", "acl_model.log"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
