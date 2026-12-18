# Portable / embeddable Python

Lab hosts may ship CPython **embeddable** package under:

```
C:\ProgramData\OSS-MultiHost-Server\python\
```

`installer\Start-Mux.bat` prefers `python\python.exe` next to the install root, then falls back to `python.exe` on PATH.

`Install-Mux.ps1` / `Install-TelemetryHub.ps1` accept `-PythonExe` and also search system Python 3.12.

Do **not** commit the embed zip into git (large binaries). Download from [python.org](https://www.python.org/downloads/windows/) and document the version in release notes.
