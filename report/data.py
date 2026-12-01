# -*- coding: utf-8 -*-
"""Данные отчёта: стенд, настройки, проверки, матрицы."""

# ---------------------------------------------------------------- стенд
STAND = [
    ["Гипервизор", "VMware Workstation 17 Pro (соответствует п.2 задания)"],
    ["Виртуальная машина", "Win10 x64, Windows 10 Pro 22H2, 4 vCPU / 4 ГБ ОЗУ / 60 ГБ HDD"],
    ["Учётные записи", "admin — локальный администратор; User1 — стандартный пользователь, член группы Users"],
    ["Утилиты", r"C:\Utils\sysinternals (procmon), C:\Utils\MIC\chml.exe, встроенные icacls, whoami, net, secpol.msc"],
    ["Место хранения объектов", r"диск C:, каталоги C:\Workspace и C:\MIC"],
]

USERS = [
    ["IvanovI", "Иван Иванов", "P@ssw0rd", "Отключено", "Full-time employee"],
    ["PetrovP", "Петр Петров", "P@ssw0rd", "Отключено", "Temporary contract"],
    ["SidorovS", "Сидоров Степан", "P@ssw0rd", "Отключено", "Trainees"],
]

# ---------------------------------------------------------------- 1. настройки
# ВМ | Где выполняется | Способ | Данные
SETTINGS = [
    ["Win10",
     "Реестр Windows (политика UAC)",
     r"regedit → HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System → параметр EnableLUA = 0 → перезагрузка ВМ. Контроль: control → System and Security → Security and Maintenance → группа Security",
     r"EnableLUA (REG_DWORD) = 0"],

    ["Win10",
     "Локальные пользователи (MMC «Local Users and Groups»)",
     "Computer Management → Local Users and Groups → Users → New User; флаг «User must change password at next logon» снят",
     "Таблица 2 (IvanovI, PetrovP, SidorovS, пароль P@ssw0rd)"],

    ["Win10",
     "Локальные группы",
     "Computer Management → Local Users and Groups → Groups → New Group → Add (выбор участника)",
     "Full-time employee ← IvanovI; Temporary contract ← PetrovP; Trainees ← SidorovS"],

    ["Win10",
     "Файловая система (Проводник)",
     r"Созданы каталог C:\Workspace, подкаталоги Temp, Lib, Projects и файл file.txt",
     r"C:\Workspace\file.txt — три строки произвольного текста"],

    ["Win10",
     "NTFS ACL каталога C:\\Workspace",
     r"Свойства → Security → Advanced → Disable inheritance → «Remove all inherited permissions from this object»",
     "DACL каталога очищен (наследование от C:\\ отключено)"],

    ["Win10",
     "NTFS ACL каталога и файла (матрица п.3.1.1)",
     r"Advanced → Add: на C:\Workspace и на C:\Workspace\file.txt для User1 и для Users назначается право Read типом Allow или Deny согласно матрице из п.5.2 — по одной строке за проход",
     "Матрица из 7 строк (см. таблицу 8)"],

    ["Win10",
     "NTFS ACL файла file.txt",
     r"Свойства file.txt → Security → Edit → User1 → Full control (исходное состояние для п.3.1.2)",
     r"User1: Full control на file.txt"],

    ["Win10",
     "NTFS ACL файла file.txt",
     r"Свойства file.txt → Security → Edit → User1 → Read (для п.3.1.3); в ходе п.3.1.2 — User1 → Deny Full control на этапе, когда дескриптор уже открыт",
     r"User1: Read (0x120089) → User1: Deny Full control"],

    ["Win10",
     "NTFS ACL каталога Temp",
     r"Advanced → Add: «Full-time employee» и «Temporary contract» — тип Allow, область «This folder only»: Create folders / append data, Traverse folder / execute file, Read attributes, Read extended attributes, Read permissions, Synchronize; «CREATOR OWNER» — Allow, область «Subfolders and files only»: Full control. Эквивалент в командной строке приведён в блоке ниже",
     r'icacls C:\Workspace\Temp /inheritance:r' + "\n"
     r'icacls C:\Workspace\Temp /grant "Full-time employee:(RD,AD,X,REA,RA)"' + "\n"
     r'icacls C:\Workspace\Temp /grant "Temporary contract:(RD,AD,X,REA,RA)"' + "\n"
     r'icacls C:\Workspace\Temp /grant "CREATOR OWNER:(OI)(CI)(IO)(F)"'],

    ["Win10",
     "NTFS ACL каталога Projects",
     r"Advanced → Add: «Full-time employee» — This folder only: Create folders / append data + Traverse + Read; «Full-time employee» — Subfolders and files only: Modify (без Change permissions и Take ownership); «Temporary contract» — Subfolders and files only: Read & execute; «Trainees» — Deny Full control (This folder, subfolders and files)",
     r'icacls C:\Workspace\Projects /inheritance:r' + "\n"
     r'icacls C:\Workspace\Projects /grant "Full-time employee:(RD,AD,X,REA,RA)"' + "\n"
     r'icacls C:\Workspace\Projects /grant "Full-time employee:(OI)(CI)(M)"' + "\n"
     r'icacls C:\Workspace\Projects /grant "Temporary contract:(OI)(CI)(RX)"' + "\n"
     r'icacls C:\Workspace\Projects /deny "Trainees:(OI)(CI)(F)"'],

    ["Win10",
     "NTFS ACL каталога Lib",
     r"Advanced → Add: «Users» — Allow, область «This folder, subfolders and files»: Read & execute",
     r'icacls C:\Workspace\Lib /inheritance:r' + "\n"
     r'icacls C:\Workspace\Lib /grant "Users:(OI)(CI)(RX)"'],

    ["Win10",
     "NTFS ACL каталога Workspace (запрет для администраторов)",
     r"Advanced → Add: «Administrators» — тип Deny, область «This folder, subfolders and files», Full control. Выполняется последним, после всех остальных настроек",
     r'icacls C:\Workspace /deny "Administrators:(OI)(CI)(F)"'],

    ["Win10",
     "Локальная политика безопасности (secpol.msc)",
     r"Local Policies → User Rights Assignment → «Take ownership of files or other objects» → Add User → User1; затем gpupdate /force и повторный вход User1",
     "SeTakeOwnershipPrivilege = User1, Administrators"],

    ["Win10",
     "Файловая система + MIC",
     r"Создан каталог C:\MIC; скопированы chml.exe, cmd.exe → cmd-low.exe, hostname.exe → hostname-med.exe (из %WINDIR%\System32); создан пустой файл secret.txt",
     r"C:\MIC\{chml.exe, cmd-low.exe, hostname-med.exe, secret.txt}"],

    ["Win10",
     "MIC, утилита chml.exe",
     r"chml cmd-low.exe -i:l — понижение метки целостности интерпретатора до Low",
     r"chml C:\MIC\cmd-low.exe -i:l"],

    ["Win10",
     "MIC, утилита chml.exe",
     r"chml secret.txt -i:m -nr — явное указание метки Medium и включение политики запрета чтения вверх",
     r"chml C:\MIC\secret.txt -i:m -nr"],

    ["Win10",
     "MIC, утилита chml.exe",
     r"chml hostname-med.exe -i:m -nx — явное указание метки Medium и включение политики запрета запуска вверх",
     r"chml C:\MIC\hostname-med.exe -i:m -nx"],

    ["Win10",
     "Sysinternals Process Monitor",
     r"Filter → Filter…: «Path contains file.txt» — Include; «Operation is QueryDirectory» — Exclude; «Process Name is procmon.exe» — Exclude",
     "Набор фильтров procmon (см. рисунок S16)"],
]

# ---------------------------------------------------------------- 2. проверки
# (код, описание, ожидаемый результат)
CHECKS = [
    ("S01", "Пользователь User1 создаёт в C:\\Workspace каталог test_user1 и файл через «echo text > test_file.txt»",
     "Каталог и файл созданы: право Create folders / Create files приходит от ACE группы Users"),
    ("S02", "Вкладка Effective Access каталога C:\\Workspace для User1 («View effective access»)",
     "В списке разрешённых прав присутствуют Create files / write data и Create folders / append data; вкладка Security показывает, что ACE унаследованы от C:\\"),
    ("S03", "После отключения наследования и удаления всех унаследованных ACE — вход User1 в C:\\Workspace",
     "Отказ в доступе: DACL не содержит разрешающих ACE"),
    ("S04", "Администратор (владелец каталога) открывает Security → Advanced каталога с очищенным DACL",
     "Списки контроля доступа доступны для просмотра и изменения: владелец имеет неявные READ_CONTROL и WRITE_DAC"),
    ("S05", "Строка 1 матрицы: каталог Deny/Deny, файл Deny/Allow — чтение file.txt пользователем User1",
     "Отказ в доступе (запрещающий ACE для User1 на файле)"),
    ("S06", "Строка 2 матрицы: каталог Deny/Deny, файл Allow/Deny — чтение file.txt",
     "Отказ в доступе (запрещающий ACE для группы Users)"),
    ("S07", "Строка 3 матрицы: каталог Deny/Deny, файл Allow/Allow — чтение file.txt",
     "Доступ разрешён: DACL каталога не проверяется, на файле запретов нет"),
    ("S08", "Строка 4 матрицы: каталог Deny/Allow, файл Deny/Deny — чтение file.txt",
     "Отказ в доступе"),
    ("S09", "Строка 5 матрицы: каталог Deny/Allow, файл Deny/Allow — чтение file.txt",
     "Отказ в доступе"),
    ("S10", "Строка 6 матрицы: каталог Deny/Allow, файл Allow/Deny — чтение file.txt",
     "Отказ в доступе"),
    ("S11", "Строка 7 матрицы: каталог Allow/Allow, файл Deny/Deny — чтение file.txt",
     "Отказ в доступе"),
    ("S12", "От имени User1 (полный доступ к file.txt) выполнена команда «pause >> file.txt», нажата клавиша",
     "В файл добавлена строка «Press any key to continue . . .»"),
    ("S13", "До нажатия клавиши доступ User1 к file.txt запрещён (Deny Full control), после чего клавиша нажата",
     "Вторая строка добавлена: запись идёт через уже открытый дескриптор, повторной проверки DACL нет"),
    ("S14", "Повторный запуск «pause >> file.txt» от User1 после запрета",
     "Ошибка «Access is denied»: при открытии файла выполняется новая проверка DACL"),
    ("S15", "Блокнот открывает file.txt, доступ User1 к файлу запрещается, выполняется сохранение изменений",
     "Сохранение не выполнено, выведено сообщение об отказе в доступе"),
    ("S16", "Трассировка procmon для обращений к file.txt (команда pause и Блокнот), фильтры «Path contains file.txt», «Operation is QueryDirectory → Exclude»",
     "В журнале видны CreateFile (момент проверки DACL) и WriteFile через уже открытый дескриптор"),
    ("S17", "User1 имеет на file.txt только Read: чтение («type file.txt») и запись («echo x >> file.txt»)",
     "Чтение успешно, запись завершается отказом в доступе"),
    ("S18", "procmon: событие CreateFile при открытии file.txt на чтение",
     "Desired Access = 0x120089 (Read Data/List Directory, Read Attributes, Read Extended Attributes, Read Permissions, Synchronize)"),
    ("S19", "IvanovI создаёт подкаталог в C:\\Workspace\\Temp и проверяет Effective Access на созданном каталоге",
     "Каталог создан, у создателя полный доступ к нему (в том числе Change permissions) через ACE CREATOR OWNER"),
    ("S20", "PetrovP создаёт подкаталог в C:\\Workspace\\Temp",
     "Каталог создан"),
    ("S21", "SidorovS пытается создать подкаталог в C:\\Workspace\\Temp",
     "Отказ в доступе"),
    ("S22", "IvanovI создаёт подкаталог в C:\\Workspace\\Projects",
     "Каталог создан (право Create folders / append data, область «This folder only»)"),
    ("S23", "Effective Access пользователя IvanovI на созданном подкаталоге Projects",
     "Read, Write, Delete — разрешены; Change permissions и Take ownership — запрещены"),
    ("S24", "IvanovI создаёт и изменяет файл в подкаталоге Projects",
     "Операции выполнены успешно: все члены Full-time employee имеют чтение и запись подкаталогов Projects"),
    ("S25", "PetrovP открывает на чтение и на запись файл в подкаталоге Projects",
     "Чтение успешно, запись — отказ в доступе"),
    ("S26", "SidorovS обращается к C:\\Workspace\\Projects и его подкаталогам",
     "Отказ в доступе на всех уровнях (Deny ACE для группы Trainees)"),
    ("S27", "IvanovI, PetrovP и SidorovS читают содержимое C:\\Workspace\\Lib",
     "Чтение успешно у всех трёх учётных записей (Users: Read & execute)"),
    ("S28", "Администратор обращается к C:\\Workspace",
     "Отказ в доступе: срабатывает Deny ACE для группы Administrators"),
    ("S29", "Состояние UAC после установки EnableLUA = 0 и перезагрузки",
     "В Security and Maintenance указано, что контроль учётных записей отключён"),
    ("S30", "От имени User1 выполнена команда «whoami /all»",
     "В списке привилегий присутствует SeTakeOwnershipPrivilege"),
    ("S31", "User1 открывает Security → Advanced каталога, к которому у него нет доступа, меняет владельца на себя и восстанавливает полный доступ",
     "Смена владельца выполнена без прав на чтение DACL, после смены владельца доступ восстановлен"),
    ("S32", "Сравнение маркеров безопасности: «whoami /all» в cmd.exe и в cmd-low.exe",
     "В маркере cmd-low.exe метка целостности Low Mandatory Level (S-1-16-4096) вместо Medium Mandatory Level (S-1-16-8192)"),
    ("S33", "Команда «echo text >> secret.txt» в обычной консоли и в консоли cmd-low.exe",
     "В обычной консоли запись выполнена, в cmd-low — ошибка Access is denied (политика No-Write-Up)"),
    ("S34", "Чтение «type secret.txt» в консоли cmd-low до и после «chml secret.txt -i:m -nr»",
     "До включения политики чтение успешно, после включения No-Read-Up — отказ в доступе"),
    ("S35", "Вывод утилиты chml для secret.txt (без опций)",
     "Метка Medium, среди активных политик — No-Read-Up"),
    ("S36", "Запуск hostname-med.exe из консоли cmd-low.exe до включения политики No-Execute-Up",
     "Утилита выполнена, выведено имя виртуальной машины"),
    ("S37", "Запуск hostname-med.exe из cmd-low.exe после «chml hostname-med.exe -i:m -nx»",
     "Отказ в доступе, имя машины не выведено"),
    ("S38", "Из консоли cmd-low.exe запущен notepad.exe, открыт %WINDIR%\\System32\\drivers\\etc\\hosts, внесены изменения и выполнено сохранение",
     "Сохранение не выполнено, выведено сообщение об отказе в доступе"),
    ("S39", "Параметры, влияющие на отказ в доступе к hosts: «whoami /all» в cmd-low, «chml hosts», «icacls hosts»",
     "Процесс — Low IL, файл — Medium IL и владелец TrustedInstaller; в DACL запись разрешена только Administrators и SYSTEM"),
]

# ---------------------------------------------------------------- матрица 7 строк
MATRIX_ROWS = [
    ["1", "Deny", "Deny", "Deny", "Allow", "Отказ в доступе"],
    ["2", "Deny", "Deny", "Allow", "Deny", "Отказ в доступе"],
    ["3", "Deny", "Deny", "Allow", "Allow", "Доступ разрешён"],
    ["4", "Deny", "Allow", "Deny", "Deny", "Отказ в доступе"],
    ["5", "Deny", "Allow", "Deny", "Allow", "Отказ в доступе"],
    ["6", "Deny", "Allow", "Allow", "Deny", "Отказ в доступе"],
    ["7", "Allow", "Allow", "Deny", "Deny", "Отказ в доступе"],
]

# ---------------------------------------------------------------- маски
MASKS = [
    ["Read data / List directory", "FILE_READ_DATA", "0x0001"],
    ["Write data / Create files", "FILE_WRITE_DATA", "0x0002"],
    ["Append data / Create folders", "FILE_APPEND_DATA", "0x0004"],
    ["Read extended attributes", "FILE_READ_EA", "0x0008"],
    ["Write extended attributes", "FILE_WRITE_EA", "0x0010"],
    ["Execute / Traverse folder", "FILE_EXECUTE", "0x0020"],
    ["Delete subfolders and files", "FILE_DELETE_CHILD", "0x0040"],
    ["Read attributes", "FILE_READ_ATTRIBUTES", "0x0080"],
    ["Write attributes", "FILE_WRITE_ATTRIBUTES", "0x0100"],
    ["Delete", "DELETE", "0x00010000"],
    ["Read permissions", "READ_CONTROL", "0x00020000"],
    ["Change permissions", "WRITE_DAC", "0x00040000"],
    ["Take ownership", "WRITE_OWNER", "0x00080000"],
    ["Synchronize", "SYNCHRONIZE", "0x00100000"],
    ["GENERIC_READ", "—", "0x120089"],
    ["GENERIC_WRITE", "—", "0x120116"],
    ["GENERIC_EXECUTE", "—", "0x1200A0"],
    ["GENERIC_ALL", "—", "0x1F01FF"],
]

MIN_RIGHTS = [
    ["Запуск исполняемого файла",
     "Read & execute: FILE_EXECUTE (0x20) + FILE_READ_DATA (0x1)",
     "Traverse folder / execute file (FILE_EXECUTE) либо привилегия SeChangeNotifyPrivilege"],
    ["Чтение данных из файла",
     "Read data (FILE_READ_DATA, 0x1) + Read attributes (0x80)",
     "Traverse folder (FILE_EXECUTE) либо SeChangeNotifyPrivilege"],
    ["Запись данных в файл",
     "Write data (FILE_WRITE_DATA, 0x2), для дописывания — Append data (0x4)",
     "Traverse folder; для создания нового файла — Create files / write data (0x2)"],
    ["Удаление файла",
     "DELETE (0x10000) на самом файле",
     "Delete subfolders and files (FILE_DELETE_CHILD, 0x40) на каталоге"],
    ["Переименование файла",
     "DELETE (0x10000) на файле",
     "Create files / write data (0x2), Create folders / append data (0x4) и Delete subfolders and files (0x40)"],
]

# ---------------------------------------------------------------- политика 3.2
POLICY = [
    ["C:\\Workspace", "Administrators", "Deny", "Full control", "This folder, subfolders and files"],
    ["C:\\Workspace\\Temp", "Full-time employee", "Allow",
     "Create folders / append data, Traverse, Read attributes, Read permissions", "This folder only"],
    ["C:\\Workspace\\Temp", "Temporary contract", "Allow",
     "Create folders / append data, Traverse, Read attributes, Read permissions", "This folder only"],
    ["C:\\Workspace\\Temp", "CREATOR OWNER", "Allow", "Full control", "Subfolders and files only"],
    ["C:\\Workspace\\Projects", "Full-time employee", "Allow",
     "Create folders / append data, Traverse, Read attributes", "This folder only"],
    ["C:\\Workspace\\Projects", "Full-time employee", "Allow",
     "Modify (без Change permissions и Take ownership)", "Subfolders and files only"],
    ["C:\\Workspace\\Projects", "Temporary contract", "Allow", "Read & execute", "Subfolders and files only"],
    ["C:\\Workspace\\Projects", "Trainees", "Deny", "Full control", "This folder, subfolders and files"],
    ["C:\\Workspace\\Lib", "Users", "Allow", "Read & execute", "This folder, subfolders and files"],
]

EFFECTIVE = [
    ["IvanovI (Full-time employee)", "Создание подкаталогов, чтение, обход",
     "Создание подкаталогов; чтение и запись всех подкаталогов; без смены прав",
     "Чтение и выполнение", "Modify без смены прав (наследуется)"],
    ["PetrovP (Temporary contract)", "Создание подкаталогов, чтение, обход",
     "Только чтение подкаталогов", "Чтение и выполнение", "—"],
    ["SidorovS (Trainees)", "Нет доступа",
     "Нет доступа (Deny)", "Чтение и выполнение", "—"],
    ["Администратор", "Нет доступа (Deny)", "Нет доступа (Deny)", "Нет доступа (Deny)", "—"],
]

MIC_ROWS = [
    ["echo text >> secret.txt, обычная консоль", "Medium", "Medium", "—", "Запись выполнена"],
    ["echo text >> secret.txt, cmd-low.exe", "Low", "Medium", "No-Write-Up (по умолчанию)", "Access is denied"],
    ["type secret.txt, cmd-low.exe", "Low", "Medium", "—", "Чтение выполнено"],
    ["type secret.txt после «-i:m -nr»", "Low", "Medium", "No-Read-Up", "Access is denied"],
    ["hostname-med.exe из cmd-low.exe", "Low", "Medium", "—", "Выполнено, выведено имя ВМ"],
    ["hostname-med.exe после «-i:m -nx»", "Low", "Medium", "No-Execute-Up", "Access is denied"],
    ["Сохранение hosts из Блокнота (cmd-low.exe)", "Low", "Medium", "No-Write-Up, DACL", "Отказ в сохранении"],
]

PROBLEMS = [
    ("Пароль P@ssw0rd отклоняется при создании учётной записи",
     "Локальная политика паролей требует смены пароля при первом входе и/или минимальной длины. "
     "При создании учётной записи снят флаг «User must change password at next logon», "
     "политика минимальной длины проверена в secpol.msc → Account Policies → Password Policy."),

    ("Вкладка Effective Access отсутствует в свойствах каталога",
     "Вкладка доступна начиная с Windows 10 Pro/Enterprise и требует прав на чтение DACL; "
     "на редакции Home она отсутствует. Проверка выполнена на Windows 10 Pro, доступ — из-под "
     "учётной записи администратора."),

    ("После «удаления всех унаследованных разрешений» каталог стал недоступен даже администратору",
     "Ожидаемое поведение: при пустом DACL доступ запрещён всем, кроме владельца, у которого остаются "
     "неявные READ_CONTROL и WRITE_DAC. Доступ восстановлен через вкладку Security (владелец — группа "
     "Administrators), при необходимости — командой icacls /grant с указанием владельца."),

    ("Запрет доступа для группы Administrators блокирует настройку вложенных каталогов",
     "Deny ACE применён последним, после настройки Temp, Projects и Lib. Если запрет уже применён, "
     "ACL восстанавливается владельцем каталога (право WRITE_DAC) либо командой "
     "icacls C:\\Workspace /remove:d Administrators из консоли администратора."),

    ("Метка Low для cmd-low.exe не применяется: whoami показывает Medium",
     "Утилита chml перезаписывает раздел MIC описателя безопасности целиком, поэтому метка и набор "
     "политик должны указываться в каждом вызове. Проверка выполнения — chml cmd-low.exe без опций: "
     "должно выводиться Low."),

    ("Современный Блокнот не запускается при отключённом UAC",
     "При EnableLUA = 0 приложения UWP (в том числе Блокнот в Windows 10 1809+) не стартуют. "
     "Для п.3.4 использован Блокнот из состава образа (классический notepad.exe), при отсутствии — "
     "сторонний текстовый редактор; для п.3.1.2 проверка выполнена после повторного включения UAC. "
     "Отключение UAC в п.3.3.1 выполнено отдельным шагом и не влияет на механизм ACL."),

    ("procmon не показывает события по file.txt",
     "Фильтр задан по полному пути: «Path contains file.txt» с типом Include и дополнительным "
     "исключением «Operation is QueryDirectory». Захват запускается до выполнения команды."),
]
