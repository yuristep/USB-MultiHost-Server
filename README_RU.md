# 🔌 OSS Multi-Host Server

🌐 **Язык:** [English](README.md) | **Русский**

**v1.1.0** | Companion: [OSS Multi-Host Client](https://github.com/yuristep/OSS-MultiHost-Client) | Upstream: [usbipd-win](https://github.com/dorssel/usbipd-win) | [📖 Руководство](docs/USAGE_RU.md)

> **USB/IP fan-out mux** для **usb-device-farm**: один физический attach через `usbipd-win`, затем fan-out URB на **N** клиентов USB/IP на фронтенд TCP-порту.

Проверено на **USB HID**-ключах лицензий (vendor-class HID). Поведение приложений остаётся вендор-специфичным; mux только пересылает USB/IP. Scope — переиспользуемый multi-host путь для HID, не продуктовая интеграция.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-lightgrey?style=flat-square&logo=windows)](#-требования)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue?style=flat-square&logo=python&logoColor=white)](#-требования)
[![Docs](https://img.shields.io/badge/docs-EN%20%7C%20RU-0ea5e9?style=flat-square)](docs/USAGE_RU.md)
[![Security](https://img.shields.io/badge/Security-Policy-10b981?style=flat-square&logo=shield&logoColor=white)](SECURITY_RU.md)

---

## 📦 Какой репозиторий нужен?

| Репозиторий | Роль | Куда ставить |
| :--- | :--- | :--- |
| **OSS Multi-Host Server** *(этот)* | USB/IP **mux** + опциональный telemetry hub + hardening портов | На **Windows-ПК, куда воткнут USB HID** (рядом с `usbipd-win`) |
| **[OSS Multi-Host Client](https://github.com/yuristep/OSS-MultiHost-Client)** | Discovery пула портов, attach через `usbipw`, опциональный агент | На каждом **потребителе**, который должен видеть общий HID |
| **[usbipd-win](https://github.com/dorssel/usbipd-win)** | Upstream USB/IP device host (штатный) | Тот же хост, что и mux; слушает **TCP 3240** |

---

## 🧭 Фокус проекта

OSS Multi-Host — **USB/IP fan-out mux** для небольшой **usb-device-farm**: один upstream IMPORT к `usbipd-win` и userspace fan-out URB на несколько клиентов в доверенной LAN.

Упор на:

- воспроизводимые скрипты host/client для Windows;
- обнаруживаемый **пул портов** (предпочтительно **3245**);
- опциональные health / telemetry;
- обезличенную документацию для публичных GitHub-пакетов.

---

## 🔬 Мотивация исследования

Типичный USB/IP на Windows:

1. **`usbipd-win`** (или аналог) на машине с физическим USB;
2. **клиент USB/IP** (`usbipw` / VHCI) на каждом потребителе.

В этой модели bound-устройство обычно **импортируется одним клиентом одновременно**. Параллельный запуск одного и того же HID-ключа на нескольких хостах «из коробки» недоступен: либо переносить exclusive attach, либо вводить time-slice / lease broker (на уровне USB/IP всё равно один активный владелец).

Многие desktop-решения USB-over-IP сохраняют ограничение **одна клиентская сессия ↔ одно экспортируемое устройство**. Эти операционные пределы—exclusive ownership, hand-off сессий и отсутствие нативного multi-import fan-out—стали причиной лабораторного исследования **mux**, который держит один upstream IMPORT и мультиплексирует URB нескольким protocol-совместимым клиентам.

**В scope:** HID multi-host fan-out / usb-device-farm в доверенной сети. **Вне scope:** публикация в Интернет, прикладные стеки площадки, сравнения коммерческих брендов, серийники.

---

## ✨ Возможности

- 🔌 **URB-level mux** — fan-out `max_clients_per_device` на общих busid
- 📡 **Пул портов** — **3245**, запасные **3248 / 3249**; клиенты ищут через `DEVLIST`
- 🛡️ **Ensure-MuxPort** — освобождение предпочтительного порта при чужом listener
- 📊 **Telemetry hub** (опционально) — TCP **3247**
- 🩺 **Watchdog** портов / здоровья (опционально)
- 🧱 **Штатный `usbipd-win` на :3240** только как upstream

---

## 🏗️ Архитектура

```
Клиенты (usbipw) ──TCP 3245──► OSS mux ──TCP 3240──► usbipd-win ──► USB HID
                                      │
                                      └── TCP 3247 telemetry (опц.)
```

| Порт | Роль |
|------|------|
| **3240** | Upstream `usbipd-win` |
| **3245** | Предпочтительный порт клиентов mux |
| **3248 / 3249** | Запасные |
| **3247** | Telemetry hub (опц.) |

Подробнее: [Архитектура](docs/ARCHITECTURE_RU.md) · [Пул портов](docs/PORT_POOL_RU.md)

---

## 📦 Установка

### Внешние бинарники

| Нужно | Где взять | Как установить |
| :--- | :--- | :--- |
| **usbipd-win** (`usbipd.exe`, **:3240**) | Пин **5.3.0** в `vendor\` (GPL-3.0) после `vendor\Fetch-Vendor.ps1`, либо [Releases](https://github.com/dorssel/usbipd-win/releases) / `winget install usbipd` | `Install-FromRepo.ps1` вызывает `Install-UsbipdWin.ps1` (тихий MSI), если нет `-SkipVendorDeps`. См. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). |
| **Python 3.10+** | [python.org](https://www.python.org/downloads/windows/) · `winget install Python.Python.3.12` · или embed в `python\` | PATH или embed ([`portable/README.md`](portable/README.md)). Только stdlib. |

На потребителях — [Client](https://github.com/yuristep/OSS-MultiHost-Client) (бандл **usbip-win2** / `usbip.exe`), не usbipd-win.

### Вариант 1: из дерева репозитория

1. Нужен **Python**; для offline usbipd: `.\vendor\Fetch-Vendor.ps1`.
2. От администратора: `installer\Install-FromRepo.ps1` → `C:\ProgramData\OSS-MultiHost-Server\` (ставит usbipd-win из `vendor\`).
3. Правьте `config.json` / `ports.json` (**busid** / IP; без серийников в git).

### Вариант 2: release ZIP

1. Мейнтейнер: `.\vendor\Fetch-Vendor.ps1`, затем `.\scripts\Publish-Release.ps1` (включает MSI).
2. Скачайте ZIP, проверьте `SHA256SUMS.txt`.
3. Распакуйте; от администратора `installer\Install-FromRepo.ps1` (Python отдельно).

---

## 🚀 Быстрый старт

1. `usbipd bind --busid <id>` (`usbipd` на **3240**).
2. От администратора: `Ensure-MuxPort.ps1`, затем `mux.py` (или `Start-Mux.bat`).
3. На потребителях — **OSS Multi-Host Client**:

```powershell
cd C:\ProgramData\OSS-MultiHost-Client
.\Connect-MuxKeys.ps1 -Server 192.168.1.10 -Busids 1-6,2-1
```

Полный разбор: [Лабораторная схема](docs/LAB_SETUP_RU.md) · [Руководство](docs/USAGE_RU.md)

---

## 🆕 Что нового в v1.1.0

- Бандл **usbipd-win 5.3.0** в `vendor\` + тихая установка из `Install-FromRepo.ps1`
- Сериализация EP0 для multi-client HID; пример пары busid
- Third-party notices (GPL-3.0)

См. [CHANGELOG.md](CHANGELOG.md).

---

## 🧪 Заметки лаборатории

- После рестарта mux часть приложений держит **устаревший HID handle**: в ОС устройство есть, в приложении — нет. Клиентские хелперы могут перезапустить настроенный список процессов после re-attach.
- Exclusive lease / time-slice брокеры на **том же клиентском порту**, что и mux, в этой схеме отключают.
- Не коммитьте секреты, токены и инвентарь площадки.

---

## 📚 Документация

| Руководство | Описание | Язык |
|---|---|---|
| **[Руководство пользователя](docs/USAGE_RU.md)** | Установка, запуск, attach, troubleshooting | [English](docs/USAGE_EN.md) · [Русский](docs/USAGE_RU.md) |
| **[Архитектура](docs/ARCHITECTURE_RU.md)** | Data path, сосуществование, порты | [English](docs/ARCHITECTURE_EN.md) · [Русский](docs/ARCHITECTURE_RU.md) |
| **[Лабораторная схема](docs/LAB_SETUP_RU.md)** | Пример топологии | [English](docs/LAB_SETUP_EN.md) · [Русский](docs/LAB_SETUP_RU.md) |
| **[Пул портов](docs/PORT_POOL_RU.md)** | Discovery, Ensure-MuxPort | [English](docs/PORT_POOL_EN.md) · [Русский](docs/PORT_POOL_RU.md) |
| **[Telemetry](docs/TELEMETRY_RU.md)** | Опциональный hub | [English](docs/TELEMETRY_EN.md) · [Русский](docs/TELEMETRY_RU.md) |
| **[Security](SECURITY_RU.md)** | Сообщения об уязвимостях и hardening | [English](SECURITY.md) · [Русский](SECURITY_RU.md) |

---

## ✅ Требования

- Windows 10/11 x64
- Права администратора для bind / задач / firewall
- [usbipd-win](https://github.com/dorssel/usbipd-win) на TCP **3240** (см. таблицу выше)
- Python 3.10+ или embed runtime в `python\` (см. таблицу выше)

---

## 📁 Структура репозитория

```
src/usbip_multihost/   # ядро mux + telemetry hub
config/                # примеры JSON (без секретов)
installer/             # установка / ensure / start
scripts/               # watchdog, release zip
docs/                  # руководства EN + RU
portable/              # заметки по embed Python
```

---

## 🙏 Credits

| | |
|--|--|
| **Maintainer** | YURI STEP ([GitHub](https://github.com/yuristep) · [Telegram](https://t.me/Piligrim1204) · `sun@1o.ru`) |
| [usbipd-win](https://github.com/dorssel/usbipd-win) | Upstream USB/IP device host |
| [USB/IP](https://www.kernel.org/doc/html/latest/usb/usbip_protocol.html) | Протокол / модель URB |
| Клиенты USB/IP для Windows (`usbipw` / VHCI) | Attach на стороне потребителя |

Структура документации вдохновлена открытыми USB/IP-мануалами (переключатель языка, таблицы ролей, оглавление гайдов).

---

## 📄 Лицензия

MIT — см. [LICENSE](LICENSE).
