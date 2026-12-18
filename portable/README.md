# Portable / embeddable Python

Lab hosts may ship CPython **embeddable** package under:

```
C:\ProgramData\OSS-MultiHost-Server\python\
```

| Need | Where to get | How to install |
|------|--------------|----------------|
| System Python 3.10+ | [python.org Windows](https://www.python.org/downloads/windows/) or `winget install Python.Python.3.12` | Add to PATH; mux uses stdlib only (no pip). |
| Embed runtime | Same [Windows downloads](https://www.python.org/downloads/windows/) page → *Windows embeddable package (64-bit)* | Unzip into deploy `python\` so `python\python.exe` exists. Do **not** commit the zip to git. |

`installer\Start-Mux.bat` prefers `python\python.exe` next to the install root, then falls back to `python.exe` on PATH.

`Install-Mux.ps1` / `Install-TelemetryHub.ps1` accept `-PythonExe` and also search system Python 3.12.

Document the chosen Python version in release notes when shipping embed.
