using System;
using System.Globalization;
using System.Security.Principal;
using Microsoft.Win32;
using LibreHardwareMonitor.Hardware;

class SpectraCpu {
    static string Read(Computer computer) {
        float? highest = null;
        foreach (IHardware cpu in computer.Hardware) {
            if (cpu.HardwareType != HardwareType.Cpu) continue;
            cpu.Update();
            foreach (ISensor sensor in cpu.Sensors) {
                if (sensor.SensorType != SensorType.Temperature || !sensor.Value.HasValue) continue;
                float value = sensor.Value.Value;
                if (!(value > 0 && value <= 150)) continue;
                string name = sensor.Name.ToLowerInvariant();
                if (name.Contains("package") || name.Contains("tctl"))
                    return value.ToString("F1", CultureInfo.InvariantCulture);
                if (name.Contains("core") && (!highest.HasValue || value > highest.Value)) highest = value;
            }
        }
        if (highest.HasValue) return highest.Value.ToString("F1", CultureInfo.InvariantCulture);
        return "NO_SENSOR";
    }

    static string Missing() {
        using (var key = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO"))
            if (key == null) return "NO_DRIVER";
        var user = new WindowsPrincipal(WindowsIdentity.GetCurrent());
        return user.IsInRole(WindowsBuiltInRole.Administrator) ? null : "NEED_ADMIN";
    }

    static void Run() {
        var computer = new Computer { IsCpuEnabled = true };
        try {
            computer.Open();
            while (Console.ReadLine() == "read") {
                string result = Read(computer);
                Console.WriteLine(result == "NO_SENSOR" ? Missing() ?? result : result);
            }
        } finally { computer.Close(); }
    }

    static int Main() {
        try { Run(); return 0; }
        catch (Exception ex) {
            Console.Error.WriteLine(ex);
            Console.WriteLine(Missing() ?? "ERROR");
            return 1;
        }
    }
}
