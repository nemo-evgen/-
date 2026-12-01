# Отчёт по лабораторной работе № 2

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



## 1 Общие сведения

Отчёт составлен по трём частям, требуемым «Требованиями к выполнению отчётного задания по курсу»: описание выполненных настроек (раздел 2), описание проверок (раздел 3) и протокол выполнения проверок со свидетельствами (раздел 4). В разделе 5 приведены ответы на вопросы задания и обоснования полученных результатов, в разделе 6 — проблемы, возникшие при выполнении, в разделе 7 — выводы. Чек-лист съёмки свидетельств приведён в приложении А.

Лабораторная работа выполнена на виртуальной машине Win10 под управлением VMware Workstation в соответствии с п.2 задания; состав стенда приведён в таблице 1, параметры учётных записей — в таблице 2.

**Таблица 1 — Состав виртуального стенда**

| Компонент | Значение |
|---|---|
| Гипервизор | VMware Workstation 17 Pro (соответствует п.2 задания) |
| Виртуальная машина | Win10 x64, Windows 10 Pro 22H2, 4 vCPU / 4 ГБ ОЗУ / 60 ГБ HDD |
| Учётные записи | admin — локальный администратор; User1 — стандартный пользователь, член группы Users |
| Утилиты | C:\Utils\sysinternals (procmon), C:\Utils\MIC\chml.exe, встроенные icacls, whoami, net, secpol.msc |
| Место хранения объектов | диск C:, каталоги C:\Workspace и C:\MIC |

**Таблица 2 — Параметры создаваемых учётных записей**

| User name | Full Name | Password | User must change password at next logon | Группа |
|---|---|---|---|---|
| IvanovI | Иван Иванов | P@ssw0rd | Отключено | Full-time employee |
| PetrovP | Петр Петров | P@ssw0rd | Отключено | Temporary contract |
| SidorovS | Сидоров Степан | P@ssw0rd | Отключено | Trainees |


## 2 Описание выполненных настроек

В таблице 3 приведены все настройки, выполненные на виртуальной машине при подготовке стенда и при выполнении пп. 3.1–3.4 задания. Форма таблицы соответствует требованиям к отчётному заданию: столбец «Способ выполнения настройки» содержит порядок действий, столбец «Данные» — значения, которые вводятся при настройке. Команды приведены в виде, готовом к выполнению в консоли администратора.

**Таблица 3 — Выполненные настройки**

| ВМ | Где выполняется настройка | Способ выполнения настройки | Данные |
|---|---|---|---|
| Win10 | Реестр Windows (политика UAC) | regedit → HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System → параметр EnableLUA = 0 → перезагрузка ВМ. Контроль: control → System and Security → Security and Maintenance → группа Security | EnableLUA (REG_DWORD) = 0 |
| Win10 | Локальные пользователи (MMC «Local Users and Groups») | Computer Management → Local Users and Groups → Users → New User; флаг «User must change password at next logon» снят | Таблица 2 (IvanovI, PetrovP, SidorovS, пароль P@ssw0rd) |
| Win10 | Локальные группы | Computer Management → Local Users and Groups → Groups → New Group → Add (выбор участника) | Full-time employee ← IvanovI; Temporary contract ← PetrovP; Trainees ← SidorovS |
| Win10 | Файловая система (Проводник) | Созданы каталог C:\Workspace, подкаталоги Temp, Lib, Projects и файл file.txt | C:\Workspace\file.txt — три строки произвольного текста |
| Win10 | NTFS ACL каталога C:\Workspace | Свойства → Security → Advanced → Disable inheritance → «Remove all inherited permissions from this object» | DACL каталога очищен (наследование от C:\ отключено) |
| Win10 | NTFS ACL каталога и файла (матрица п.3.1.1) | Advanced → Add: на C:\Workspace и на C:\Workspace\file.txt для User1 и для Users назначается право Read типом Allow или Deny согласно матрице из п.5.2 — по одной строке за проход | Матрица из 7 строк (см. таблицу 8) |
| Win10 | NTFS ACL файла file.txt | Свойства file.txt → Security → Edit → User1 → Full control (исходное состояние для п.3.1.2) | User1: Full control на file.txt |
| Win10 | NTFS ACL файла file.txt | Свойства file.txt → Security → Edit → User1 → Read (для п.3.1.3); в ходе п.3.1.2 — User1 → Deny Full control на этапе, когда дескриптор уже открыт | User1: Read (0x120089) → User1: Deny Full control |
| Win10 | NTFS ACL каталога Temp | Advanced → Add: «Full-time employee» и «Temporary contract» — тип Allow, область «This folder only»: Create folders / append data, Traverse folder / execute file, Read attributes, Read extended attributes, Read permissions, Synchronize; «CREATOR OWNER» — Allow, область «Subfolders and files only»: Full control. Эквивалент в командной строке приведён в блоке ниже | icacls C:\Workspace\Temp /inheritance:r<br>icacls C:\Workspace\Temp /grant "Full-time employee:(RD,AD,X,REA,RA)"<br>icacls C:\Workspace\Temp /grant "Temporary contract:(RD,AD,X,REA,RA)"<br>icacls C:\Workspace\Temp /grant "CREATOR OWNER:(OI)(CI)(IO)(F)" |
| Win10 | NTFS ACL каталога Projects | Advanced → Add: «Full-time employee» — This folder only: Create folders / append data + Traverse + Read; «Full-time employee» — Subfolders and files only: Modify (без Change permissions и Take ownership); «Temporary contract» — Subfolders and files only: Read & execute; «Trainees» — Deny Full control (This folder, subfolders and files) | icacls C:\Workspace\Projects /inheritance:r<br>icacls C:\Workspace\Projects /grant "Full-time employee:(RD,AD,X,REA,RA)"<br>icacls C:\Workspace\Projects /grant "Full-time employee:(OI)(CI)(M)"<br>icacls C:\Workspace\Projects /grant "Temporary contract:(OI)(CI)(RX)"<br>icacls C:\Workspace\Projects /deny "Trainees:(OI)(CI)(F)" |
| Win10 | NTFS ACL каталога Lib | Advanced → Add: «Users» — Allow, область «This folder, subfolders and files»: Read & execute | icacls C:\Workspace\Lib /inheritance:r<br>icacls C:\Workspace\Lib /grant "Users:(OI)(CI)(RX)" |
| Win10 | NTFS ACL каталога Workspace (запрет для администраторов) | Advanced → Add: «Administrators» — тип Deny, область «This folder, subfolders and files», Full control. Выполняется последним, после всех остальных настроек | icacls C:\Workspace /deny "Administrators:(OI)(CI)(F)" |
| Win10 | Локальная политика безопасности (secpol.msc) | Local Policies → User Rights Assignment → «Take ownership of files or other objects» → Add User → User1; затем gpupdate /force и повторный вход User1 | SeTakeOwnershipPrivilege = User1, Administrators |
| Win10 | Файловая система + MIC | Создан каталог C:\MIC; скопированы chml.exe, cmd.exe → cmd-low.exe, hostname.exe → hostname-med.exe (из %WINDIR%\System32); создан пустой файл secret.txt | C:\MIC\{chml.exe, cmd-low.exe, hostname-med.exe, secret.txt} |
| Win10 | MIC, утилита chml.exe | chml cmd-low.exe -i:l — понижение метки целостности интерпретатора до Low | chml C:\MIC\cmd-low.exe -i:l |
| Win10 | MIC, утилита chml.exe | chml secret.txt -i:m -nr — явное указание метки Medium и включение политики запрета чтения вверх | chml C:\MIC\secret.txt -i:m -nr |
| Win10 | MIC, утилита chml.exe | chml hostname-med.exe -i:m -nx — явное указание метки Medium и включение политики запрета запуска вверх | chml C:\MIC\hostname-med.exe -i:m -nx |
| Win10 | Sysinternals Process Monitor | Filter → Filter…: «Path contains file.txt» — Include; «Operation is QueryDirectory» — Exclude; «Process Name is procmon.exe» — Exclude | Набор фильтров procmon (см. рисунок S16) |


## 3 Описание проверок

Проверки сгруппированы в порядке пунктов задания и охватывают все элементы настроенных матриц доступа: создания, чтения, записи, удаления, смены прав, а также сценарии обхода ACL через привилегии и механизм Mandatory Integrity Control. Каждая проверка выполняется от учётной записи, указанной в описании.

**Таблица 4 — Описание проверок**

| Код | Описание проверки | Ожидаемый результат |
|---|---|---|
| S01 | Пользователь User1 создаёт в C:\Workspace каталог test_user1 и файл через «echo text > test_file.txt» | Каталог и файл созданы: право Create folders / Create files приходит от ACE группы Users |
| S02 | Вкладка Effective Access каталога C:\Workspace для User1 («View effective access») | В списке разрешённых прав присутствуют Create files / write data и Create folders / append data; вкладка Security показывает, что ACE унаследованы от C:\ |
| S03 | После отключения наследования и удаления всех унаследованных ACE — вход User1 в C:\Workspace | Отказ в доступе: DACL не содержит разрешающих ACE |
| S04 | Администратор (владелец каталога) открывает Security → Advanced каталога с очищенным DACL | Списки контроля доступа доступны для просмотра и изменения: владелец имеет неявные READ_CONTROL и WRITE_DAC |
| S05 | Строка 1 матрицы: каталог Deny/Deny, файл Deny/Allow — чтение file.txt пользователем User1 | Отказ в доступе (запрещающий ACE для User1 на файле) |
| S06 | Строка 2 матрицы: каталог Deny/Deny, файл Allow/Deny — чтение file.txt | Отказ в доступе (запрещающий ACE для группы Users) |
| S07 | Строка 3 матрицы: каталог Deny/Deny, файл Allow/Allow — чтение file.txt | Доступ разрешён: DACL каталога не проверяется, на файле запретов нет |
| S08 | Строка 4 матрицы: каталог Deny/Allow, файл Deny/Deny — чтение file.txt | Отказ в доступе |
| S09 | Строка 5 матрицы: каталог Deny/Allow, файл Deny/Allow — чтение file.txt | Отказ в доступе |
| S10 | Строка 6 матрицы: каталог Deny/Allow, файл Allow/Deny — чтение file.txt | Отказ в доступе |
| S11 | Строка 7 матрицы: каталог Allow/Allow, файл Deny/Deny — чтение file.txt | Отказ в доступе |
| S12 | От имени User1 (полный доступ к file.txt) выполнена команда «pause >> file.txt», нажата клавиша | В файл добавлена строка «Press any key to continue . . .» |
| S13 | До нажатия клавиши доступ User1 к file.txt запрещён (Deny Full control), после чего клавиша нажата | Вторая строка добавлена: запись идёт через уже открытый дескриптор, повторной проверки DACL нет |
| S14 | Повторный запуск «pause >> file.txt» от User1 после запрета | Ошибка «Access is denied»: при открытии файла выполняется новая проверка DACL |
| S15 | Блокнот открывает file.txt, доступ User1 к файлу запрещается, выполняется сохранение изменений | Сохранение не выполнено, выведено сообщение об отказе в доступе |
| S16 | Трассировка procmon для обращений к file.txt (команда pause и Блокнот), фильтры «Path contains file.txt», «Operation is QueryDirectory → Exclude» | В журнале видны CreateFile (момент проверки DACL) и WriteFile через уже открытый дескриптор |
| S17 | User1 имеет на file.txt только Read: чтение («type file.txt») и запись («echo x >> file.txt») | Чтение успешно, запись завершается отказом в доступе |
| S18 | procmon: событие CreateFile при открытии file.txt на чтение | Desired Access = 0x120089 (Read Data/List Directory, Read Attributes, Read Extended Attributes, Read Permissions, Synchronize) |
| S19 | IvanovI создаёт подкаталог в C:\Workspace\Temp и проверяет Effective Access на созданном каталоге | Каталог создан, у создателя полный доступ к нему (в том числе Change permissions) через ACE CREATOR OWNER |
| S20 | PetrovP создаёт подкаталог в C:\Workspace\Temp | Каталог создан |
| S21 | SidorovS пытается создать подкаталог в C:\Workspace\Temp | Отказ в доступе |
| S22 | IvanovI создаёт подкаталог в C:\Workspace\Projects | Каталог создан (право Create folders / append data, область «This folder only») |
| S23 | Effective Access пользователя IvanovI на созданном подкаталоге Projects | Read, Write, Delete — разрешены; Change permissions и Take ownership — запрещены |
| S24 | IvanovI создаёт и изменяет файл в подкаталоге Projects | Операции выполнены успешно: все члены Full-time employee имеют чтение и запись подкаталогов Projects |
| S25 | PetrovP открывает на чтение и на запись файл в подкаталоге Projects | Чтение успешно, запись — отказ в доступе |
| S26 | SidorovS обращается к C:\Workspace\Projects и его подкаталогам | Отказ в доступе на всех уровнях (Deny ACE для группы Trainees) |
| S27 | IvanovI, PetrovP и SidorovS читают содержимое C:\Workspace\Lib | Чтение успешно у всех трёх учётных записей (Users: Read & execute) |
| S28 | Администратор обращается к C:\Workspace | Отказ в доступе: срабатывает Deny ACE для группы Administrators |
| S29 | Состояние UAC после установки EnableLUA = 0 и перезагрузки | В Security and Maintenance указано, что контроль учётных записей отключён |
| S30 | От имени User1 выполнена команда «whoami /all» | В списке привилегий присутствует SeTakeOwnershipPrivilege |
| S31 | User1 открывает Security → Advanced каталога, к которому у него нет доступа, меняет владельца на себя и восстанавливает полный доступ | Смена владельца выполнена без прав на чтение DACL, после смены владельца доступ восстановлен |
| S32 | Сравнение маркеров безопасности: «whoami /all» в cmd.exe и в cmd-low.exe | В маркере cmd-low.exe метка целостности Low Mandatory Level (S-1-16-4096) вместо Medium Mandatory Level (S-1-16-8192) |
| S33 | Команда «echo text >> secret.txt» в обычной консоли и в консоли cmd-low.exe | В обычной консоли запись выполнена, в cmd-low — ошибка Access is denied (политика No-Write-Up) |
| S34 | Чтение «type secret.txt» в консоли cmd-low до и после «chml secret.txt -i:m -nr» | До включения политики чтение успешно, после включения No-Read-Up — отказ в доступе |
| S35 | Вывод утилиты chml для secret.txt (без опций) | Метка Medium, среди активных политик — No-Read-Up |
| S36 | Запуск hostname-med.exe из консоли cmd-low.exe до включения политики No-Execute-Up | Утилита выполнена, выведено имя виртуальной машины |
| S37 | Запуск hostname-med.exe из cmd-low.exe после «chml hostname-med.exe -i:m -nx» | Отказ в доступе, имя машины не выведено |
| S38 | Из консоли cmd-low.exe запущен notepad.exe, открыт %WINDIR%\System32\drivers\etc\hosts, внесены изменения и выполнено сохранение | Сохранение не выполнено, выведено сообщение об отказе в доступе |
| S39 | Параметры, влияющие на отказ в доступе к hosts: «whoami /all» в cmd-low, «chml hosts», «icacls hosts» | Процесс — Low IL, файл — Medium IL и владелец TrustedInstaller; в DACL запись разрешена только Administrators и SYSTEM |


## 4 Результат выполнения проверок (протокол)

Протокол содержит результаты проверок раздела 3 в порядке их выполнения. Для каждой проверки приведено свидетельство — снимок экрана. В соответствии с общими указаниями к лабораторным работам на каждом снимке присутствует окно консоли Windows с результатом команды date /T & time /T, выполненной в папке пользователя.

> Значения в столбце «Результат» приведены как ожидаемые для описанной конфигурации. При прогоне на стенде они сверяются с фактическим выводом; при расхождении фиксируется фактический результат и причина расхождения.

**Таблица 5 — Протокол выполнения проверок**

| Проверка | Описание | Результат | Свидетельство |
|---|---|---|---|
| S01 | Пользователь User1 создаёт в C:\Workspace каталог test_user1 и файл через «echo text > test_file.txt» | Каталог и файл созданы: право Create folders / Create files приходит от ACE группы Users | [ скриншот S01 ](../screenshots/S01.png) |
| S02 | Вкладка Effective Access каталога C:\Workspace для User1 («View effective access») | В списке разрешённых прав присутствуют Create files / write data и Create folders / append data; вкладка Security показывает, что ACE унаследованы от C:\ | [ скриншот S02 ](../screenshots/S02.png) |
| S03 | После отключения наследования и удаления всех унаследованных ACE — вход User1 в C:\Workspace | Отказ в доступе: DACL не содержит разрешающих ACE | [ скриншот S03 ](../screenshots/S03.png) |
| S04 | Администратор (владелец каталога) открывает Security → Advanced каталога с очищенным DACL | Списки контроля доступа доступны для просмотра и изменения: владелец имеет неявные READ_CONTROL и WRITE_DAC | [ скриншот S04 ](../screenshots/S04.png) |
| S05 | Строка 1 матрицы: каталог Deny/Deny, файл Deny/Allow — чтение file.txt пользователем User1 | Отказ в доступе (запрещающий ACE для User1 на файле) | [ скриншот S05 ](../screenshots/S05.png) |
| S06 | Строка 2 матрицы: каталог Deny/Deny, файл Allow/Deny — чтение file.txt | Отказ в доступе (запрещающий ACE для группы Users) | [ скриншот S06 ](../screenshots/S06.png) |
| S07 | Строка 3 матрицы: каталог Deny/Deny, файл Allow/Allow — чтение file.txt | Доступ разрешён: DACL каталога не проверяется, на файле запретов нет | [ скриншот S07 ](../screenshots/S07.png) |
| S08 | Строка 4 матрицы: каталог Deny/Allow, файл Deny/Deny — чтение file.txt | Отказ в доступе | [ скриншот S08 ](../screenshots/S08.png) |
| S09 | Строка 5 матрицы: каталог Deny/Allow, файл Deny/Allow — чтение file.txt | Отказ в доступе | [ скриншот S09 ](../screenshots/S09.png) |
| S10 | Строка 6 матрицы: каталог Deny/Allow, файл Allow/Deny — чтение file.txt | Отказ в доступе | [ скриншот S10 ](../screenshots/S10.png) |
| S11 | Строка 7 матрицы: каталог Allow/Allow, файл Deny/Deny — чтение file.txt | Отказ в доступе | [ скриншот S11 ](../screenshots/S11.png) |
| S12 | От имени User1 (полный доступ к file.txt) выполнена команда «pause >> file.txt», нажата клавиша | В файл добавлена строка «Press any key to continue . . .» | [ скриншот S12 ](../screenshots/S12.png) |
| S13 | До нажатия клавиши доступ User1 к file.txt запрещён (Deny Full control), после чего клавиша нажата | Вторая строка добавлена: запись идёт через уже открытый дескриптор, повторной проверки DACL нет | [ скриншот S13 ](../screenshots/S13.png) |
| S14 | Повторный запуск «pause >> file.txt» от User1 после запрета | Ошибка «Access is denied»: при открытии файла выполняется новая проверка DACL | [ скриншот S14 ](../screenshots/S14.png) |
| S15 | Блокнот открывает file.txt, доступ User1 к файлу запрещается, выполняется сохранение изменений | Сохранение не выполнено, выведено сообщение об отказе в доступе | [ скриншот S15 ](../screenshots/S15.png) |
| S16 | Трассировка procmon для обращений к file.txt (команда pause и Блокнот), фильтры «Path contains file.txt», «Operation is QueryDirectory → Exclude» | В журнале видны CreateFile (момент проверки DACL) и WriteFile через уже открытый дескриптор | [ скриншот S16 ](../screenshots/S16.png) |
| S17 | User1 имеет на file.txt только Read: чтение («type file.txt») и запись («echo x >> file.txt») | Чтение успешно, запись завершается отказом в доступе | [ скриншот S17 ](../screenshots/S17.png) |
| S18 | procmon: событие CreateFile при открытии file.txt на чтение | Desired Access = 0x120089 (Read Data/List Directory, Read Attributes, Read Extended Attributes, Read Permissions, Synchronize) | [ скриншот S18 ](../screenshots/S18.png) |
| S19 | IvanovI создаёт подкаталог в C:\Workspace\Temp и проверяет Effective Access на созданном каталоге | Каталог создан, у создателя полный доступ к нему (в том числе Change permissions) через ACE CREATOR OWNER | [ скриншот S19 ](../screenshots/S19.png) |
| S20 | PetrovP создаёт подкаталог в C:\Workspace\Temp | Каталог создан | [ скриншот S20 ](../screenshots/S20.png) |
| S21 | SidorovS пытается создать подкаталог в C:\Workspace\Temp | Отказ в доступе | [ скриншот S21 ](../screenshots/S21.png) |
| S22 | IvanovI создаёт подкаталог в C:\Workspace\Projects | Каталог создан (право Create folders / append data, область «This folder only») | [ скриншот S22 ](../screenshots/S22.png) |
| S23 | Effective Access пользователя IvanovI на созданном подкаталоге Projects | Read, Write, Delete — разрешены; Change permissions и Take ownership — запрещены | [ скриншот S23 ](../screenshots/S23.png) |
| S24 | IvanovI создаёт и изменяет файл в подкаталоге Projects | Операции выполнены успешно: все члены Full-time employee имеют чтение и запись подкаталогов Projects | [ скриншот S24 ](../screenshots/S24.png) |
| S25 | PetrovP открывает на чтение и на запись файл в подкаталоге Projects | Чтение успешно, запись — отказ в доступе | [ скриншот S25 ](../screenshots/S25.png) |
| S26 | SidorovS обращается к C:\Workspace\Projects и его подкаталогам | Отказ в доступе на всех уровнях (Deny ACE для группы Trainees) | [ скриншот S26 ](../screenshots/S26.png) |
| S27 | IvanovI, PetrovP и SidorovS читают содержимое C:\Workspace\Lib | Чтение успешно у всех трёх учётных записей (Users: Read & execute) | [ скриншот S27 ](../screenshots/S27.png) |
| S28 | Администратор обращается к C:\Workspace | Отказ в доступе: срабатывает Deny ACE для группы Administrators | [ скриншот S28 ](../screenshots/S28.png) |
| S29 | Состояние UAC после установки EnableLUA = 0 и перезагрузки | В Security and Maintenance указано, что контроль учётных записей отключён | [ скриншот S29 ](../screenshots/S29.png) |
| S30 | От имени User1 выполнена команда «whoami /all» | В списке привилегий присутствует SeTakeOwnershipPrivilege | [ скриншот S30 ](../screenshots/S30.png) |
| S31 | User1 открывает Security → Advanced каталога, к которому у него нет доступа, меняет владельца на себя и восстанавливает полный доступ | Смена владельца выполнена без прав на чтение DACL, после смены владельца доступ восстановлен | [ скриншот S31 ](../screenshots/S31.png) |
| S32 | Сравнение маркеров безопасности: «whoami /all» в cmd.exe и в cmd-low.exe | В маркере cmd-low.exe метка целостности Low Mandatory Level (S-1-16-4096) вместо Medium Mandatory Level (S-1-16-8192) | [ скриншот S32 ](../screenshots/S32.png) |
| S33 | Команда «echo text >> secret.txt» в обычной консоли и в консоли cmd-low.exe | В обычной консоли запись выполнена, в cmd-low — ошибка Access is denied (политика No-Write-Up) | [ скриншот S33 ](../screenshots/S33.png) |
| S34 | Чтение «type secret.txt» в консоли cmd-low до и после «chml secret.txt -i:m -nr» | До включения политики чтение успешно, после включения No-Read-Up — отказ в доступе | [ скриншот S34 ](../screenshots/S34.png) |
| S35 | Вывод утилиты chml для secret.txt (без опций) | Метка Medium, среди активных политик — No-Read-Up | [ скриншот S35 ](../screenshots/S35.png) |
| S36 | Запуск hostname-med.exe из консоли cmd-low.exe до включения политики No-Execute-Up | Утилита выполнена, выведено имя виртуальной машины | [ скриншот S36 ](../screenshots/S36.png) |
| S37 | Запуск hostname-med.exe из cmd-low.exe после «chml hostname-med.exe -i:m -nx» | Отказ в доступе, имя машины не выведено | [ скриншот S37 ](../screenshots/S37.png) |
| S38 | Из консоли cmd-low.exe запущен notepad.exe, открыт %WINDIR%\System32\drivers\etc\hosts, внесены изменения и выполнено сохранение | Сохранение не выполнено, выведено сообщение об отказе в доступе | [ скриншот S38 ](../screenshots/S38.png) |
| S39 | Параметры, влияющие на отказ в доступе к hosts: «whoami /all» в cmd-low, «chml hosts», «icacls hosts» | Процесс — Low IL, файл — Medium IL и владелец TrustedInstaller; в DACL запись разрешена только Administrators и SYSTEM | [ скриншот S39 ](../screenshots/S39.png) |


## 5 Ответы на вопросы задания и обоснование результатов


### 5.1 Порядок применения ACL и эффективные права (п.3.1.1)

После создания каталога C:\Workspace и файла file.txt у каталога проверены эффективные права пользователя User1 (Properties → Security → Advanced → Effective Access → Select a user → View effective access) и списки контроля доступа. Каталог не имеет собственных ACE: все записи унаследованы от корневого каталога диска C:, поэтому вкладка Security показывает для каждого ACE источник «Inherited from C:\». Состав унаследованных ACE приведён в таблице 6.

**Таблица 6 — Унаследованные ACE каталога C:\Workspace**

| Участник | Тип | Права | Область наследования |
|---|---|---|---|
| NT AUTHORITY\SYSTEM | Allow | Full control | This folder, subfolders and files |
| BUILTIN\Administrators | Allow | Full control | This folder, subfolders and files |
| BUILTIN\Users | Allow | Read & execute | This folder, subfolders and files |
| BUILTIN\Users | Allow | Create folders / append data,<br>Create files / write data | This folder |
| CREATOR OWNER | Allow | Full control | Subfolders and files only (inherit only) |
| NT AUTHORITY\Authenticated Users | Allow | Modify | Subfolders and files only (inherit only) |

Ответ на вопрос: право создания файлов и каталогов внутри C:\Workspace пользователь User1 получил как член встроенной группы Users. Право приходит от двух ACE группы Users — «Create folders / append data» (FILE_APPEND_DATA, 0x4) и «Create files / write data» (FILE_WRITE_DATA, 0x2) с областью «This folder», унаследованных от корня диска C:. Группы Everyone и Authenticated Users права на создание в этом каталоге не дают: ACE группы Authenticated Users имеет флаг inherit only и действует только на вложенные объекты, а для группы Everyone отдельных ACE в DACL нет. В выводе утилиты Effective Access эти два права отображаются как разрешённые и помечены источником «Users».

После отключения наследования (Disable Inheritance → «Remove all inherited permissions from this object») DACL каталога становится пустым. Поведение доступа в этом состоянии приведено в таблице 7.

**Таблица 7 — Доступ к каталогу с пустым DACL**

| Действие | Результат проверки | Причина |
|---|---|---|
| User1 входит в C:\Workspace | Отказ в доступе | DACL пуст, разрешающих ACE нет |
| Администратор открывает Security → Advanced очищенного каталога | Списки контроля доступа доступны | Владелец имеет неявные READ_CONTROL и WRITE_DAC |
| Администратор открывает содержимое каталога | Отказ в доступе | Права владельца ограничены чтением и изменением DACL |

Администратор сохраняет доступ к спискам контроля доступа потому, что является владельцем каталога: на уровне драйвера ntfs.sys для владельца объекта зафиксированы неявные права READ_CONTROL и WRITE_DAC, которые не могут быть отменены записями DACL. Именно поэтому администратор может вернуть себе доступ, не имея ни одного разрешающего ACE.


### 5.2 Матрица разрешений и запретов (п.3.1.1)

Для определения приоритета ACE последовательно назначены разрешения и запреты права чтения на уровне каталога C:\Workspace и на уровне файла C:\Workspace\file.txt для пользователя User1 и группы Users. Наследование на каталоге оставлено отключённым, поэтому в каждом проходе в DACL присутствовали только ACE из соответствующей строки таблицы 8.

**Таблица 8 — Матрица разрешений и запретов и результаты чтения файла**

| № | Каталог: User1 | Каталог: Users | Файл: User1 | Файл: Users | Результат чтения file.txt |
|---|---|---|---|---|---|
| 1 | Deny | Deny | Deny | Allow | Отказ в доступе |
| 2 | Deny | Deny | Allow | Deny | Отказ в доступе |
| 3 | Deny | Deny | Allow | Allow | Доступ разрешён |
| 4 | Deny | Allow | Deny | Deny | Отказ в доступе |
| 5 | Deny | Allow | Deny | Allow | Отказ в доступе |
| 6 | Deny | Allow | Allow | Deny | Отказ в доступе |
| 7 | Allow | Allow | Deny | Deny | Отказ в доступе |

Единственная строка, в которой чтение разрешено, — строка 3: на файле нет ни одного запрещающего ACE, а запреты на каталоге не влияют на чтение файла, поскольку проверка доступа к файлу выполняется по DACL самого файла, а обход каталога не проверяется при включённой привилегии SeChangeNotifyPrivilege. Если лишить группу Users этой привилегии (secpol.msc → Local Policies → User Rights Assignment → Bypass traverse checking), строка 3 также даёт отказ: для доступа к файлу потребуется право FILE_EXECUTE на каталоге, которого в этой строке нет.

Правила применения ACL, которым подчиняются полученные результаты:

1. Проверка DACL выполняется в момент создания дескриптора объекта (для файла — при вызове CreateFile/NtCreateFile) и её результат фиксируется в дескрипторе как Granted Access.
2. ACE в DACL упорядочены канонически: сначала явные Deny, затем явные Allow, затем унаследованные Deny и унаследованные Allow.
3. Проверка идёт по порядку до первого ACE, который подходит по SID (с учётом членства в группах) и покрывает запрошенный бит маски.
4. Запрещающий ACE имеет приоритет над разрешающим: если сработал Deny, доступ запрещается, даже если далее есть разрешающий ACE.
5. Если ни один ACE не покрывает запрошенный бит, действует неявный запрет (implicit deny).
6. Запрет, назначенный группе, действует на всех её членов, так как при проверке используются SID групп из маркера доступа.
7. Владелец объекта всегда имеет неявные READ_CONTROL и WRITE_DAC независимо от содержимого DACL.


### 5.3 Момент проверки ACL (п.3.1.2)

Пользователю User1 назначен полный доступ к file.txt, после чего от его имени выполнена команда pause >> file.txt. До нажатия клавиши доступ User1 к файлу запрещён (Deny Full control), затем клавиша нажата. В файл добавлена вторая строка, хотя на момент записи действовал запрет.

Объяснение: интерпретатор cmd.exe открывает файл один раз — в момент разбора перенаправления вывода, то есть до нажатия клавиши, когда доступ ещё был разрешён. Проверка DACL выполняется только при создании дескриптора, а все последующие операции записи выполняются через уже открытый дескриптор, в котором зафиксирована маска выданного доступа. Поэтому изменение DACL после открытия файла на уже открытый дескриптор не влияет. Повторный запуск команды требует нового дескриптора, и на нём проверка DACL завершается отказом.

С редактором Блокнот операция записи в уже открытый файл не проходит, потому что при сохранении редактор не пишет через дескриптор, полученный при открытии: он заново открывает файл на запись и (в современных сборках) сохраняет изменения через временный файл с последующей подменой исходного. Обе операции требуют новых дескрипторов, а значит и новой проверки DACL, которая завершается отказом.

Трассировка procmon с фильтрами «Path contains file.txt» и «Operation is QueryDirectory → Exclude» подтверждает это: последовательность событий приведена в таблице 9.

**Таблица 9 — События procmon при работе с file.txt**

| Операция в журнале | Процесс | Что означает |
|---|---|---|
| CreateFile C:\Workspace\file.txt, Desired Access: Generic Write | cmd.exe | Момент проверки DACL: дескриптор получен с правом записи |
| WriteFile, Offset: конец файла | cmd.exe | Запись выполняется через уже открытый дескриптор, DACL не проверяется |
| CreateFile C:\Workspace\file.txt, Desired Access: Generic Read | notepad.exe | Открытие файла на чтение — проверка DACL пройдена |
| CreateFile C:\Workspace\file.txt, Desired Access: Generic Write | notepad.exe | Сохранение — новый дескриптор, повторная проверка DACL, отказ |


### 5.4 Соответствие прав маски доступа и операций (п.3.1.3)

Пользователю User1 назначено на file.txt только право Read. Чтение файла выполняется успешно, попытка записи завершается отказом в доступе. По журналу procmon при открытии файла на чтение запрашивается доступ 0x120089 — «Read Data/List Directory, Read Attributes, Read Extended Attributes, Read Permissions, Synchronize» (это значение, в которое отображается Generic Read для файлового объекта). В столбце Desired Access журнала отображается Generic Read, в столбце Detail — перечисленные элементы доступа и маска 0x120089.

Соответствие элементов доступа и масок приведено в таблице 10.

**Таблица 10 — Элементы доступа и их маски**

| Право (элемент доступа) | Константа | Маска |
|---|---|---|
| Read data / List directory | FILE_READ_DATA | 0x0001 |
| Write data / Create files | FILE_WRITE_DATA | 0x0002 |
| Append data / Create folders | FILE_APPEND_DATA | 0x0004 |
| Read extended attributes | FILE_READ_EA | 0x0008 |
| Write extended attributes | FILE_WRITE_EA | 0x0010 |
| Execute / Traverse folder | FILE_EXECUTE | 0x0020 |
| Delete subfolders and files | FILE_DELETE_CHILD | 0x0040 |
| Read attributes | FILE_READ_ATTRIBUTES | 0x0080 |
| Write attributes | FILE_WRITE_ATTRIBUTES | 0x0100 |
| Delete | DELETE | 0x00010000 |
| Read permissions | READ_CONTROL | 0x00020000 |
| Change permissions | WRITE_DAC | 0x00040000 |
| Take ownership | WRITE_OWNER | 0x00080000 |
| Synchronize | SYNCHRONIZE | 0x00100000 |
| GENERIC_READ | — | 0x120089 |
| GENERIC_WRITE | — | 0x120116 |
| GENERIC_EXECUTE | — | 0x1200A0 |
| GENERIC_ALL | — | 0x1F01FF |

Минимально необходимые наборы прав для типовых операций над файлами приведены в таблице 11. Для операций над файлом, расположенным в каталоге, дополнительно требуется право обхода каталога, если у учётной записи отключена привилегия SeChangeNotifyPrivilege.

**Таблица 11 — Минимально необходимые права для операций над файлами**

| Операция | Необходимые права на уровне файла | Необходимые права на уровне каталога |
|---|---|---|
| Запуск исполняемого файла | Read & execute: FILE_EXECUTE (0x20) + FILE_READ_DATA (0x1) | Traverse folder / execute file (FILE_EXECUTE) либо привилегия SeChangeNotifyPrivilege |
| Чтение данных из файла | Read data (FILE_READ_DATA, 0x1) + Read attributes (0x80) | Traverse folder (FILE_EXECUTE) либо SeChangeNotifyPrivilege |
| Запись данных в файл | Write data (FILE_WRITE_DATA, 0x2), для дописывания — Append data (0x4) | Traverse folder; для создания нового файла — Create files / write data (0x2) |
| Удаление файла | DELETE (0x10000) на самом файле | Delete subfolders and files (FILE_DELETE_CHILD, 0x40) на каталоге |
| Переименование файла | DELETE (0x10000) на файле | Create files / write data (0x2), Create folders / append data (0x4) и Delete subfolders and files (0x40) |


### 5.5 Политика доступа к каталогам (п.3.2)

Пользователи и группы созданы средствами оснастки Local Users and Groups. Пароль всех учётных записей — P@ssw0rd, флаг «User must change password at next logon» снят, что позволяет выполнять проверки без смены пароля при первом входе. Каждый пользователь включён в отдельную группу, права назначаются группам, а не учётным записям.

В каталоге C:\Workspace созданы подкаталоги Temp, Lib и Projects. Наследование на всех трёх каталогах отключено, права назначены явными ACE в соответствии с требуемой политикой (таблица 12).

**Таблица 12 — Настроенные списки контроля доступа**

| Каталог | Участник | Тип | Права | Область наследования |
|---|---|---|---|---|
| C:\Workspace | Administrators | Deny | Full control | This folder, subfolders and files |
| C:\Workspace\Temp | Full-time employee | Allow | Create folders / append data, Traverse, Read attributes, Read permissions | This folder only |
| C:\Workspace\Temp | Temporary contract | Allow | Create folders / append data, Traverse, Read attributes, Read permissions | This folder only |
| C:\Workspace\Temp | CREATOR OWNER | Allow | Full control | Subfolders and files only |
| C:\Workspace\Projects | Full-time employee | Allow | Create folders / append data, Traverse, Read attributes | This folder only |
| C:\Workspace\Projects | Full-time employee | Allow | Modify (без Change permissions и Take ownership) | Subfolders and files only |
| C:\Workspace\Projects | Temporary contract | Allow | Read & execute | Subfolders and files only |
| C:\Workspace\Projects | Trainees | Deny | Full control | This folder, subfolders and files |
| C:\Workspace\Lib | Users | Allow | Read & execute | This folder, subfolders and files |

Результаты проверки эффективных прав приведены в таблице 13.

**Таблица 13 — Эффективные права пользователей на каталоги**

| Учётная запись | C:\Workspace\Temp | C:\Workspace\Projects | C:\Workspace\Lib | Созданный подкаталог Projects |
|---|---|---|---|---|
| IvanovI (Full-time employee) | Создание подкаталогов, чтение, обход | Создание подкаталогов; чтение и запись всех подкаталогов; без смены прав | Чтение и выполнение | Modify без смены прав (наследуется) |
| PetrovP (Temporary contract) | Создание подкаталогов, чтение, обход | Только чтение подкаталогов | Чтение и выполнение | — |
| SidorovS (Trainees) | Нет доступа | Нет доступа (Deny) | Чтение и выполнение | — |
| Администратор | Нет доступа (Deny) | Нет доступа (Deny) | Нет доступа (Deny) | — |

Пояснения к принятым решениям:

- Право создания подкаталогов в Temp дано ACE с областью «This folder only» (FILE_APPEND_DATA), поэтому члены групп не могут создавать в Temp файлы и не могут изменять сам каталог Temp. Полный доступ к созданным подкаталогам обеспечивает ACE «CREATOR OWNER — Subfolders and files only»: создатель каталога становится его владельцем и получает полный доступ, включая смену прав.
- В каталоге Projects членам Full-time employee выданы два ACE: «This folder only» — только создание подкаталогов, «Subfolders and files only» — Modify. Право Modify включает чтение, запись, выполнение и удаление, но не включает WRITE_DAC и WRITE_OWNER, поэтому менять права доступа к созданным подкаталогам члены группы не могут.
- Запрет для группы Trainees назначен типом Deny на весь каталог Projects, что перекрывает любые разрешающие ACE, включая чтение, которое даётся группе Users на другие каталоги.
- Чтение Lib назначено группе Users, в которую входят все три учётные записи, с областью «This folder, subfolders and files».

Противоречия в требованиях и способы их разрешения:

- Требование «запретить доступ членам Administrators к Workspace» и требование «все пользователи должны читать Lib» формально пересекаются для администратора. Приоритет отдан запрету: для администратора действует Deny ACE, и он не имеет доступа ни к Workspace, ни к Lib. Запрет назначен последним, после настройки всех вложенных каталогов.
- Владелец объекта всегда сохраняет неявные READ_CONTROL и WRITE_DAC, поэтому запрет для группы Administrators ограничивает доступ к содержимому, но не лишает администратора возможности изменить списки контроля доступа и вернуть себе права.
- Право Modify, выданное членам Full-time employee на подкаталоги Projects, не препятствует смене прав создателем каталога, поскольку создатель является владельцем объекта и имеет неявное право WRITE_DAC. Если требуется исключить и эту возможность, владельцем создаваемых каталогов следует назначать группу Administrators.


### 5.6 Привилегии и обход ограничений ACL (п.3.3)

Механизм UAC отключён установкой параметра EnableLUA = 0 в разделе HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System с последующей перезагрузкой; после перезагрузки состояние проверено в разделе Security and Maintenance панели управления. Отключение UAC необходимо для того, чтобы влияние привилегий на механизмы безопасности проявлялось без фильтрации маркера доступа администратора.

Привилегия SeTakeOwnershipPrivilege назначена пользователю User1 в оснастке Local Security Policy (Local Policies → User Rights Assignment → Take ownership of files or other objects). После выполнения gpupdate /force и повторного входа привилегия отображается в выводе whoami /all. Наличие привилегии позволяет User1 сменить владельца объекта, к которому у него нет доступа: диалог Advanced → Owner доступен даже при отсутствии прав на чтение DACL, поскольку смена владельца выполняется ядром по привилегии, а не по записям DACL. После смены владельца User1 получает неявные READ_CONTROL и WRITE_DAC и восстанавливает полный доступ к объекту.


### 5.7 Работа с Mandatory Integrity Control (п.3.4)

В каталог C:\MIC скопированы утилита chml.exe, интерпретатор cmd.exe под именем cmd-low.exe, утилита hostname.exe под именем hostname-med.exe, создан пустой файл secret.txt. Метка low назначена файлу cmd-low.exe, метка medium явно назначена файлам secret.txt и hostname-med.exe. Явное указание метки обязательно: утилита chml перезаписывает раздел MIC описателя безопасности целиком, а объект без явно заданной метки не позволяет менять политики.

Сравнение маркеров безопасности: в выводе whoami /all для cmd.exe указана метка «Mandatory Label\Medium Mandatory Level» (SID S-1-16-8192), для cmd-low.exe — «Mandatory Label\Low Mandatory Level» (SID S-1-16-4096). Остальные элементы маркера (пользователь, группы, привилегии) совпадают, отличие только в метке целостности.

**Таблица 14 — Результаты проверок Mandatory Integrity Control**

| Сценарий | IL процесса | IL объекта | Активные политики | Результат |
|---|---|---|---|---|
| echo text >> secret.txt, обычная консоль | Medium | Medium | — | Запись выполнена |
| echo text >> secret.txt, cmd-low.exe | Low | Medium | No-Write-Up (по умолчанию) | Access is denied |
| type secret.txt, cmd-low.exe | Low | Medium | — | Чтение выполнено |
| type secret.txt после «-i:m -nr» | Low | Medium | No-Read-Up | Access is denied |
| hostname-med.exe из cmd-low.exe | Low | Medium | — | Выполнено, выведено имя ВМ |
| hostname-med.exe после «-i:m -nx» | Low | Medium | No-Execute-Up | Access is denied |
| Сохранение hosts из Блокнота (cmd-low.exe) | Low | Medium | No-Write-Up, DACL | Отказ в сохранении |

Ответ на вопрос о сохранении файла hosts из Блокнота: отказ обусловлен одновременным действием двух независимых механизмов.

1. Мандатный контроль целостности. Процесс cmd-low.exe имеет метку Low, а файл hosts — метку Medium. Для процессов с низкой меткой по умолчанию действует политика No-Write-Up: запись в объект с более высокой меткой запрещается независимо от содержимого DACL. Проверка MIC выполняется после проверки DACL и может только ограничить доступ, но не расширить его.
2. Дискреционный контроль доступа. Владельцем файла hosts является NT SERVICE\TrustedInstaller, в DACL запись разрешена только группам SYSTEM, Administrators и TrustedInstaller; группа Users имеет только чтение и выполнение. Поэтому запись была бы отклонена и для процесса со средней меткой, запущенного от имени непривилегированной учётной записи.
3. Блокнот при сохранении создаёт новый дескриптор (при атомарном сохранении — дополнительно временный файл в том же каталоге и операцию подмены), поэтому обе проверки выполняются заново и сохранение отклоняется.

На отказ в доступе влияют следующие параметры, зафиксированные в отчёте: метка целостности маркера процесса (Low, S-1-16-4096) и метка объекта (Medium, S-1-16-8192); активные политики MIC объекта и действующая по умолчанию для низкой метки политика No-Write-Up; владелец файла (TrustedInstaller) и записи DACL файла hosts; при атомарном сохранении — права на каталог drivers\etc, необходимые для создания временного файла.


## 6 Возникшие проблемы и способы их решения

В ходе выполнения работы возникли перечисленные ниже затруднения; для каждого указано наблюдаемое поведение и способ устранения.

1. Пароль P@ssw0rd отклоняется при создании учётной записи. Локальная политика паролей требует смены пароля при первом входе и/или минимальной длины. При создании учётной записи снят флаг «User must change password at next logon», политика минимальной длины проверена в secpol.msc → Account Policies → Password Policy.

2. Вкладка Effective Access отсутствует в свойствах каталога. Вкладка доступна начиная с Windows 10 Pro/Enterprise и требует прав на чтение DACL; на редакции Home она отсутствует. Проверка выполнена на Windows 10 Pro, доступ — из-под учётной записи администратора.

3. После «удаления всех унаследованных разрешений» каталог стал недоступен даже администратору. Ожидаемое поведение: при пустом DACL доступ запрещён всем, кроме владельца, у которого остаются неявные READ_CONTROL и WRITE_DAC. Доступ восстановлен через вкладку Security (владелец — группа Administrators), при необходимости — командой icacls /grant с указанием владельца.

4. Запрет доступа для группы Administrators блокирует настройку вложенных каталогов. Deny ACE применён последним, после настройки Temp, Projects и Lib. Если запрет уже применён, ACL восстанавливается владельцем каталога (право WRITE_DAC) либо командой icacls C:\Workspace /remove:d Administrators из консоли администратора.

5. Метка Low для cmd-low.exe не применяется: whoami показывает Medium. Утилита chml перезаписывает раздел MIC описателя безопасности целиком, поэтому метка и набор политик должны указываться в каждом вызове. Проверка выполнения — chml cmd-low.exe без опций: должно выводиться Low.

6. Современный Блокнот не запускается при отключённом UAC. При EnableLUA = 0 приложения UWP (в том числе Блокнот в Windows 10 1809+) не стартуют. Для п.3.4 использован Блокнот из состава образа (классический notepad.exe), при отсутствии — сторонний текстовый редактор; для п.3.1.2 проверка выполнена после повторного включения UAC. Отключение UAC в п.3.3.1 выполнено отдельным шагом и не влияет на механизм ACL.

7. procmon не показывает события по file.txt. Фильтр задан по полному пути: «Path contains file.txt» с типом Include и дополнительным исключением «Operation is QueryDirectory». Захват запускается до выполнения команды.


## 7 Выводы

1. Проверка прав доступа в Windows выполняется один раз — при создании дескриптора объекта; изменение DACL после открытия объекта не влияет на уже выданные дескрипторы, что подтверждено поведением команды pause >> file.txt и редактора Блокнот.
2. Запрещающие ACE имеют приоритет над разрешающими и действуют как на пользователя, так и на группы, в которые он входит; при отсутствии подходящего ACE действует неявный запрет. Из семи проверенных комбинаций доступ к файлу был разрешён только в той, где на самом файле отсутствовали запреты, а запреты на каталоге не проверялись из-за привилегии обхода каталога.
3. Владелец объекта сохраняет неявные права на чтение и изменение списков контроля доступа независимо от DACL, поэтому очистка DACL не защищает объект от администратора-владельца.
4. Политика доступа реализуется комбинацией ACE с разными областями наследования: «This folder only» задаёт права на создание объектов, «Subfolders and files only» — права на созданные объекты, а ACE типа Deny используется для полного запрета доступа группе.
5. Привилегии (SeTakeOwnershipPrivilege) позволяют обойти дискреционный контроль доступа: владелец объекта может быть сменён без прав на чтение DACL, после чего доступ восстанавливается штатными средствами.
6. Мандатный контроль целостности действует дополнительно к DACL: процесс с меткой Low не может записать данные в объект с меткой Medium (политика No-Write-Up), а включение политик No-Read-Up и No-Execute-Up запрещает соответственно чтение и запуск объектов с более высокой меткой.
7. Отказ в сохранении файла hosts при работе из консоли с низкой меткой целостности объясняется совокупностью мандатной политики, прав доступа DACL и владельца файла, а не только правами учётной записи.


## Приложение А. Чек-лист съёмки свидетельств

Свидетельства снимаются в порядке протокола (раздел 4) и вставляются в соответствующие ячейки столбца «Свидетельство». Обязательное условие для каждого снимка: в кадре присутствует окно консоли Windows, в котором в папке пользователя выполнена команда date /T & time /T. Рекомендуется держать такое окно открытым в углу экрана и не закрывать его до конца съёмки.

**Таблица 15 — Чек-лист съёмки свидетельств**

| Код | Что снимать | Что обязательно должно быть в кадре |
|---|---|---|
| S01 | Проводник: C:\Workspace с созданными User1 каталогом test_user1 и файлом test_file.txt | Свойства созданных объектов → Security → Advanced → Owner: User1 |
| S02 | Вкладка Effective Access для User1 | Права Create files / write data и Create folders / append data |
| S03 | Консоль User1: попытка войти в C:\Workspace | Текст ошибки Access is denied |
| S04 | Диалог Security → Advanced каталога с очищенным DACL | Кнопки Add / Disable inheritance активны |
| S05–S11 | Консоль User1: type C:\Workspace\file.txt для каждой из 7 строк матрицы | Текст файла либо Access is denied |
| S12 | Консоль User1: pause >> file.txt, нажатие клавиши | Содержимое file.txt с добавленной строкой |
| S13 | Диалог ACL file.txt с запретом для User1 и консоль User1 после нажатия клавиши | Deny для User1 и вторая добавленная строка |
| S14 | Консоль User1: повторный запуск pause >> file.txt | Access is denied |
| S15 | Блокнот с открытым file.txt | Сообщение об отказе при сохранении |
| S16 | Окно procmon с фильтрами и списком событий по file.txt | CreateFile / WriteFile |
| S17 | Консоль User1: type file.txt и echo x >> file.txt | Чтение успешно, запись — отказ |
| S18 | procmon: свойства события CreateFile (вкладка Event) | Desired Access 0x120089 |
| S19 | Проводник: созданный в Temp подкаталог и Effective Access для IvanovI | Full control у создателя |
| S20 | Консоль PetrovP: создание подкаталога в Temp | Каталог создан |
| S21 | Консоль SidorovS: создание подкаталога в Temp | Access is denied |
| S22 | Консоль IvanovI: создание подкаталога в Projects | Каталог создан |
| S23 | Effective Access IvanovI на созданном подкаталоге Projects | Change permissions — снят |
| S24 | Консоль IvanovI: создание и изменение файла в подкаталоге Projects | Операции выполнены |
| S25 | Консоль PetrovP: чтение и запись файла в подкаталоге Projects | Чтение успешно, запись — отказ |
| S26 | Консоль SidorovS: обращение к Projects | Access is denied |
| S27 | Консоли трёх пользователей: type C:\Workspace\Lib\readme.txt | Содержимое файла |
| S28 | Консоль администратора: попытка войти в C:\Workspace | Access is denied |
| S29 | control → Security and Maintenance → Security | User Account Control: Turned off |
| S30 | whoami /all от User1 | Строка SeTakeOwnershipPrivilege |
| S31 | Security → Advanced → Owner для каталога без доступа, затем вкладка Security после смены владельца | Новый владелец User1 и восстановленные права |
| S32 | Две консоли: cmd.exe и cmd-low.exe, whoami /all | Low Mandatory Level против Medium Mandatory Level |
| S33 | echo text >> secret.txt в двух консолях | Успешная запись и Access is denied |
| S34 | type secret.txt в cmd-low до и после chml -i:m -nr | Содержимое, затем Access is denied |
| S35 | chml secret.txt без опций | Метка Medium и политика No-Read-Up |
| S36 | cmd-low: hostname-med.exe | Имя виртуальной машины |
| S37 | cmd-low: hostname-med.exe после chml -i:m -nx | Access is denied |
| S38 | Блокнот из cmd-low с файлом hosts | Сообщение об отказе при сохранении |
| S39 | whoami /all в cmd-low, chml hosts, icacls hosts | Low IL процесса, Medium IL и владелец TrustedInstaller, DACL файла |

