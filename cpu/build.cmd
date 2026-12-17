@echo off
cd /d "%~dp0"
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /platform:x64 /optimize+ /r:LibreHardwareMonitorLib.dll /out:SpectraCpu.exe SpectraCpu.cs
