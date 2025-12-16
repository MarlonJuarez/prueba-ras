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
        
        # Variables para manejo de errores
        self.error_count = 0
        self.max_errors = 5
        self.last_successful_write = time.time()
        
        try:
            self.bus = SMBus(bus_number)
            self.init()
            print("[LCD] Pantalla inicializada correctamente")
        except Exception as e:
            print(f"[LCD] Error al inicializar: {e}")
            self.bus = None
    
    def toggle(self, bits):
        """Envía pulso de enable al LCD"""
        if self.bus is None:
            return False
        
        try:
            time.sleep(0.0005)
            self.bus.write_byte(self.i2c_addr, bits | self.ENABLE)
            time.sleep(0.0005)
            self.bus.write_byte(self.i2c_addr, bits & ~self.ENABLE)
            time.sleep(0.0005)
            return True
        except OSError as e:
            self.error_count += 1
            if self.error_count <= 3:
                print(f"[LCD] Error I2C en toggle: {e}")
            return False
    
    def byte(self, bits, mode):
        """Envía un byte al LCD en modo 4 bits"""
        if self.bus is None:
            return False
        
        try:
            # Enviar los 4 bits superiores
            high = mode | (bits & 0xF0) | self.LCD_BACKLIGHT
            self.bus.write_byte(self.i2c_addr, high)
            if not self.toggle(high):
                return False
            
            # Enviar los 4 bits inferiores
            low = mode | ((bits << 4) & 0xF0) | self.LCD_BACKLIGHT
            self.bus.write_byte(self.i2c_addr, low)
            if not self.toggle(low):
                return False
            
            self.error_count = 0
            self.last_successful_write = time.time()
            return True
        except OSError as e:
            self.error_count += 1
            if self.error_count <= 3:
                print(f"[LCD] Error I2C en byte: {e}")
            return False
    
    def init(self):
        """Secuencia de inicialización correcta para LCD 16x2"""
        if self.bus is None:
            return
        
        try:
            # Esperar después de encender
            time.sleep(0.05)
            
            # Inicialización en modo 8 bits (3 veces)
            self.byte(0x33, self.LCD_CMD)
            time.sleep(0.005)
            self.byte(0x32, self.LCD_CMD)
            time.sleep(0.005)
            
            # Configurar modo 4 bits, 2 líneas, fuente 5x8
            self.byte(0x28, self.LCD_CMD)
            time.sleep(0.005)
            
            # Desactivar display
            self.byte(0x08, self.LCD_CMD)
            time.sleep(0.005)
            
            # Limpiar display
            self.byte(0x01, self.LCD_CMD)
            time.sleep(0.005)
            
            # Modo de entrada: incrementar cursor, no desplazar display
            self.byte(0x06, self.LCD_CMD)
            time.sleep(0.005)
            
            # Encender display, cursor apagado, parpadeo apagado
            self.byte(0x0C, self.LCD_CMD)
            time.sleep(0.005)
            
            # Limpiar display nuevamente
            self.byte(0x01, self.LCD_CMD)
            time.sleep(0.005)
        except Exception as e:
            print(f"[LCD] Error en inicialización: {e}")
    
    def write(self, text, line):
        """
        Escribe texto en la pantalla LCD
        line: 1 para primera línea, 2 para segunda línea
        """
        # Si hay demasiados errores, omitir temporalmente
        if self.error_count >= self.max_errors:
            if time.time() - self.last_successful_write > 10:
                # Reintentar después de 10 segundos
                self.error_count = 0
                print("[LCD] Reintentando escritura después de errores...")
            else:
                return False
        
        if self.bus is None:
            return False
        
        try:
            # Dirección de memoria de la línea
            if line == 1:
                line_addr = self.LCD_LINE_1
            else:
                line_addr = self.LCD_LINE_2
            
            # Enviar comando para posicionar cursor
            if not self.byte(line_addr, self.LCD_CMD):
                return False
            
            # Ajustar texto a 16 caracteres
            text = text.ljust(16)[:16]
            
            # Escribir cada carácter
            for char in text:
                if not self.byte(ord(char), self.LCD_CHR):
                    return False
            
            return True
        except OSError as e:
            self.error_count += 1
            if self.error_count <= 3:
                print(f"[LCD] Error escribiendo '{text}': {e}")
            return False
        except Exception as e:
            print(f"[LCD] Error inesperado: {e}")
            return False
    
    def clear(self):
        """Limpiar la pantalla LCD"""
        if self.bus is None:
            return False
        
        try:
            self.byte(0x01, self.LCD_CMD)
            time.sleep(0.002)
            return True
        except Exception as e:
            print(f"[LCD] Error limpiando display: {e}")
            return False
    
    def display_temp_humidity(self, temp, hum):
        """Muestra temperatura y humedad en pantalla completa"""
        try:
            if temp is not None and hum is not None:
                # Formatear con decimales
                self.write(f"T:{temp:.1f}C H:{hum:.1f}%", 1)
        except Exception as e:
            print(f"[LCD] Error mostrando temp/hum: {e}")
    
    def display_door_status(self, status):
        """Muestra estado de puerta en línea 2"""
        try:
            if status == "OPEN":
                self.write("PUERTA ABIERTA", 2)
            else:
                self.write("PUERTA CERRADA", 2)
        except Exception as e:
            print(f"[LCD] Error mostrando estado puerta: {e}")
    
    def display_alert(self, alert_type):
        """Muestra alertas en pantalla completa"""
        try:
            self.clear()
            if alert_type == "temperature":
                self.write("ALERTA:", 1)
                self.write("TEMP CRITICA", 2)
            elif alert_type == "humidity":
                self.write("ALERTA:", 1)
                self.write("HUMEDAD ALTA", 2)
            elif alert_type == "intrusion":
                self.write("ALERTA:", 1)
                self.write("INTRUSION", 2)
            time.sleep(0.002)
        except Exception as e:
            print(f"[LCD] Error mostrando alerta: {e}")
    
    def display_maintenance(self):
        """Muestra modo mantenimiento"""
        try:
            self.write("MODO MANT. ON", 2)
        except Exception as e:
            print(f"[LCD] Error mostrando mantenimiento: {e}")
    
    def display_personnel_detected(self):
        """Muestra detección de personal técnico"""
        try:
            self.write("PERSONAL TEC.", 1)
            self.write("EN AREA", 2)
        except Exception as e:
            print(f"[LCD] Error mostrando personal: {e}")
    
    def cleanup(self):
        """Limpiar recursos"""
        try:
            if self.bus is not None:
                self.clear()
                time.sleep(0.1)
                self.bus.close()
            print("[LCD] Pantalla cerrada")
        except Exception as e:
            print(f"[LCD] Error en cleanup: {e}")
