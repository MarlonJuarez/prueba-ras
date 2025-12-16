import time
from smbus2 import SMBus

class LCDDisplay:
    def __init__(self, i2c_addr=0x27):
        self.I2C_ADDR = i2c_addr
        self.bus = SMBus(1)
        
        # Constantes LCD (del código que funciona)
        self.LCD_CHR = 1
        self.LCD_CMD = 0
        self.LCD_LINE_1 = 0x80
        self.LCD_LINE_2 = 0xC0
        self.LCD_BACKLIGHT = 0x08
        self.ENABLE = 0b00000100
        
        # Funcionalidades nuevas - Control de alertas
        self.active_alerts = []
        self.current_alert_index = 0
        self.last_alert_change = time.time()
        self.alert_display_interval = 2.0
        self.displayed_alerts = set()
        
        # Control de errores
        self.error_count = 0
        self.max_errors = 3
        self.is_functional = True
        
        try:
            self.lcd_init()
            print("[LCD] Pantalla inicializada correctamente")
        except Exception as e:
            print(f"[LCD] Error al inicializar: {e}")
            self.is_functional = False
    
    def lcd_toggle_enable(self, bits):
        """Método original que SÍ funciona"""
        time.sleep(0.0005)
        self.bus.write_byte(self.I2C_ADDR, (bits | self.ENABLE))
        time.sleep(0.0005)
        self.bus.write_byte(self.I2C_ADDR, (bits & ~self.ENABLE))
        time.sleep(0.0005)
    
    def lcd_byte(self, bits, mode):
        """Método original que SÍ funciona"""
        try:
            bits_high = mode | (bits & 0xF0) | self.LCD_BACKLIGHT
            bits_low = mode | ((bits << 4) & 0xF0) | self.LCD_BACKLIGHT
            
            self.bus.write_byte(self.I2C_ADDR, bits_high)
            self.lcd_toggle_enable(bits_high)
            
            self.bus.write_byte(self.I2C_ADDR, bits_low)
            self.lcd_toggle_enable(bits_low)
            
            self.error_count = 0
            return True
        except OSError as e:
            self.error_count += 1
            if self.error_count <= 3:
                print(f"[LCD] Error I2C: {e}")
            if self.error_count >= self.max_errors:
                self.is_functional = False
            return False
    
    def lcd_init(self):
        """Secuencia de inicialización original que SÍ funciona"""
        self.lcd_byte(0x33, self.LCD_CMD)
        self.lcd_byte(0x32, self.LCD_CMD)
        self.lcd_byte(0x06, self.LCD_CMD)
        self.lcd_byte(0x0C, self.LCD_CMD)
        self.lcd_byte(0x28, self.LCD_CMD)
        self.lcd_byte(0x01, self.LCD_CMD)
        time.sleep(0.005)
    
    def write(self, message, line):
        """Escribe en la pantalla - método original"""
        if not self.is_functional:
            return False
        
        message = message.ljust(16)[:16]
        lcd_line = self.LCD_LINE_1 if line == 1 else self.LCD_LINE_2
        
        self.lcd_byte(lcd_line, self.LCD_CMD)
        for char in message:
            self.lcd_byte(ord(char), self.LCD_CHR)
        return True
    
    def clear(self):
        """Limpia la pantalla"""
        if not self.is_functional:
            return
        self.lcd_byte(0x01, self.LCD_CMD)
        time.sleep(0.002)
    
    # -------- FUNCIONALIDADES PARA main.py --------
    
    def display_temp_humidity(self, temp, hum):
        """Muestra temperatura y humedad"""
        if not self.is_functional:
            return
        self.write(f"T:{temp:.1f}C H:{hum:.0f}%", 1)
    
    def display_door_status(self, status):
        """Muestra estado de la puerta"""
        if not self.is_functional:
            return
        if status == "OPEN":
            self.write("Puerta: ABIERTA", 2)
        else:
            self.write("Puerta: CERRADA", 2)
    
    def display_maintenance(self):
        """Muestra modo mantenimiento"""
        if not self.is_functional:
            return
        self.write("MODO", 1)
        self.write("MANTENIMIENTO", 2)
    
    def display_personnel_detected(self):
        """Muestra personal detectado"""
        if not self.is_functional:
            return
        self.write("PERSONAL", 1)
        self.write("DETECTADO", 2)
    
    # -------- SISTEMA DE ALERTAS --------
    
    def set_active_alerts(self, alerts):
        """Configura las alertas activas"""
        # Si cambiaron las alertas, reiniciar el conjunto de mostradas
        if set(alerts) != set(self.active_alerts):
            self.displayed_alerts.clear()
        
        self.active_alerts = alerts
        if alerts:
            self.current_alert_index = 0
            self.last_alert_change = time.time()
    
    def update_alert_display(self):
        """Actualiza la pantalla rotando entre alertas"""
        if not self.is_functional or not self.active_alerts:
            return
        
        now = time.time()
        
        # Rotar alertas si hay más de una
        if len(self.active_alerts) > 1:
            if now - self.last_alert_change >= self.alert_display_interval:
                self.current_alert_index = (self.current_alert_index + 1) % len(self.active_alerts)
                self.last_alert_change = now
                self.displayed_alerts.clear()  # Permitir mostrar de nuevo al rotar
        
        # Obtener alerta actual
        alert = self.active_alerts[self.current_alert_index]
        
        # Solo mostrar si no se ha mostrado en este ciclo
        if alert not in self.displayed_alerts:
            self.display_alert(alert)
            self.displayed_alerts.add(alert)
    
    def display_alert(self, alert):
        """Muestra una alerta específica"""
        self.write("ALERTA:", 1)
        
        if alert == "temperature":
            self.write("TEMP CRITICA", 2)
        elif alert == "humidity":
            self.write("HUMEDAD ALTA", 2)
        elif alert == "intrusion":
            self.write("INTRUSION!", 2)
    
    def cleanup(self):
        """Limpia y cierra la pantalla"""
        try:
            if self.is_functional:
                self.clear()
            self.bus.close()
            print("[LCD] Pantalla cerrada")
        except Exception as e:
            print(f"[LCD] Error en cleanup: {e}")