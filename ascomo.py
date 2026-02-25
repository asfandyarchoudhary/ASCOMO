import sys
import psutil
import platform
import os
import re
import subprocess
from datetime import datetime
from PySide6.QtWidgets import QApplication, QMainWindow, QTextEdit, QVBoxLayout, QWidget
from PySide6.QtCore import QTimer, Qt, QCoreApplication
from PySide6.QtGui import QFont, QFontMetrics, QIcon

QCoreApplication.setOrganizationName("Asfandyar")
QCoreApplication.setApplicationName("ASCOMO")

class ASCOMO(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ASCOMO v1.1.0")

        flatpak_icon = "/app/share/icons/hicolor/256x256/apps/com.asfandyar.ascomo.png"
        local_icon = "assets/ascomo.png"
    
        if os.path.exists(flatpak_icon):
            self.setWindowIcon(QIcon(flatpak_icon))
        else:
            self.setWindowIcon(QIcon(local_icon))
        
        self.box_width = 100
        self.core_count = psutil.cpu_count()
        self._ram_speed = self._fetch_ram_speed()
        
        # UI SETUP
        self.terminal = QTextEdit()
        self.terminal.setReadOnly(True)
        self.terminal.setLineWrapMode(QTextEdit.NoWrap)
        
        self.terminal.setStyleSheet("""
            QTextEdit {
                background-color: #121212; 
                color: #f0f0f0; 
                border: none; 
                padding: 0px;
                margin: 0px;
            }
            QScrollBar:vertical {
                background-color: #000000;
                width: 12px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background-color: #39FF14;
                min-height: 20px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #45FF20;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)
        
        font = QFont("Monospace", 10)
        font.setStyleHint(QFont.Monospace)
        self.terminal.setFont(font)
        self.terminal.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.terminal.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        metrics = QFontMetrics(font)
        char_width = metrics.horizontalAdvance("A")
        line_height = metrics.lineSpacing()
        
        total_lines = 26 + (self.core_count // 2) + 10
        self.setFixedSize((self.box_width * char_width), (total_lines * line_height))

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.terminal)
        
        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)

    def _fetch_ram_speed(self):
        """Try multiple methods to get RAM speed (MHz/MT/s)."""

        def _parse_dmidecode_output(output):
            """Extract the first valid speed from dmidecode -t 17 output."""
            configured_speed = None
            speed = None
            for line in output.splitlines():
                if not configured_speed:
                    m = re.search(r'Configured.*Speed:\s*(\d+)\s*(MT/s|MHz)?', line)
                    if m:
                        configured_speed = f"{m.group(1)} MT/s"
                if not speed:
                    m = re.search(r'^\s*Speed:\s*(\d+)\s*(MT/s|MHz)?', line)
                    if m:
                        speed = f"{m.group(1)} MT/s"
            return configured_speed or speed

        # ── 1. Direct dmidecode (works if user has sudo rights or setuid) ──
        try:
            result = subprocess.run(
                ['dmidecode', '-t', '17'],
                capture_output=True, text=True, timeout=3
            )
            if result.returncode == 0 and result.stdout.strip():
                val = _parse_dmidecode_output(result.stdout)
                if val:
                    return val
        except FileNotFoundError:
            pass
        except Exception:
            pass

        # ── 2. Flatpak: escape the sandbox and run dmidecode on the host ──
        try:
            result = subprocess.run(
                ['flatpak-spawn', '--host', 'dmidecode', '-t', '17'],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0 and result.stdout.strip():
                val = _parse_dmidecode_output(result.stdout)
                if val:
                    return val
        except FileNotFoundError:
            pass
        except Exception:
            pass

        # ── 3. Flatpak: escape sandbox then pkexec (prompts password on host desktop) ──
        try:
            result = subprocess.run(
                ['flatpak-spawn', '--host', 'pkexec', 'dmidecode', '-t', '17'],
                capture_output=True, text=True, timeout=30
            )
            if result.returncode == 0 and result.stdout.strip():
                val = _parse_dmidecode_output(result.stdout)
                if val:
                    return val
        except FileNotFoundError:
            pass
        except Exception:
            pass

        # ── 4. pkexec dmidecode (non-Flatpak, prompts via polkit) ──
        try:
            result = subprocess.run(
                ['pkexec', 'dmidecode', '-t', '17'],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0 and result.stdout.strip():
                val = _parse_dmidecode_output(result.stdout)
                if val:
                    return val
        except FileNotFoundError:
            pass
        except Exception:
            pass

        # ── 5. lshw as fallback ──
        try:
            result = subprocess.run(
                ['lshw', '-C', 'memory'],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                for line in result.stdout.splitlines():
                    m = re.search(r'clock:\s*(\d+)MHz', line)
                    if m:
                        return f"{m.group(1)} MHz"
        except FileNotFoundError:
            pass
        except Exception:
            pass

        return "N/A"

    def get_gpu_extras(self, gpu_brand):
        """Return (clock_mhz, power_w) for detected GPU. None if unavailable."""
        clock, power = None, None

        if 'AMD' in gpu_brand:
            # Clock from pp_dpm_sclk (line with * is active state)
            try:
                for card in sorted(os.listdir('/sys/class/drm/')):
                    sclk = f'/sys/class/drm/{card}/device/pp_dpm_sclk'
                    if os.path.exists(sclk):
                        with open(sclk) as f:
                            for line in f:
                                if '*' in line:
                                    m = re.search(r'(\d+)Mhz', line, re.IGNORECASE)
                                    if m:
                                        clock = int(m.group(1))
                        break
            except Exception:
                pass
            # Power from hwmon
            try:
                for hwmon in os.listdir('/sys/class/hwmon/'):
                    name_path = f'/sys/class/hwmon/{hwmon}/name'
                    if os.path.exists(name_path):
                        with open(name_path) as f:
                            if 'amdgpu' in f.read():
                                for p in ['power1_average', 'power1_input']:
                                    pp = f'/sys/class/hwmon/{hwmon}/{p}'
                                    if os.path.exists(pp):
                                        with open(pp) as pf:
                                            power = int(pf.read().strip()) / 1_000_000
                                        break
            except Exception:
                pass

        elif 'NVIDIA' in gpu_brand:
            try:
                result = subprocess.run(
                    ['nvidia-smi',
                     '--query-gpu=clocks.current.graphics,power.draw',
                     '--format=csv,noheader,nounits'],
                    capture_output=True, text=True, timeout=2
                )
                parts = result.stdout.strip().split(',')
                if len(parts) >= 2:
                    clock = int(parts[0].strip())
                    power = float(parts[1].strip())
            except Exception:
                pass

        return clock, power

    def get_hardware_stats(self):
        stats = {
            "cpu_temp": 0.0,
            "gpu_temp": 0.0,
            "gpu_brand": "GPU",
            "gpu_clock": None,
            "gpu_power": None,
        }
        try:
            temps = psutil.sensors_temperatures()
            for name, entries in temps.items():
                if name in ['coretemp', 'cpu_thermal', 'k10temp']:
                    stats["cpu_temp"] = entries[0].current
                elif 'amdgpu' in name:
                    stats["gpu_temp"] = entries[0].current
                    stats["gpu_brand"] = "AMD GPU"
                elif 'nvidia' in name:
                    stats["gpu_temp"] = entries[0].current
                    stats["gpu_brand"] = "NVIDIA GPU"
        except Exception:
            pass
        stats["gpu_clock"], stats["gpu_power"] = self.get_gpu_extras(stats["gpu_brand"])
        return stats

    def get_ascii_bar(self, pct, width):
        filled_chars = int(width * pct / 100)
        filled_bar = "█" * filled_chars
        empty_bar = "░" * (max(0, width - filled_chars))
        
        return f"<span style='color: #39FF14;'>{filled_bar}</span>{empty_bar}"
    
    def _is_flatpak(self):
        """Check if running inside a Flatpak sandbox."""
        return os.path.exists('/.flatpak-info') or 'FLATPAK_ID' in os.environ

    def get_top_processes(self, by='cpu', count=5):
        """Get top processes by CPU or memory usage.

        When running inside a Flatpak sandbox, psutil can only see sandboxed
        processes (python3, bwrap). We escape via flatpak-spawn --host instead.
        """
        if self._is_flatpak():
            return self._get_top_processes_host(by=by, count=count)
        return self._get_top_processes_psutil(by=by, count=count)

    def _get_top_processes_psutil(self, by='cpu', count=5):
        """Standard psutil-based process listing (non-Flatpak)."""
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
            try:
                processes.append(proc.info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        if by == 'cpu':
            processes.sort(key=lambda x: x['cpu_percent'] or 0, reverse=True)
            for proc in processes:
                if proc['cpu_percent'] is not None:
                    proc['cpu_percent'] = proc['cpu_percent'] / self.core_count
        else:
            processes.sort(key=lambda x: x['memory_percent'] or 0, reverse=True)

        return processes[:count]

    def _get_top_processes_host(self, by='cpu', count=5):
        """Escape Flatpak sandbox with flatpak-spawn --host to read host processes."""
        processes = []
        try:
            # ps output: %cpu %mem comm  (comm keeps only the executable name, no path)
            result = subprocess.run(
                ['flatpak-spawn', '--host', 'ps', 'ax',
                 '-o', '%p,%C,%mem,%c', '--no-headers'],
                capture_output=True, text=True, timeout=3
            )
            if result.returncode != 0:
                return processes

            for line in result.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                parts = line.split(',', 3)
                if len(parts) < 4:
                    continue
                try:
                    cpu_pct = float(parts[1]) / self.core_count
                    mem_pct = float(parts[2])
                    name    = parts[3].strip()
                    processes.append({
                        'name': name,
                        'cpu_percent': cpu_pct,
                        'memory_percent': mem_pct,
                    })
                except ValueError:
                    continue

            if by == 'cpu':
                processes.sort(key=lambda x: x['cpu_percent'] or 0, reverse=True)
            else:
                processes.sort(key=lambda x: x['memory_percent'] or 0, reverse=True)

        except Exception:
            pass

        return processes[:count]
    
    def get_uptime(self):
        """Get system uptime"""
        boot_time = psutil.boot_time()
        uptime_seconds = datetime.now().timestamp() - boot_time
        days = int(uptime_seconds // 86400)
        hours = int((uptime_seconds % 86400) // 3600)
        minutes = int((uptime_seconds % 3600) // 60)
        
        if days > 0:
            return f"{days}d {hours}h {minutes}m"
        elif hours > 0:
            return f"{hours}h {minutes}m"
        else:
            return f"{minutes}m"

    def refresh(self):

        scrollbar = self.terminal.verticalScrollBar()
        current_scroll = scrollbar.value()
        
        hw = self.get_hardware_stats()
        cpus = psutil.cpu_percent(percpu=True)
        avg_cpu = psutil.cpu_percent()
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        cpu_freqs = psutil.cpu_freq(percpu=True) or []
        
        w = self.box_width 
        inner = w - 2 
        lines = []
        green = "style='color: #39FF14;'"

        # HEADER
        lines.append("╔" + "═" * inner + "╗")
        logo_top = f"╟<span {green}>{'▄▀█ █▀ █▀▀ █▀█ █▀▄▀█ █▀█':^{inner}}</span>╢"
        logo_bot = f"╟<span {green}>{'█▀█ ▄█ █▄▄ █▄█ █ ▀ █ █▄█':^{inner}}</span>╢"
        lines.append(logo_top)
        lines.append(logo_bot)
        lines.append("╠" + "═" * inner + "╣")
        lines.append(f"╟{'ASCOMO // SYSTEM MONITORING TOOL':^{inner}}╢")

        # SYSTEM INFO
        lines.append("╠" + "═" * inner + "╣")
        uptime_str = self.get_uptime()
        sys_info = f" Uptime: <span {green}>{uptime_str}</span>"
        timestamp = f"Time: {datetime.now().strftime('%H:%M:%S')} "
        padding_sys = " " * (inner - len(f" Uptime: {uptime_str}") - len(f"Time: {datetime.now().strftime('%H:%M:%S')} "))
        lines.append(f"│{sys_info}{padding_sys}{timestamp}│")

        # CPU
        lines.append("╠" + "═" * inner + "╣")
        cpu_load = f" Current Load: <span {green}>{avg_cpu:>5.1f}%</span>"
        raw_lhs  = f" Current Load: {avg_cpu:>5.1f}%"
        raw_tmp  = f"Temp: {hw['cpu_temp']:.1f}°C "
        cpu_temp_str = f"Temp: <span {green}>{hw['cpu_temp']:.1f}°C</span> "
        pad = " " * max(0, inner - len(raw_lhs) - len(raw_tmp))
        lines.append(f"│{cpu_load}{pad}{cpu_temp_str}│")
        lines.append(f"│ {self.get_ascii_bar(avg_cpu, inner-2)} │")
        lines.append("╟" + "─" * inner + "╢")
        
        for i in range(0, len(cpus), 2):
            freq_i = f"{int(cpu_freqs[i].current):>4}MHz" if i < len(cpu_freqs) else "   ?MHz"
            c1_val = f"{cpus[i]:>5.1f}%"
            c1 = (f"Core {i:<2} {self.get_ascii_bar(cpus[i], 18)} "
                  f"<span {green}>{c1_val}</span> "
                  f"<span {green}>{freq_i}</span>")

            c2_text = ""
            freq_j = "   ?MHz"
            if i+1 < len(cpus):
                freq_j = f"{int(cpu_freqs[i+1].current):>4}MHz" if i+1 < len(cpu_freqs) else "   ?MHz"
                c2_val = f"{cpus[i+1]:>5.1f}%"
                c2_text = (f"Core {i+1:<2} {self.get_ascii_bar(cpus[i+1], 18)} "
                           f"<span {green}>{c2_val}</span> "
                           f"<span {green}>{freq_j}</span>")

            c2_part = f"│ {c2_text}" if c2_text else ""
            raw_c1 = f"Core {i:<2} {'█'*18} {cpus[i]:>5.1f}% {freq_i}"
            raw_c2 = (f"Core {i+1:<2} {'█'*18} {cpus[i+1]:>5.1f}% {freq_j}"
                      if i+1 < len(cpus) else "")

            pad_mid = " " * (inner - len(raw_c1) - (len(raw_c2) + 2 if raw_c2 else 0) - 2)
            lines.append(f"│ {c1}{pad_mid}{c2_part} │")

        # TOP CPU PROCESSES
        lines.append("╠" + "═" * inner + "╣")
        lines.append(f"╟{'TOP CPU PROCESSES':^{inner}}╢")
        lines.append("╠" + "═" * inner + "╣")
        
        top_cpu = self.get_top_processes(by='cpu', count=5)
        for proc in top_cpu:
            proc_name = proc['name'][:60]
            cpu_pct = proc['cpu_percent'] if proc['cpu_percent'] else 0.0
            
            proc_line = f" {proc_name:<60}"
            cpu_display = f"<span {green}>{cpu_pct:>6.1f}%</span> "
            raw_proc = f" {proc_name:<60}{cpu_pct:>6.1f}% "
            padding_proc = " " * max(0, inner - len(raw_proc))
            lines.append(f"│{proc_line}{padding_proc}{cpu_display}│")
            
        # MEMORY & STORAGE
        lines.append("╠" + "═" * inner + "╣")
        lines.append(f"╟{'MEMORY & STORAGE':^{inner}}╢")
        lines.append("╠" + "═" * inner + "╣")
        mem_speed_str = self._ram_speed
        raw_mem_l = f" RAM: {mem.percent:>5.1f}%"
        raw_mem_m = f"Total: {mem.total/1024**3:>5.2f}GB"
        raw_mem_r = f"Speed: {mem_speed_str} "
        mem_info = f" RAM: <span {green}>{mem.percent:>5.1f}%</span>"
        mem_tot  = f"Total: <span {green}>{mem.total/1024**3:>5.2f}GB</span>"
        mem_spd  = f"Speed: <span {green}>{mem_speed_str}</span> "
        pad_mem1 = " " * max(0, inner - len(raw_mem_l) - len(raw_mem_m) - len(raw_mem_r) - 2)
        pad_mem2 = " "
        lines.append(f"│{mem_info}{pad_mem2}{pad_mem1}{mem_tot}  {mem_spd}│")
        lines.append(f"│ {self.get_ascii_bar(mem.percent, inner-2)} │")
        lines.append("╟" + "─" * inner + "╢")
        swp_l, swp_r = " Swap Usage: ", f" <span {green}>{swap.percent:>5.1f}%</span> "
        swp_bar = self.get_ascii_bar(swap.percent, inner - len(" Swap Usage: ") - len(f" {swap.percent:>5.1f}% "))
        lines.append(f"│{swp_l}{swp_bar}{swp_r}│")

        # TOP MEMORY PROCESSES
        lines.append("╠" + "═" * inner + "╣")
        lines.append(f"╟{'TOP MEMORY PROCESSES':^{inner}}╢")
        lines.append("╠" + "═" * inner + "╣")
        
        top_mem = self.get_top_processes(by='memory', count=5)
        for proc in top_mem:
            proc_name = proc['name'][:60]
            mem_pct = proc['memory_percent'] if proc['memory_percent'] else 0.0
            
            proc_line = f" {proc_name:<60}"
            mem_display = f"<span {green}>{mem_pct:>6.1f}%</span> "
            raw_proc = f" {proc_name:<60}{mem_pct:>6.1f}% "
            padding_proc = " " * max(0, inner - len(raw_proc))
            lines.append(f"│{proc_line}{padding_proc}{mem_display}│")

        # DISK USAGE
        lines.append("╠" + "═" * inner + "╣")
        lines.append(f"╟{'DISK USAGE':^{inner}}╢")
        lines.append("╠" + "═" * inner + "╣")
        
        partitions = psutil.disk_partitions()
        real_partitions = [p for p in partitions if p.fstype and p.fstype not in ['tmpfs', 'devtmpfs', 'squashfs', 'overlay', 'loop']]
        
        seen_devices = {}
        unique_partitions = []
        
        for partition in real_partitions:
            device = partition.device
            
            if device not in seen_devices:
                seen_devices[device] = partition
                unique_partitions.append(partition)
        
        if len(unique_partitions) == 0:
            unique_partitions = [p for p in partitions if p.mountpoint == '/']
        
        if len(unique_partitions) == 1:
            disk = psutil.disk_usage(unique_partitions[0].mountpoint)
            
            disk_info = f" Total: <span {green}>{disk.total/1024**3:>6.2f}GB</span>"
            disk_used = f"Used: <span {green}>{disk.used/1024**3:>6.2f}GB</span> "
            padding_disk = " " * (inner - len(f" Total: {disk.total/1024**3:>6.2f}GB") - len(f"Used: {disk.used/1024**3:>6.2f}GB "))
            lines.append(f"│{disk_info}{padding_disk}{disk_used}│")
            lines.append(f"│ {self.get_ascii_bar(disk.percent, inner-2)} │")
        else:

            shown = 0
            for partition in unique_partitions:
                if shown >= 4:
                    break
                try:
                    disk = psutil.disk_usage(partition.mountpoint)
                    mount_name = partition.mountpoint if partition.mountpoint != '/' else 'Root'
                    
                    # mount point and sizes
                    disk_info = f" {mount_name:<12} Total: <span {green}>{disk.total/1024**3:>6.2f}GB</span>"
                    disk_used = f"Used: <span {green}>{disk.used/1024**3:>6.2f}GB</span> "
                    raw_info = f" {mount_name:<12} Total: {disk.total/1024**3:>6.2f}GB"
                    raw_used = f"Used: {disk.used/1024**3:>6.2f}GB "
                    padding_disk = " " * max(0, inner - len(raw_info) - len(raw_used))
                    lines.append(f"│{disk_info}{padding_disk}{disk_used}│")
                    
                    # progress bar
                    lines.append(f"│ {self.get_ascii_bar(disk.percent, inner-2)} │")
                    
                    shown += 1
                    
                    if shown < len(unique_partitions) and shown < 4:
                        lines.append("╟" + "─" * inner + "╢")
                except (PermissionError, OSError):
                    continue

        # GPU & SYSTEM
        lines.append("╠" + "═" * inner + "╣")
        lines.append(f"╟{'GPU & SYSTEM INFO':^{inner}}╢")
        lines.append("╠" + "═" * inner + "╣")
        gpu_brand = f" {hw['gpu_brand']}"
        gpu_temp = f"Global Temp: <span {green}>{hw['gpu_temp']:.1f}°C</span> "
        padding_gpu = " " * (inner - len(gpu_brand) - len(f"Global Temp: {hw['gpu_temp']:.1f}°C "))
        lines.append(f"│{gpu_brand}{padding_gpu}{gpu_temp}│")

        # GPU clock + power row
        gpu_clock = hw.get("gpu_clock")
        gpu_power = hw.get("gpu_power")
        if gpu_clock is not None or gpu_power is not None:
            clk_raw  = f" Clock: {gpu_clock}MHz" if gpu_clock is not None else " Clock: N/A"
            pwr_raw  = f"Power: {gpu_power:.1f}W " if gpu_power is not None else "Power: N/A "
            clk_disp = (f" Clock: <span {green}>{gpu_clock}MHz</span>"
                        if gpu_clock is not None else " Clock: N/A")
            pwr_disp = (f"Power: <span {green}>{gpu_power:.1f}W</span> "
                        if gpu_power is not None else "Power: N/A ")
            pad_gp = " " * max(0, inner - len(clk_raw) - len(pwr_raw))
            lines.append(f"│{clk_disp}{pad_gp}{pwr_disp}│")

        lines.append("╟" + "─" * inner + "╢")
        
        os_str = f" OS: {platform.system()} {platform.release()}"
        padding_os = " " * (inner - len(os_str))
        lines.append(f"│{os_str}{padding_os}│")

        de_name = os.environ.get('XDG_CURRENT_DESKTOP') or os.environ.get('DESKTOP_SESSION') or "Unknown"
        if platform.system() == "Windows": de_name = "Windows Explorer"
        de_str = f" DE: {de_name}"
        padding_de = " " * (inner - len(de_str))
        lines.append(f"│{de_str}{padding_de}│")

        # FOOTER
        lines.append("╠" + "═" * inner + "╣")
        raw_footer = "Creato con ♥ da Asfandyar Choudhary"
        f_pad = (inner - len(raw_footer)) // 2
        f_extra = (inner - len(raw_footer)) % 2
        centered_footer = " " * f_pad + f"Creato con <span {green}>♥</span> da Asfandyar Choudhary" + " " * (f_pad + f_extra)
        lines.append(f"│{centered_footer}│")
        lines.append("╚" + "═" * inner + "╝")

        self.terminal.setHtml(f"<div style='line-height: 100%; margin:0; padding:0;'><pre style='margin:0;'>{'<br>'.join(lines)}</pre></div>")
        
        # scroll
        scrollbar.setValue(current_scroll)

if __name__ == "__main__":

    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

    app = QApplication(sys.argv)
    app.setApplicationName("ASCOMO")
    app.setDesktopFileName("com.asfandyar.ascomo.desktop")

    window = ASCOMO()
    window.show()
    sys.exit(app.exec())
