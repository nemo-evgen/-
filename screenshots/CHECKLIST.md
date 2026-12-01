# Чек-лист съёмки свидетельств — лабораторная работа № 2

Файлы снимков сохраняются в эту папку под именами `S01.png`, `S02.png`, … `S39.png`
(именно на такие имена ссылаются протокол в отчёте и Markdown-версия).
Формат — PNG, ширина кадра не менее 1000 px, читаемый текст команд и сообщений.

## Обязательное условие для каждого снимка

На снимке должно присутствовать **окно консоли Windows** (cmd.exe), в котором в папке
пользователя выполнена команда:

```bat
cd %USERPROFILE%
date /T & time /T
```

Рекомендация: открыть такое окно один раз, расположить его в углу экрана и не закрывать
до конца съёмки — тогда требование выполняется автоматически на всех снимках.
Для проверок из-под другого пользователя (`runas /user:User1 cmd`) окно консоли открывается
в его сеансе, и команда `date /T & time /T` выполняется уже там.

## Список снимков

| Код | Что снимать | Что обязательно должно быть в кадре | Проверяемое утверждение |
|---|---|---|---|
| **S01** | Проводник: C:\Workspace с созданными User1 каталогом test_user1 и файлом test_file.txt | Свойства созданных объектов → Security → Advanced → Owner: User1 | Пользователь User1 создаёт в C:\Workspace каталог test_user1 и файл через «echo text > test_file.txt» |
| **S02** | Вкладка Effective Access для User1 | Права Create files / write data и Create folders / append data | Вкладка Effective Access каталога C:\Workspace для User1 («View effective access») |
| **S03** | Консоль User1: попытка войти в C:\Workspace | Текст ошибки Access is denied | После отключения наследования и удаления всех унаследованных ACE — вход User1 в C:\Workspace |
| **S04** | Диалог Security → Advanced каталога с очищенным DACL | Кнопки Add / Disable inheritance активны | Администратор (владелец каталога) открывает Security → Advanced каталога с очищенным DACL |
| **S05** | Консоль User1: type C:\Workspace\file.txt (строка 1 матрицы, таблица 8) | — | Строка 1 матрицы: каталог Deny/Deny, файл Deny/Allow — чтение file.txt пользователем User1 |
| **S06** | Консоль User1: type C:\Workspace\file.txt (строка 2 матрицы, таблица 8) | — | Строка 2 матрицы: каталог Deny/Deny, файл Allow/Deny — чтение file.txt |
| **S07** | Консоль User1: type C:\Workspace\file.txt (строка 3 матрицы, таблица 8) | — | Строка 3 матрицы: каталог Deny/Deny, файл Allow/Allow — чтение file.txt |
| **S08** | Консоль User1: type C:\Workspace\file.txt (строка 4 матрицы, таблица 8) | — | Строка 4 матрицы: каталог Deny/Allow, файл Deny/Deny — чтение file.txt |
| **S09** | Консоль User1: type C:\Workspace\file.txt (строка 5 матрицы, таблица 8) | — | Строка 5 матрицы: каталог Deny/Allow, файл Deny/Allow — чтение file.txt |
| **S10** | Консоль User1: type C:\Workspace\file.txt (строка 6 матрицы, таблица 8) | — | Строка 6 матрицы: каталог Deny/Allow, файл Allow/Deny — чтение file.txt |
| **S11** | Консоль User1: type C:\Workspace\file.txt (строка 7 матрицы, таблица 8) | — | Строка 7 матрицы: каталог Allow/Allow, файл Deny/Deny — чтение file.txt |
| **S12** | Консоль User1: pause >> file.txt, нажатие клавиши | Содержимое file.txt с добавленной строкой | От имени User1 (полный доступ к file.txt) выполнена команда «pause >> file.txt», нажата клавиша |
| **S13** | Диалог ACL file.txt с запретом для User1 и консоль User1 после нажатия клавиши | Deny для User1 и вторая добавленная строка | До нажатия клавиши доступ User1 к file.txt запрещён (Deny Full control), после чего клавиша нажата |
| **S14** | Консоль User1: повторный запуск pause >> file.txt | Access is denied | Повторный запуск «pause >> file.txt» от User1 после запрета |
| **S15** | Блокнот с открытым file.txt | Сообщение об отказе при сохранении | Блокнот открывает file.txt, доступ User1 к файлу запрещается, выполняется сохранение изменений |
| **S16** | Окно procmon с фильтрами и списком событий по file.txt | CreateFile / WriteFile | Трассировка procmon для обращений к file.txt (команда pause и Блокнот), фильтры «Path contains file.txt», «Operation is QueryDirectory → Exclude» |
| **S17** | Консоль User1: type file.txt и echo x >> file.txt | Чтение успешно, запись — отказ | User1 имеет на file.txt только Read: чтение («type file.txt») и запись («echo x >> file.txt») |
| **S18** | procmon: свойства события CreateFile (вкладка Event) | Desired Access 0x120089 | procmon: событие CreateFile при открытии file.txt на чтение |
| **S19** | Проводник: созданный в Temp подкаталог и Effective Access для IvanovI | Full control у создателя | IvanovI создаёт подкаталог в C:\Workspace\Temp и проверяет Effective Access на созданном каталоге |
| **S20** | Консоль PetrovP: создание подкаталога в Temp | Каталог создан | PetrovP создаёт подкаталог в C:\Workspace\Temp |
| **S21** | Консоль SidorovS: создание подкаталога в Temp | Access is denied | SidorovS пытается создать подкаталог в C:\Workspace\Temp |
| **S22** | Консоль IvanovI: создание подкаталога в Projects | Каталог создан | IvanovI создаёт подкаталог в C:\Workspace\Projects |
| **S23** | Effective Access IvanovI на созданном подкаталоге Projects | Change permissions — снят | Effective Access пользователя IvanovI на созданном подкаталоге Projects |
| **S24** | Консоль IvanovI: создание и изменение файла в подкаталоге Projects | Операции выполнены | IvanovI создаёт и изменяет файл в подкаталоге Projects |
| **S25** | Консоль PetrovP: чтение и запись файла в подкаталоге Projects | Чтение успешно, запись — отказ | PetrovP открывает на чтение и на запись файл в подкаталоге Projects |
| **S26** | Консоль SidorovS: обращение к Projects | Access is denied | SidorovS обращается к C:\Workspace\Projects и его подкаталогам |
| **S27** | Консоли трёх пользователей: type C:\Workspace\Lib\readme.txt | Содержимое файла | IvanovI, PetrovP и SidorovS читают содержимое C:\Workspace\Lib |
| **S28** | Консоль администратора: попытка войти в C:\Workspace | Access is denied | Администратор обращается к C:\Workspace |
| **S29** | control → Security and Maintenance → Security | User Account Control: Turned off | Состояние UAC после установки EnableLUA = 0 и перезагрузки |
| **S30** | whoami /all от User1 | Строка SeTakeOwnershipPrivilege | От имени User1 выполнена команда «whoami /all» |
| **S31** | Security → Advanced → Owner для каталога без доступа, затем вкладка Security после смены владельца | Новый владелец User1 и восстановленные права | User1 открывает Security → Advanced каталога, к которому у него нет доступа, меняет владельца на себя и восстанавливает полный доступ |
| **S32** | Две консоли: cmd.exe и cmd-low.exe, whoami /all | Low Mandatory Level против Medium Mandatory Level | Сравнение маркеров безопасности: «whoami /all» в cmd.exe и в cmd-low.exe |
| **S33** | echo text >> secret.txt в двух консолях | Успешная запись и Access is denied | Команда «echo text >> secret.txt» в обычной консоли и в консоли cmd-low.exe |
| **S34** | type secret.txt в cmd-low до и после chml -i:m -nr | Содержимое, затем Access is denied | Чтение «type secret.txt» в консоли cmd-low до и после «chml secret.txt -i:m -nr» |
| **S35** | chml secret.txt без опций | Метка Medium и политика No-Read-Up | Вывод утилиты chml для secret.txt (без опций) |
| **S36** | cmd-low: hostname-med.exe | Имя виртуальной машины | Запуск hostname-med.exe из консоли cmd-low.exe до включения политики No-Execute-Up |
| **S37** | cmd-low: hostname-med.exe после chml -i:m -nx | Access is denied | Запуск hostname-med.exe из cmd-low.exe после «chml hostname-med.exe -i:m -nx» |
| **S38** | Блокнот из cmd-low с файлом hosts | Сообщение об отказе при сохранении | Из консоли cmd-low.exe запущен notepad.exe, открыт %WINDIR%\System32\drivers\etc\hosts, внесены изменения и выполнено сохранение |
| **S39** | whoami /all в cmd-low, chml hosts, icacls hosts | Low IL процесса, Medium IL и владелец TrustedInstaller, DACL файла | Параметры, влияющие на отказ в доступе к hosts: «whoami /all» в cmd-low, «chml hosts», «icacls hosts» |

## Порядок работы

1. Снимки делаются в порядке протокола (раздел 4 отчёта) сразу после выполнения проверки.
2. Готовые файлы вставляются в столбец «Свидетельство» таблицы 5 отчёта вместо рамок
   `[ скриншот Sxx ]` (в DOCX — через «Вставка → Рисунки», ширина — по ширине ячейки).
3. Если фактический результат отличается от ожидаемого — фиксируется фактический результат
   и причина расхождения, а не подгоняется снимок.
4. После заполнения протокола проверяется, что на каждом снимке есть окно консоли
   с датой и временем.
