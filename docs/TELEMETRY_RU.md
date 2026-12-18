# Telemetry hub (опционально)

🌐 **Язык:** [English](TELEMETRY_EN.md) | **Русский**

| Компонент | По умолчанию |
|-----------|--------------|
| Hub | TCP **3247**, `events.jsonl`, `state_latest.json` |
| Agent | пакет Client → hub |
| Активность mux | опциональный tail лога mux → `key_activity` |

## Протокол

Length-prefixed JSON (`uint32` BE + UTF-8): `hello` / `welcome`, `event`, `state`, `ping` / `pong`, `sync_req`, `state_broadcast`, `ack`.

## Источники (обобщённо)

- Файлы логов приложений из профиля агента (пути — локальные для площадки).
- Состояние USB attach через `usbipw port` + наличие HID в PnP.
- Ожидаемые идентификаторы ключей/лицензий — **только** из локального профиля, не из исходников.

## Конфиденциальность

- Не коммитьте боевые серийники, токены (`telemetry_token.txt`) и внутренние имена хостов.
- В общих демо предпочтительна агрегация по opaque id или последнему октету IP.

## Связанное

- Клиентский [TELEMETRY_RU.md](https://github.com/yuristep/OSS-MultiHost-Client/blob/main/docs/TELEMETRY_RU.md)
- [Security](../SECURITY_RU.md)
