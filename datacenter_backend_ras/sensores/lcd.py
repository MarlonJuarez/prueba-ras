import time
from smbus2 import SMBus

class LCDDisplay:
    def __init__(self, i2c_addr=0x27, bus_number=1):
        self.i2c_addr = i2c_addr
        self.bus = None
        self.LCD_CHR = 1
        self.LCD_CMD = 0
        self.LCD_LINE_1 = 0x80
        self.LCD_LINE_2 = 0xC0
        self.LCD_BACKLIGHT = 0x08
        self.ENABLE = 0b00000100
        
        self.error_count = 0
        self.max_errors = 3
        self.last_successful_write = time.time()
        self.is_functional = True
        self.errors_printed = False
        
        self.active_alerts = []
        self.current_alert_index = 0
        self.last_alert_change = time.time()
        self.alert_display_interval = 2.0

        # Control de alertas ya mostradas
        self.displayed_alerts = set()
        
        try:
            self.bus = SMBus(bus_number)
            self.init()
            print("[LCD] Pantalla inicializada correctamente")
        except Exception as e:
            print(f"[LCD] Error al inicializar: {e}")
            self.bus = None
            self.is_functional = False
            self.errors_printed = True
    
    def toggle(self, bits):
        if not self.is_functional or self.bus is None:
            return False
        try:
            time.sleep(0.0005)
            self.bus.write_byte(self.i2c_addr, bits | self.ENABLE)
            time.sleep(0.0005)
            self.bus.write_byte(self.i2c_addr, bits & ~self.ENABLE)
            time.sleep(0.0005)
            return True
        except OSError as e:
            self._handle_error(e)
            return False
    
    def byte(self, bits, mode):
        if not self.is_functional or self.bus is None:
            return False
        try:
            high = mode | (bits & 0xF0) | self.LCD_BACKLIGHT
            self.bus.write_byte(self.i2c_addr, high)
            if not self.toggle(high):
                return False
            
            low = mode | ((bits << 4) & 0xF0) | self.LCD_BACKLIGHT
            self.bus.write_byte(self.i2c_addr, low)
            if not self.toggle(low):
                return False
            
            self.error_count = 0
            self.last_successful_write = time.time()
            return True
        except OSError as e:
            self._handle_error(e)
            return False
    
    def _handle_error(self, e):
        self.error_count += 1
        if not self.errors_printed and self.error_count <= 3:
            print(f"[LCD] Error I2C: {e}")
        if self.error_count >= self.max_errors:
            self.is_functional = False
            self.errors_printed = True
    
    def init(self):
        time.sleep(0.05)
        self.byte(0x33, self.LCD_CMD)
        self.byte(0x32, self.LCD_CMD)
        self.byte(0x28, self.LCD_CMD)
        self.byte(0x08, self.LCD_CMD)
        self.byte(0x01, self.LCD_CMD)
        self.byte(0x06, self.LCD_CMD)
        self.byte(0x0C, self.LCD_CMD)
        self.byte(0x01, self.LCD_CMD)
    
    def write(self, text, line):
        if not self.is_functional:
            return False
        line_addr = self.LCD_LINE_1 if line == 1 else self.LCD_LINE_2
        self.byte(line_addr, self.LCD_CMD)
        text = text.ljust(16)[:16]
        for c in text:
            self.byte(ord(c), self.LCD_CHR)
        return True
    
    def clear(self):
        self.byte(0x01, self.LCD_CMD)
        time.sleep(0.002)

    # -------- MÉTODOS QUE TU main.py USA --------

    def display_temp_humidity(self, temp, hum):
        if not self.is_functional:
            return
        self.write(f"T:{temp:.1f}C H:{hum:.1f}%", 1)

    def display_door_status(self, status):
        if not self.is_functional:
            return
        if status == "OPEN":
            self.write("PUERTA ABIERTA", 2)
        else:
            self.write("PUERTA CERRADA", 2)

    def display_maintenance(self):
        if not self.is_functional:
            return
        self.write("MODO MANT. ON", 2)

    def display_personnel_detected(self):
        if not self.is_functional:
            return
        self.write("PERSONAL TEC.", 1)
        self.write("EN AREA", 2)

    # -------- ALERTAS --------

    def set_active_alerts(self, alerts):
        if set(alerts) != set(self.active_alerts):
            self.displayed_alerts.clear()
        self.active_alerts = alerts
        if alerts:
            self.current_alert_index = 0
            self.last_alert_change = time.time()

    def update_alert_display(self):
        if not self.is_functional or not self.active_alerts:
            return
        
        now = time.time()
        if len(self.active_alerts) > 1:
            if now - self.last_alert_change >= self.alert_display_interval:
                self.current_alert_index = (self.current_alert_index + 1) % len(self.active_alerts)
                self.last_alert_change = now
        
        alert = self.active_alerts[self.current_alert_index]
        if alert in self.displayed_alerts:
            return
        
        self.display_alert(alert)
        self.displayed_alerts.add(alert)

    def display_alert(self, alert):
        self.write("ALERTA:", 1)
        if alert == "temperature":
            self.write("TEMP CRITICA", 2)
        elif alert == "humidity":
            self.write("HUMEDAD ALTA", 2)
        elif alert == "intrusion":
            self.write("INTRUSION", 2)

    def cleanup(self):
        try:
            if self.bus:
                self.clear()
                self.bus.close()
            print("[LCD] Pantalla cerrada")
        except Exception as e:
            print(f"[LCD] Error en cleanup: {e}")
