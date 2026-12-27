# ЛР3, новый прогон: журнал фактических результатов

ВМ: `DESKTOP-ARUTQV7`, VMware Workstation Pro 26H1u1 (26.0.1.25688693), файл `Win10.vmx`, Windows 10 Pro N for Workstations, build 18362, x64.
Снимок ВМ создан до этапа 4 (подтверждено пользователем).

## Хронология (дата 12/27/2026, время по консоли ВМ)

| Время | Действие | Результат | Снимок |
|---|---|---|---|
| — | Этап 0: whoami, systeminfo, Confirm-SecureBootUEFI, Win32_DeviceGuard | Secure Boot True; VBS status 1, configured {2}, running {0}; HVCI не запущена | E01.png |
| 20:24 | Этап 1: mimidrv.sys (копия unsign) → `sc start` | NotSigned; `[SC] StartService FAILED 577` | E02.png |
| 20:24 | Этап 1: журнал Security, событие 5038 (8:24:09 PM) | «image hash of a file is not valid» | E03.png |
| — | Этап 2 со старым KDU 1.5.0 (`C:\Utils\KDU`): `-dse 0` | Provider (null), resource id 0 not found; FAIL | E04a_kdu_v1_5_0_fail.png |
| 20:59 | Этап 2 с KDU 1.5.1 (`C:\Utils\kdu_v1.5.1`): `-dse 0` | DSE flags 6 → 0; `Write result verification succeeded`; PASS | E04_kdu_v1_5_1_dse.png |
| 20:59 | Этап 2: `mimikatz !+` / `!-` | `service started`, затем `service stopped`, `service removed` | E05_E06_mimikatz.png |
| 21:06 | Проверка после перезагрузки: `sc start mimidrv` | 1060 (служба удалена `!-`, ожидаемо) | E05b_sc_start_1060_after_mimikatz.png |
| 21:06 | Проверка после перезагрузки: `mimikatz !+` с неподписанным файлом | `ERROR kull_m_service_install ; StartService (0x00000241)` = 577, загрузка отклонена | E05c_mimikatz_plus_577.png |
| 21:09–21:14 | Этап 3: копия mimidrv_sign.sys в mimidrv.sys; Get-AuthenticodeSignature | `UnknownError`, «A certificate was explicitly revoked by its issuer» | E07_signature_mimidrv_sign.png |
| 21:14 | Этап 3: `mimikatz !+` / `!-` с подписанным (отозванным) файлом | `service started`, затем `service stopped`, `service removed` — драйвер ЗАГРУЗИЛСЯ | E08_E09_mimikatz_signed.png |
| 21:11:06 | Журнал Security, событие 5038 для mimidrv.sys | Есть запись о неподписанном файле до этапа 3 | E03b_event_5038_21-11-06.png |
| 21:14 | Поздний журнал: 5379, без блокировки после 21:11:06 | Блокировки подписанного драйвера не зафиксировано | E03b_event_5038_21-11-06.png |

## Этап 4 (VBS/HVCI) — не выполнен полностью

- Версия VMware и «About»: E00_vmware_version.png.
- Настройки ВМ до изменений: Processors — VT-x/EPT выключена; Options → Advanced — «Enable VBS» выключена (E10a, E10b).
- Попытка включить VBS: VT-x/EPT включена автоматически (VMware сообщает, что VBS включает VT-x/EPT, UEFI, secure boot, IOMMU) (E12a, E12b).
- Запуск ВМ: `Feature 'hv.capable' was 0, but must be at least 0x1` — FAIL, ВМ не стартовала (E11).
- Запуск после включения VBS: Automatic Repair, «Your PC did not start correctly» — FAIL загрузки (E12c).
- SrtTrail.txt: повреждённый загрузочный файл. Какой именно файл вызвал сбой, не установлено.
- Восстановление загрузки гостя: откат на снимок, созданный до этапа 4 (подтверждено пользователем).
- Состояние VBS в VMware на момент фиксации: выключена (HVCI Off).
- Проверки App Control с HVCI Off: по ответу пользователя пока не запускались. Ранее в переписке упоминалось иное, это нужно уточнить перед записью в отчёт.
- Проверка `kdu -dse 0` при активной HVCI НЕ ВЫПОЛНЕНА. Ожидаемый результат по плану: `Abort: selected provider does not support HVCI`.
- Снимки `msinfo32` (VBS running) и gpedit НЕ получены.

- 21:55 (E13pre2_drivers_folder_old_xml.png): `C:\Lab3\policies\drivers` уже содержит файлы от 12/09/2026: `Lab3-Drivers.xml` (12:18 PM), `Lab3-Drivers-old.xml` (10:56 AM), `Lab3-UserMode.xml` (12:33 PM). Это остатки прошлого прогона, новым прогоном не считаются. Пока `Lab3-Drivers.xml` есть, скрипт этапа 5 пропускает шаги мастера и взял бы старую политику. Перед созданием новой политики файлы переносятся в архив `C:\Lab3\policies\old_run_2026-12-09`.

- 22:00–22:01 Мастер App Control Wizard (E13 `E13_wizard_policy_type.png`, E14/E15 `E14E15_wizard_policy_rules.png`, E16 `E16_wizard_file_rules.png`):
  - Policy Type: Multiple Policy Format + Base Policy — как в плане.
  - Policy Rules: Require WHQL и Boot Audit on Failure включены, Audit Mode выключен, как в плане. НО «Update Policy without Rebooting» (Option 16) было включено по умолчанию шаблона, хотя пользователь выбрал «Нет». Также по умолчанию включены Allow Supplemental Policies, Unsigned System Integrity Policy, Treat Revoked as Unsigned, Advanced Boot Options Menu.
  - File Rules: «Merge with Recommended User Mode Block Rules» включено, «Merge with Recommended Kernel Block Rules» ВЫКЛЮЧЕНО. По плану E16 нужно включить kernel-правила.
  - Сохранён `C:\Lab3\policies\drivers\Lab3-Drivers.xml` 129 501 байт, 10:01 PM. Это неверная версия (Option 16 вероятно включена, kernel-правила не добавлены).
  - Старый `Lab3-Drivers.xml` от 12/09 (541 655 байт) перезаписан при сохранении: перенос в архив не выполнен. Копии в репозитории нет. Это потеря артефакта прошлого прогона, новым прогоном он не считается.
  - В папке осталось `Lab3-Drivers-old.xml` и `Lab3-UserMode.xml` (12/09) — перенос в архив тоже не выполнен.
- Решение: неверную версию переименовать в `Lab3-Drivers_try1_...xml` и пересоздать политику с Option 16 выключенной и kernel-правилами включёнными. Для E14 (шаблон и имя) кадр не снят — снять при повторе.

- 22:06–22:07: перенос выполнен. `Lab3-Drivers-old.xml` и `Lab3-UserMode.xml` (12/09) перемещены в `C:\Lab3\policies\old_run_2026-12-09\`. Файл `Lab3-Drivers.xml` переименован в `Lab3-Drivers_try1_opt16_on_no_kernel.xml`.
  - Размер и время файла не совпадают с версией 22:01 (129 501 байт). Текущий файл: 659 374 байт, изменён 22:06. Значит, политика была пересохранена в 22:06, и это не та версия, которую видели на скриншотах. Откуда эта версия, не подтверждено.
  - `findstr /I "Update Policy"` дал широкий вывод: пробел в findstr работает как «или», поэтому совпали строки с любым из слов. Точная строка «Enabled:Update Policy No Reboot» в списке Option не найдена. Значит, Option 16 в этом файле, вероятно, выключена, но проверка неточная.
  - Kernel-правила по этому выводу не проверяются. Нужен кадр File Rules на момент сохранения.
- Решение: чистый повтор мастера (E14–E16) с Option 16 выключенной и kernel-правилами включёнными, сохранение в `Lab3-Drivers.xml`, проверка `findstr /C:"Update Policy No Reboot" Lab3-Drivers.xml` (ожидаем отсутствие строки).

- 22:10–22:11: `Lab3-Drivers.xml` (659 436 байт, PolicyID {F947366D-CA30-444B-B30D-135FD2CCA72B}) проверен:
  - Option 16 (Update Policy No Reboot) в файле нет (`findstr /C` пусто). Требование пользователя соблюдено.
  - Audit Mode не включён (строки Enabled:Audit Mode нет).
  - Требуемые: Required:WHQL, Enabled:Boot Audit On Failure. Включены по умолчанию: Unsigned System Integrity Policy, Advanced Boot Options Menu, Inherit Default Policy, Revoked Expired As Unsigned, Allow Supplemental Policies.
  - Kernel-правила: 2363 строк `<Deny ` в файле (версия 22:01 без kernel весила 129 КБ, поэтому kernel-правила, по-видимому, включены в версии 22:10).
  - ОТКЛОНЕНИЕ: `Enabled:UMCI` (User Mode Code Integrity) ВКЛЮЧЕНО. В плане этап 5 — политика для драйверов. Без режима аудита UMCI применяет политику к пользовательскому коду в принудительном режиме. Это затронет этап 6. На скриншоте 22:00 переключатель User Mode Code Integrity был выключен.
  - Файл `try1` отличается от 22:10 PolicyID и правилами (fc), значит это разные сохранения мастера.
- Решение: повтор мастера с выключенным User Mode Code Integrity; проверка `findstr /C:"Enabled:UMCI" Lab3-Drivers.xml` (ожидаем пусто).

- 22:37: версия 22:10 переименована в `Lab3-Drivers_try2_umci_on.xml` (659 436 байт, UMCI включён). Папка `drivers` содержит `Lab3-Drivers_try1_opt16_on_no_kernel.xml` и `Lab3-Drivers_try2_umci_on.xml`. Имени `Lab3-Drivers.xml` нет, мастер может сохранить новую версию без перезаписи. Далее — повтор мастера E14–E16 с выключенным UMCI.

- 22:37–22:41: повтор мастера (без UMCI). Кадры: E13 (Policy Type, Multiple Policy Format + Base Policy, 22:39), E14 (Default Windows Mode, имя Lab3-Drivers, путь C:\Lab3\policies\drivers\Lab3-Drivers.xml, 22:40), E15 (Policy Rules: Require WHQL вкл., Boot Audit on Failure вкл., Update Policy without Rebooting выкл., User Mode Code Integrity выкл., Audit Mode выкл.; Unsigned System Integrity Policy, Treat Revoked as Unsigned, Allow Supplemental Policies, Advanced Boot Options Menu — по умолчанию вкл.), E16 (File Rules: Merge with Recommended User Mode Block Rules вкл., Merge with Recommended Kernel Block Rules вкл.).
  - Сохранён `Lab3-Drivers.xml` 10:41 PM, 659 374 байт. Проверка: `Enabled:UMCI` — нет; `Update Policy No Reboot` — нет; `<Deny ` — 2363. Размер совпадает с try1 (22:06), возможно, содержимое близко; при необходимости сверить через fc.
  - Последняя консольная команда `date /T & time /T` в кадре проверки введена, но вывод не попал в кадр (в кадре видна только строка команды). Даты в кадрах мастера 10:37–10:41 есть.
- Следующий шаг: развернуть `Lab3-Drivers.xml` в CiPolicies\Active (через ConvertFrom-CIPolicy и копирование), записать результат WMI-обновления, перезагрузить ВМ, проверить блокировку mimikatz (E18).

- 22:45–22:46: PolicyID `Lab3-Drivers.xml` = {1AB9F8B5-6C35-470A-8A50-0FC703DAAF94}. Командлет ConvertFrom-CIPolicy (модуль ConfigCI) присутствует в системе, но при вызове выдал: «Device Guard is not available in this edition of Windows» (NotSupportedException). Бинарный `.cip` не создан, копирование в `CiPolicies\Active` не выполнено (файл не найден).
  - Тест WMI `PS_UpdateAndCompareCIPolicy.Update` вернул ReturnValue = 2. Но файла в `Active` не было, поэтому результат не является проверкой обновления политики без перезагрузки. Записываем как недействительный тест.
  - Вероятная причина: редакция Windows 10 Pro N for Workstations (E01). Форумные отчёты указывают на такое же поведение cmdlet на Home/Pro. Подтверждение редакции командой `DISM /Online /Get-CurrentEdition` не выполнено.
  - Этап 5 приостановлен: нет .cip для развёртывания.

- 22:47: `DISM /Online /Get-CurrentEdition` на ВМ: Current Edition = ProfessionalWorkstationN (Version 10.0.18362.1, Image 10.0.18362.476). `Get-WindowsEdition -Online` в той же PowerShell-сессии ВМ: ProfessionalWorkstationN. Редакция ВМ подтверждена, причина ошибки ConvertFrom-CIPolicy — вероятно, редакция.
  - Редакция хоста (Windows 11, Laptop_1) не проверена: вывод PowerShell относится к ВМ.

## Не выполнено / ожидает данных

- Этап 5 (WDAC, драйверы) — ЗАВЕРШЁН КАК НЕ ВЫПОЛНЕННЫЙ: политика XML готова (Lab3-Drivers.xml, PolicyID {1AB9F8B5-6C35-470A-8A50-0FC703DAAF94}), но .cip не собран из-за редакции ВМ (ProfessionalWorkstationN); развёртывания не было. Предпроверка 21:46 (E13pre_ci_active_empty_citool_missing.png): папка `CiPolicies\Active` пуста (0 файлов); `CiTool -lp` → «не распознано», CiTool.exe на этой сборке отсутствует. Команды CiTool из плана на ВМ не работают. Ждёт: наличие WDAC Wizard на ВМ.
  - 21:47: RefreshPolicy.exe отсутствует; класс WMI `root\Microsoft\Windows\CI\PS_UpdateAndCompareCIPolicy` доступен. Применение без перезагрузки — через `Invoke-CimMethod ... -MethodName Update -Arguments @{FilePath=...}`.
  - В `scripts3/lib.ps1` (функция Update-CiPolicy) добавлен резервный вызов WMI; перед этим — CiTool, затем RefreshPolicy.
  - Для применения без перезагрузки базовая политика должна иметь Rule Option 16 (Update Policy No Reboot); это нужно выставить в WDAC Wizard на шаге Advanced Options (E15).
- Этапы 6–8: не выполнены.
