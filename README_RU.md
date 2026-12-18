# 🔌 OSS Multi-Host Server

🌐 **Язык:** [English](README.md) | **Русский**

**v1.0.0** | Companion: [OSS Multi-Host Client](https://github.com/yuristep/OSS-MultiHost-Client) | Upstream: [usbipd-win](https://github.com/dorssel/usbipd-win) | [📖 Руководство](docs/USAGE_RU.md)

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

### Вариант 1: из дерева репозитория

1. Установите [usbipd-win](https://github.com/dorssel/usbipd-win/releases).
2. Распакуйте или клонируйте пакет.
3. От администратора: `installer\Install-FromRepo.ps1` (по умолчанию `C:\ProgramData\OSS-MultiHost-Server\`).
4. Скопируйте `config\*.example.json` → `config.json` / `ports.json`, укажите **busid** / IP (без серийников в git).

### Вариант 2: release ZIP

1. Скачайте `OSS-MultiHost-Server_vX.Y.Z.zip` (или соберите `scripts\Publish-Release.ps1`).
2. Проверьте `SHA256SUMS.txt`.
3. Распакуйте и запустите установщик от администратора.

См. также [`portable/README.md`](portable/README.md).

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

## 🆕 Что нового в v1.0.0

- USB/IP multi-client mux (lab research)
- Динамический пул портов и `Ensure-MuxPort`
- Опциональные telemetry hub и watchdog
- Обезличенная документация EN/RU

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
- [usbipd-win](https://github.com/dorssel/usbipd-win) на TCP **3240**
- Python 3.10+ или embed runtime в `python\`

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
