# Spectra · Windows resource monitor

A compact desktop monitor that tracks CPU, RAM, GPU utilization and temperatures, with a draggable overlay for games and a live ranking of the 15 busiest applications.

![Spectra dashboard with CPU, GPU and memory history](docs/dashboard.png)

## Run

On Windows 10 or 11, install 64-bit Python 3.10+ with Tk and run the following from the repository root.

```powershell
python spectra.py
```

The main dashboard uses the Python standard library. The GPU panel needs an NVIDIA driver with NVML. CPU temperature is optional. No driver installation is required to try the other features.

| Control | Action |
| --- | --- |
| CPU Top 15 | Rank applications by CPU share |
| F8 | Switch between the dashboard and the overlay |
| Ctrl+Alt+S or Ctrl+Alt+F8 | Global toggle when Windows accepts the shortcut shown in the footer |
| Drag / Open / × | Move the overlay, restore the dashboard or quit |

Exclusive fullscreen games can cover the overlay. A dash means a reading is unavailable.

## How it works

- **sensors.py** computes CPU load from the difference between successive Windows system time counters. Physical memory is measured with GlobalMemoryStatusEx. NVIDIA readings come from the first GPU exposed by NVML.
- **processes.py** identifies each process by PID and creation time, so that a recycled PID cannot inherit an old measurement. It aggregates CPU time by executable name and normalizes by elapsed time and logical processor count. Protected and short-lived processes can be omitted.
- **spectra.py** keeps a rolling history of 60 samples in memory. The process ranking is collected only while its panel is visible.
- **cpu/SpectraCpu.cs** runs as an optional background helper. The UI exchanges readings over standard streams and continues running if the sensor is unavailable.

## Optional CPU temperature

With the .NET Framework 4.8 compiler installed on Windows x64, run `./build-sensor.ps1` from PowerShell. It downloads [LibreHardwareMonitor 0.9.6](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases/tag/v0.9.6), verifies the archive hash and compiles the helper locally. See the [upstream source and licenses](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/tree/v0.9.6).

Reading CPU temperature may require [PawnIO](https://pawnio.eu/) and administrator privileges. Install drivers only from a trusted source. The build script does not install a driver or request elevation. The helper prefers package or Tctl temperature and falls back to the hottest available core.

## Tests

```powershell
python -B -m unittest -v
```

The five tests cover CPU arithmetic, invalid sensor readings, process grouping and PID reuse, the ranking limit, and dashboard layout. The UI test requires a Windows desktop. An optional Windows test workflow is provided in ci/.

## Development notes

This is an AI-assisted portfolio project. OpenAI Codex generated substantial portions of the implementation, tests and documentation.
