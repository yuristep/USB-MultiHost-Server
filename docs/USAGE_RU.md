# 📖 OSS Multi-Host Server — руководство пользователя

🌐 **Язык:** [English](USAGE_EN.md) | **Русский**

**v1.1.0** · Companion: [OSS Multi-Host Client](https://github.com/yuristep/OSS-MultiHost-Client)

---

## Обзор

Пакет Server ставится на Windows-машину с физическим **USB HID**. Он:

1. опирается на **usbipd-win** (экспорт на **TCP 3240**);
2. запускает **`mux.py`**: один IMPORT устройств и приём нескольких клиентов USB/IP на **пуле портов**;
3. опционально поднимает **telemetry hub** на **TCP 3247**.

```
╔══════════════════════════════════════════════════════════════╗
║  OSS Multi-Host Server (USB-хост)                            ║
╠══════════════════════════════════════════════════════════════╣
║  usbipd-win  ················ :3240  (только upstream)       ║
║  mux.py      ················ :3245 (предпочт.) / 3248 / 3249║
║  telemetry   ················ :3247  (опционально)           ║
║  Ensure-MuxPort / Start-Mux / опциональный watchdog          ║
╚══════════════════════════════════════════════════════════════╝
            ▲ клиенты USB/IP (usbipw) с машин-потребителей
```

---

## Предварительные требования

| Компонент | Где взять | Как установить / настроить |
|-----------|-----------|----------------------------|
| Windows 10/11 x64 | — | Elevated PowerShell для установки / bind |
| usbipd-win | Пин **5.3.0** в `vendor\` (GPL-3.0) или [Releases](https://github.com/dorssel/usbipd-win/releases) / `winget install usbipd` | `Install-FromRepo.ps1` → `Install-UsbipdWin.ps1` (если нет `-SkipVendorDeps`); служба на **3240**; `usbipd list` |
| Python 3.10+ | [python.org](https://www.python.org/downloads/windows/), `winget install Python.Python.3.12` или embed → каталог `python\` | В PATH или рядом с mux; только stdlib (см. [`portable/README.md`](../portable/README.md)) |
| Firewall | — | Разрешить **3245/3248/3249** (и **3247**) только с доверенных клиентов |

Клиентский `usbipw` + VHCI: см. [Client USAGE](https://github.com/yuristep/OSS-MultiHost-Client/blob/main/docs/USAGE_RU.md) (не входит в Server).

---

## Установка

```powershell
# Из корня пакета (от администратора) — после установки usbipd-win + Python
.\installer\Install-FromRepo.ps1
```

Каталог по умолчанию: `C:\ProgramData\OSS-MultiHost-Server\` (плоская раскладка: `mux.py`, `config.json`, `ports.json` рядом со скриптами).

1. Отредактируйте посеянные примеры:

```powershell
cd C:\ProgramData\OSS-MultiHost-Server
notepad config.json
notepad ports.json
```

2. В `config.json` укажите **busid** для sharing. Серийники в git и в общих коммитимых конфигах не класть.
3. В `ports.json` задайте порядок `mux_ports` (по умолчанию **3245** первым).
4. Опционально: `.\Ensure-MuxPort.ps1` сообщает о конфликтах; `-Force` — только если нужно остановить чужой listener.

---

## Bind устройств (usbipd-win)

```powershell
usbipd list
usbipd bind --busid 1-6
```

Не открывайте **3240** в недоверенные сети, если mux вынесен на фронт LAN.

---

## Запуск mux

```powershell
cd C:\ProgramData\OSS-MultiHost-Server
.\Ensure-MuxPort.ps1
.\Start-Mux.bat               # или: python .\src\usbip_multihost\mux.py
```

Проверьте порт прослушивания (state-файл / лог). Предпочтительно **3245**.

Опционально: задача планировщика на автозапуск после `Ensure-MuxPort`.

---

## Attach на клиенте (кратко)

```powershell
cd C:\ProgramData\OSS-MultiHost-Client
.\Connect-MuxKeys.ps1 -Server <IP_USB_ХОСТА> -Busids 1-6
```

Клиент находит активный порт mux через `DEVLIST` по пулу. См. [USAGE_RU.md](https://github.com/yuristep/OSS-MultiHost-Client) клиента.

---

## Telemetry (опционально)

1. Запустите hub на USB-хосте ([TELEMETRY_RU.md](TELEMETRY_RU.md)).
2. Укажите агентам `hub_host` / порт **3247**.
3. Ожидаемые идентификаторы ключей — только в **локальных** профилях.

---

## Troubleshooting

| Симптом | Вероятная причина | Что сделать |
|---------|-------------------|-------------|
| Пустой `DEVLIST` на всех портах пула | Mux не слушает / неверный IP | `Ensure-MuxPort`, лог mux, firewall |
| Предпочтительный порт занят | Чужой процесс на **3245** | `Ensure-MuxPort`; отключить exclusive-брокеры на этом порту |
| HID в ОС есть, в приложении нет | Устаревший HID handle | Опциональный recycle процессов на клиенте |
| Upstream attach падает | Нет bind / не 3240 | `usbipd list`, bind, перезапуск usbipd |
| Клиенты спорят за exclusive import | Подключение к **3240** вместо mux | Клиентов — в пул mux, не в usbipd |

---

## Сосуществование

- Не отдавайте «сырой» **3240** тем же клиентам, что должны идти через mux.
- Не поднимайте другой USB/IP front-end на предпочтительном порту mux.
- Вендорные GUI USB/IP-хостинга для этого lab-пути **не обязательны**.

---

## Связанные гайды

- [Архитектура](ARCHITECTURE_RU.md)
- [Лабораторная схема](LAB_SETUP_RU.md)
- [Пул портов](PORT_POOL_RU.md)
- [Security](../SECURITY_RU.md)
