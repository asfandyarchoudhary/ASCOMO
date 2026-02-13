import sys
import psutil
import platform
import os
from PySide6.QtWidgets import QApplication, QMainWindow, QTextEdit, QVBoxLayout, QWidget
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont, QFontMetrics, QIcon

from PySide6.QtCore import QCoreApplication

QCoreApplication.setOrganizationName("Asfandyar")
QCoreApplication.setApplicationName("ASCOMO")

class ASCOMO(QMainWindow):
    def __init__(self):
        super().__init__()
        self.version = "1.0.0"
        self.setWindowTitle("ASCOMO v1.0.0")

        flatpak_icon = "/app/share/icons/hicolor/256x256/apps/com.asfandyar.ascomo.png"
        local_icon = "assets/ascomo.png"
    
        if os.path.exists(flatpak_icon):
            self.setWindowIcon(QIcon(flatpak_icon))
        else:
            self.setWindowIcon(QIcon(local_icon))
        
        self.box_width = 80
        self.core_count = psutil.cpu_count()
        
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
                white-space: pre;
                overflow: hidden;
            }
        """)
        
        font = QFont("Monospace", 10)
        font.setStyleHint(QFont.Monospace)
        self.terminal.setFont(font)
        self.terminal.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.terminal.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        metrics = QFontMetrics(font)
        char_width = metrics.horizontalAdvance("A")
        line_height = metrics.lineSpacing()
        
        total_lines = 18 + (self.core_count // 2) + 10
        self.setFixedSize((self.box_width * char_width) + 12, (total_lines * line_height) + 10)

        layout = QVBoxLayout()
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(0)
        layout.addWidget(self.terminal)
        
        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)

    def get_hardware_stats(self):
        stats = {"cpu_temp": 0.0, "gpu_temp": 0.0, "gpu_brand": "GPU"}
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
        except:
            pass
        return stats

    def get_ascii_bar(self, pct, width):
        filled_chars = int(width * pct / 100)
        filled_bar = "█" * filled_chars
        empty_bar = "░" * (max(0, width - filled_chars))
        
        return f"<span style='color: #39FF14;'>{filled_bar}</span>{empty_bar}"

    def refresh(self):
        hw = self.get_hardware_stats()
        cpus = psutil.cpu_percent(percpu=True)
        avg_cpu = psutil.cpu_percent()
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        
        w = self.box_width 
        inner = w - 2 
        lines = []
        green = "style='color: #39FF14;'"

        # HEADER
        lines.append("╔" + "═" * inner + "╗")
        logo_top = f"║<span {green}>{'▄▀█ █▀ █▀▀ █▀█ █▀▄▀█ █▀█':^{inner}}</span>║"
        logo_bot = f"║<span {green}>{'█▀█ ▄█ █▄▄ █▄█ █ ▀ █ █▄█':^{inner}}</span>║"
        lines.append(logo_top)
        lines.append(logo_bot)
        lines.append("╠" + "═" * inner + "╣")
        lines.append(f"║{'ASCOMO // SYSTEM MONITORING TOOL':^{inner}}║")

        # CPU
        lines.append("╠" + "═" * inner + "╣")
        cpu_load = f" Current Load: <span {green}>{avg_cpu:>5.1f}%</span>"
        cpu_temp = f"Global Temp: <span {green}>{hw['cpu_temp']:.1f}°C</span> "
        
        padding_cpu = " " * (inner - len(f" Current Load: {avg_cpu:>5.1f}%") - len(f"Global Temp: {hw['cpu_temp']:.1f}°C "))
        lines.append(f"│{cpu_load}{padding_cpu}{cpu_temp}│")
        lines.append(f"│ {self.get_ascii_bar(avg_cpu, inner-2)} │")
        lines.append("╟" + "─" * inner + "╢")
        
        for i in range(0, len(cpus), 2):
            c1_val = f"{cpus[i]:>5.1f}%"
            c1 = f"Core {i:<2} {self.get_ascii_bar(cpus[i], 18)} <span {green}>{c1_val}</span>"
            
            c2_text = ""
            if i+1 < len(cpus):
                c2_val = f"{cpus[i+1]:>5.1f}%"
                c2_text = f"Core {i+1:<2} {self.get_ascii_bar(cpus[i+1], 18)} <span {green}>{c2_val}</span>"
            
            
            c2_part = f"│ {c2_text}" if c2_text else ""
            raw_c1 = f"Core {i:<2} {'█'*18} {cpus[i]:>5.1f}%"
            raw_c2 = f"Core {i+1:<2} {'█'*18} {cpus[i+1]:>5.1f}%" if i+1 < len(cpus) else ""
            
            pad_mid = " " * (inner - len(raw_c1) - (len(raw_c2) + 2 if raw_c2 else 0) - 2)
            lines.append(f"│ {c1}{pad_mid}{c2_part} │")
            
        # MEMORY & STORAGE
        lines.append("╠" + "═" * inner + "╣")
        lines.append(f"║{'MEMORY & STORAGE':^{inner}}║")
        lines.append("╠" + "═" * inner + "╣")
        mem_info = f" RAM Usage: <span {green}>{mem.percent:>5.1f}%</span>"
        mem_tot = f"Total: {mem.total/1024**3:>5.2f}GB "
        padding_mem = " " * (inner - len(f" RAM Usage: {mem.percent:>5.1f}%") - len(f"Total: {mem.total/1024**3:>5.2f}GB "))
        lines.append(f"│{mem_info}{padding_mem}{mem_tot}│")
        lines.append(f"│ {self.get_ascii_bar(mem.percent, inner-2)} │")
        lines.append("╟" + "─" * inner + "╢")
        swp_l, swp_r = " Swap Usage: ", f" <span {green}>{swap.percent:>5.1f}%</span> "
        swp_bar = self.get_ascii_bar(swap.percent, inner - len(" Swap Usage: ") - len(f" {swap.percent:>5.1f}% "))
        lines.append(f"│{swp_l}{swp_bar}{swp_r}│")

        # GPU & SYSTEM
        lines.append("╠" + "═" * inner + "╣")
        lines.append(f"║{'GPU & SYSTEM INFO':^{inner}}║")
        lines.append("╠" + "═" * inner + "╣")
        gpu_brand = f" {hw['gpu_brand']}"
        gpu_temp = f"Global Temp: <span {green}>{hw['gpu_temp']:.1f}°C</span> "
        padding_gpu = " " * (inner - len(gpu_brand) - len(f"Global Temp: {hw['gpu_temp']:.1f}°C "))
        lines.append(f"│{gpu_brand}{padding_gpu}{gpu_temp}│")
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
        raw_footer = "Built with ♥ by Asfandyar Choudhary"
        f_pad = (inner - len(raw_footer)) // 2
        f_extra = (inner - len(raw_footer)) % 2
        centered_footer = " " * f_pad + f"Built with <span {green}>♥</span> by Asfandyar Choudhary" + " " * (f_pad + f_extra)
        lines.append(f"│{centered_footer}│")
        lines.append("╚" + "═" * inner + "╝")

        self.terminal.setHtml(f"<div style='line-height: 100%; margin:0; padding:0;'><pre style='margin:0;'>{'<br>'.join(lines)}</pre></div>")

if __name__ == "__main__":

    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

    app = QApplication(sys.argv)
    app.setApplicationName("ASCOMO")
    app.setDesktopFileName("com.asfandyar.ascomo.desktop")

    window = ASCOMO()
    window.show()
    sys.exit(app.exec())