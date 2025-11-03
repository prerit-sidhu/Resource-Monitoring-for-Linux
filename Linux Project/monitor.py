#!/usr/bin/env python3
"""
Enhanced Linux System Resource Monitor
Monitors CPU, Memory, Disk, Network, and Process usage with logging capabilities
"""

import psutil
import os
import sys
import time
from datetime import datetime
from colorama import Fore, Style, init
import signal

# Initialize Colorama
init(autoreset=True)

# Configuration
LOG_DIR = "logs"
LOG_FILE = os.path.join(LOG_DIR, "system_usage.log")
MAX_LOG_SIZE = 10 * 1024 * 1024  # 10 MB
REFRESH_INTERVAL = 5  # seconds
CPU_ALERT_THRESHOLD = 80  # percent
MEM_ALERT_THRESHOLD = 85  # percent
DISK_ALERT_THRESHOLD = 90  # percent

class ResourceMonitor:
    def __init__(self):
        self.running = True
        self.setup_logging()
        self.net_io_start = psutil.net_io_counters()
        self.last_check_time = time.time()
        
    def setup_logging(self):
        """Create logs directory if it doesn't exist"""
        try:
            if not os.path.exists(LOG_DIR):
                os.makedirs(LOG_DIR)
                print(f"{Fore.GREEN}Created logs directory: {LOG_DIR}")
        except PermissionError:
            print(f"{Fore.RED}Error: No permission to create logs directory.")
            print(f"{Fore.YELLOW}Logging will be disabled.")
            return False
        except Exception as e:
            print(f"{Fore.RED}Error creating logs directory: {e}")
            return False
        return True
    
    def rotate_log_if_needed(self):
        """Rotate log file if it exceeds MAX_LOG_SIZE"""
        try:
            if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > MAX_LOG_SIZE:
                backup_name = f"{LOG_FILE}.{datetime.now().strftime('%Y%m%d_%H%M%S')}.bak"
                os.rename(LOG_FILE, backup_name)
                print(f"{Fore.YELLOW}Log rotated to: {backup_name}")
        except Exception as e:
            print(f"{Fore.RED}Error rotating log: {e}")
    
    def log_usage(self, cpu, mem, disk, alerts):
        """Log system usage to file"""
        try:
            self.rotate_log_if_needed()
            with open(LOG_FILE, "a") as f:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                alert_str = f" | ALERTS: {', '.join(alerts)}" if alerts else ""
                f.write(f"{timestamp} | CPU: {cpu:.1f}% | Memory: {mem:.1f}% | Disk: {disk:.1f}%{alert_str}\n")
        except PermissionError:
            pass  # Silently fail if no write permission
        except Exception as e:
            print(f"{Fore.RED}Logging error: {e}")
    
    def clear_screen(self):
        """Clear terminal screen"""
        os.system("clear" if os.name == "posix" else "cls")
    
    def get_size_format(self, bytes, factor=1024):
        """Convert bytes to human-readable format"""
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if bytes < factor:
                return f"{bytes:.2f} {unit}"
            bytes /= factor
        return f"{bytes:.2f} PB"
    
    def get_colored_bar(self, percentage, width=20):
        """Create a colored progress bar based on percentage"""
        filled = int(width * percentage / 100)
        bar = "█" * filled + "░" * (width - filled)
        
        if percentage >= 90:
            color = Fore.RED
        elif percentage >= 75:
            color = Fore.YELLOW
        else:
            color = Fore.GREEN
        
        return f"{color}{bar}{Style.RESET_ALL}"
    
    def get_network_stats(self):
        """Calculate network upload/download speeds"""
        try:
            net_io_end = psutil.net_io_counters()
            current_time = time.time()
            time_diff = current_time - self.last_check_time
            
            if time_diff > 0:
                bytes_sent = net_io_end.bytes_sent - self.net_io_start.bytes_sent
                bytes_recv = net_io_end.bytes_recv - self.net_io_start.bytes_recv
                
                upload_speed = bytes_sent / time_diff
                download_speed = bytes_recv / time_diff
                
                self.net_io_start = net_io_end
                self.last_check_time = current_time
                
                return upload_speed, download_speed
        except Exception as e:
            print(f"{Fore.RED}Network stats error: {e}")
        
        return 0, 0
    
    def get_temperature(self):
        """Get system temperature if available"""
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                # Try to get CPU temperature
                for name, entries in temps.items():
                    if name.lower() in ['coretemp', 'cpu_thermal', 'k10temp']:
                        if entries:
                            return entries[0].current
        except AttributeError:
            # sensors_temperatures not available on this system
            pass
        except Exception:
            pass
        return None
    
    def get_top_processes(self, by='cpu', limit=5):
        """Get top processes by CPU or memory usage"""
        try:
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
                try:
                    processes.append(proc.info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            
            key = 'cpu_percent' if by == 'cpu' else 'memory_percent'
            return sorted(processes, key=lambda p: p.get(key, 0) or 0, reverse=True)[:limit]
        except Exception as e:
            print(f"{Fore.RED}Process enumeration error: {e}")
            return []
    
    def display_monitor(self):
        """Main monitoring display loop"""
        while self.running:
            try:
                self.clear_screen()
                
                # Header
                print(Fore.CYAN + "=" * 70)
                print(Fore.YELLOW + Style.BRIGHT + "     🖥️  LINUX SYSTEM RESOURCE MONITOR")
                print(Fore.CYAN + "=" * 70 + "\n")
                
                alerts = []
                
                # CPU Usage
                cpu = psutil.cpu_percent(interval=1)
                cpu_count = psutil.cpu_count()
                cpu_freq = psutil.cpu_freq()
                
                if cpu >= CPU_ALERT_THRESHOLD:
                    alerts.append(f"CPU>{CPU_ALERT_THRESHOLD}%")
                
                print(f"{Fore.CYAN}┌─ CPU Usage")
                print(f"{Fore.CYAN}│ {Fore.WHITE}Overall: {cpu:.1f}% {self.get_colored_bar(cpu)}")
                print(f"{Fore.CYAN}│ {Fore.WHITE}Cores: {cpu_count} logical")
                if cpu_freq:
                    print(f"{Fore.CYAN}│ {Fore.WHITE}Frequency: {cpu_freq.current:.0f} MHz")
                
                # Temperature
                temp = self.get_temperature()
                if temp:
                    print(f"{Fore.CYAN}│ {Fore.WHITE}Temperature: {temp:.1f}°C")
                
                print()
                
                # Memory Usage
                mem = psutil.virtual_memory()
                swap = psutil.swap_memory()
                
                if mem.percent >= MEM_ALERT_THRESHOLD:
                    alerts.append(f"MEM>{MEM_ALERT_THRESHOLD}%")
                
                print(f"{Fore.CYAN}┌─ Memory Usage")
                print(f"{Fore.CYAN}│ {Fore.WHITE}RAM: {mem.percent:.1f}% {self.get_colored_bar(mem.percent)}")
                print(f"{Fore.CYAN}│ {Fore.WHITE}Used: {self.get_size_format(mem.used)} / {self.get_size_format(mem.total)}")
                print(f"{Fore.CYAN}│ {Fore.WHITE}Available: {self.get_size_format(mem.available)}")
                print(f"{Fore.CYAN}│ {Fore.WHITE}Swap: {swap.percent:.1f}% ({self.get_size_format(swap.used)} / {self.get_size_format(swap.total)})")
                print()
                
                # Disk Usage
                disk = psutil.disk_usage('/')
                
                if disk.percent >= DISK_ALERT_THRESHOLD:
                    alerts.append(f"DISK>{DISK_ALERT_THRESHOLD}%")
                
                print(f"{Fore.CYAN}┌─ Disk Usage (/)")
                print(f"{Fore.CYAN}│ {Fore.WHITE}Usage: {disk.percent:.1f}% {self.get_colored_bar(disk.percent)}")
                print(f"{Fore.CYAN}│ {Fore.WHITE}Used: {self.get_size_format(disk.used)} / {self.get_size_format(disk.total)}")
                print(f"{Fore.CYAN}│ {Fore.WHITE}Free: {self.get_size_format(disk.free)}")
                print()
                
                # Network Statistics
                upload_speed, download_speed = self.get_network_stats()
                print(f"{Fore.CYAN}┌─ Network")
                print(f"{Fore.CYAN}│ {Fore.WHITE}↑ Upload: {self.get_size_format(upload_speed)}/s")
                print(f"{Fore.CYAN}│ {Fore.WHITE}↓ Download: {self.get_size_format(download_speed)}/s")
                print()
                
                # System Uptime
                boot_time = psutil.boot_time()
                uptime_seconds = time.time() - boot_time
                uptime_str = time.strftime('%dd %Hh %Mm %Ss', time.gmtime(uptime_seconds))
                uptime_str = uptime_str.lstrip('0').lstrip('d').lstrip(' ').lstrip('0').lstrip('h').lstrip(' ')
                
                print(f"{Fore.GREEN}System Uptime: {Fore.WHITE}{uptime_str}")
                print()
                
                # Top Processes by CPU
                print(Fore.CYAN + "┌─ Top 5 Processes by CPU")
                print(Fore.CYAN + "│ " + Fore.MAGENTA + f"{'PID':<8} {'Name':<25} {'CPU%':>8} {'MEM%':>8}")
                print(Fore.CYAN + "│ " + "─" * 52)
                
                for proc in self.get_top_processes(by='cpu', limit=5):
                    pid = proc.get('pid', 'N/A')
                    name = (proc.get('name', 'Unknown') or 'Unknown')[:25]
                    cpu_p = proc.get('cpu_percent', 0) or 0
                    mem_p = proc.get('memory_percent', 0) or 0
                    print(Fore.CYAN + "│ " + Fore.WHITE + f"{pid:<8} {name:<25} {cpu_p:>7.1f}% {mem_p:>7.1f}%")
                
                print()
                
                # Alerts
                if alerts:
                    print(Fore.RED + Style.BRIGHT + "⚠️  ALERTS: " + ", ".join(alerts))
                    print()
                
                # Log system usage
                self.log_usage(cpu, mem.percent, disk.percent, alerts)
                
                # Footer
                print(Fore.CYAN + "=" * 70)
                print(Fore.YELLOW + f"Last Update: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Press Ctrl+C to exit")
                
                time.sleep(REFRESH_INTERVAL)
                
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"{Fore.RED}Error in monitoring loop: {e}")
                time.sleep(REFRESH_INTERVAL)
    
    def stop(self):
        """Gracefully stop monitoring"""
        self.running = False
        print(f"\n{Fore.RED}Monitoring stopped by user.")
        print(f"{Fore.GREEN}Logs saved to: {LOG_FILE}")
        print(f"{Fore.YELLOW}Exiting...")

def signal_handler(sig, frame):
    """Handle SIGINT (Ctrl+C) gracefully"""
    if 'monitor' in globals():
        monitor.stop()
    sys.exit(0)

if __name__ == "__main__":
    # Register signal handler for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    
    print(f"{Fore.GREEN}Starting Linux System Resource Monitor...")
    print(f"{Fore.CYAN}Refresh interval: {REFRESH_INTERVAL} seconds")
    print(f"{Fore.CYAN}Logs directory: {LOG_DIR}\n")
    
    monitor = ResourceMonitor()
    
    try:
        monitor.display_monitor()
    except KeyboardInterrupt:
        monitor.stop()
    except Exception as e:
        print(f"{Fore.RED}Fatal error: {e}")

        sys.exit(1)
