import time
from smbus2 import SMBus

class LCDDisplay:
    def __init__(self, i2c_addr=0x27, bus_number=1):
        self.i2c_addr = i2c_addr
        self.bus = SMBus(bus_number)
        
        self.LCD_CHR = 1
        self.LCD_CMD = 0
        self.LCD_LINE_1 = 0x80
        self.LCD_LINE_2 = 0xC0
        self.LCD_BACKLIGHT = 0x08
        self.ENABLE = 0b00000100
        
        self.init()
        print("[LCD] Pantalla inicializada")
    
    def toggle(self, bits):
        time.sleep(0.0005)
        self.bus.write_byte(self.i2c_addr, bits | self.ENABLE)
        time.sleep(0.0005)
        self.bus.write_byte(self.i2c_addr, bits & ~self.ENABLE)
        time.sleep(0.0005)
    
    def byte(self, bits, mode):
        high = mode | (bits & 0xF0) | self.LCD_BACKLIGHT
        low = mode | ((bits << 4) & 0xF0) | self.LCD_BACKLIGHT
        
        self.bus.write_byte(self.i2c_addr, high)
        self.toggle(high)
        
        self.bus.write_byte(self.i2c_addr, low)
        self.toggle(low)
    
    def init(self):
        self.byte(0x33, self.LCD_CMD)
        self.byte(0x32, self.LCD_CMD)
        self.byte(0x06, self.LCD_CMD)
        self.byte(0x0C, self.LCD_CMD)
        self.byte(0x28, self.LCD_CMD)
        self.byte(0x01, self.LCD_CMD)
        time.sleep(0.005)
    
    def write(self, text, line):
        """
        Escribe texto en la pantalla LCD
        line: 1 para primera línea, 2 para segunda línea
        """
        line_addr = self.LCD_LINE_1 if line == 1 else self.LCD_LINE_2
        self.byte(line_addr, self.LCD_CMD)
        
        # Ajustar texto a 16 caracteres
        text = text.ljust(16)[:16]
        
        for char in text:
            self.byte(ord(char), self.LCD_CHR)
    
    def clear(self):
        self.byte(0x01, self.LCD_CMD)
        time.sleep(0.002)
    
    def display_temp_humidity(self, temp, hum):
        """Muestra temperatura y humedad en línea 1"""
        if temp is not None and hum is not None:
            self.write(f"T:{temp}C H:{hum}%", 1)
    
    def display_door_status(self, status):
        """Muestra estado de puerta en línea 2"""
        if status == "OPEN":
            self.write("PUERTA ABIERTA", 2)
        else:
            self.write("PUERTA CERRADA", 2)
    
    def display_alert(self, alert_type):
        """Muestra alertas en pantalla"""
        if alert_type == "temperature":
            self.write("ALERTA:", 1)
            self.write("TEMP CRITICA", 2)
        elif alert_type == "humidity":
            self.write("ALERTA:", 1)
            self.write("HUMEDAD ALTA", 2)
        elif alert_type == "intrusion":
            self.write("ALERTA:", 1)
            self.write("INTRUSION", 2)
    
    def display_maintenance(self):
        """Muestra modo mantenimiento"""
        self.write("MODO MANT. ON", 2)
    
    def display_personnel_detected(self):
        """Muestra detección de personal técnico"""
        self.write("PERSONAL TEC.", 1)
    
    def cleanup(self):
        self.clear()
        self.bus.close()
        print("[LCD] Pantalla cerrada")