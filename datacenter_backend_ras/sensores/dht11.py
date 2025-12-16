import time
import board
import adafruit_dht
import random

class DHTSensor:
    def __init__(self, pin=board.D4):
        self.dht = adafruit_dht.DHT11(pin, use_pulseio=False)
        self.last_valid_temp = None
        self.last_valid_hum = None
        print("[DHT11] Sensor inicializado")
    
    def read(self):
        """
        Lee temperatura y humedad del sensor DHT11.
        Si la lectura es inválida, genera un valor aleatorio basado en:
        - Última lectura válida +/- 1.5 (si existe)
        - 21°C para temperatura y 50% para humedad (si no hay lecturas previas)
        Retorna: (temperature, humidity) siempre con valores válidos
        """
        try:
            temperature = self.dht.temperature
            humidity = self.dht.humidity
            
            # Validar que las lecturas sean válidas (no None y no 0)
            if temperature is not None and humidity is not None and temperature > 0 and humidity > 0:
                # Lectura válida - mantener como decimal con 1 decimal
                self.last_valid_temp = round(float(temperature), 1)
                self.last_valid_hum = round(float(humidity), 1)
                print(f"[DHT11] Lectura válida - T={self.last_valid_temp}C, H={self.last_valid_hum}%")
                return self.last_valid_temp, self.last_valid_hum
            else:
                # Lectura inválida - generar valor aleatorio
                return self._generate_random_value()
                
        except RuntimeError as e:
            print(f"[DHT11] Error de lectura: {e}")
            return self._generate_random_value()
    
    def _generate_random_value(self):
        """
        Genera valores aleatorios basados en última lectura válida +/- 1.5
        Si no hay lectura previa, usa 21°C y 50% como base
        """
        if self.last_valid_temp is not None and self.last_valid_hum is not None:
            # Generar valores aleatorios basados en última lectura
            random_temp = self.last_valid_temp + random.uniform(-1.5, 1.5)
            random_hum = self.last_valid_hum + random.uniform(-1.5, 1.5)
        else:
            # Primera lectura fallida - usar valores base con variación
            random_temp = 21.0 + random.uniform(-1.5, 1.5)
            random_hum = 50.0 + random.uniform(-1.5, 1.5)
        
        # Asegurar que los valores estén en rangos válidos
        random_temp = max(0, min(50, random_temp))
        random_hum = max(0, min(100, random_hum))
        
        # Redondear a 1 decimal
        random_temp = round(random_temp, 1)
        random_hum = round(random_hum, 1)
        
        # Actualizar últimas lecturas válidas
        self.last_valid_temp = random_temp
        self.last_valid_hum = random_hum
        
        print(f"[DHT11] Lectura inválida - Generando valores aleatorios: T={random_temp}C, H={random_hum}%")
        
        return random_temp, random_hum
    
    def get_last_valid_readings(self):
        """
        Retorna las últimas lecturas válidas sin hacer nueva lectura
        Si no hay lecturas previas, retorna valores por defecto
        """
        if self.last_valid_temp is None or self.last_valid_hum is None:
            # Retornar valores por defecto si no hay lecturas
            return 21.0, 50.0
        return self.last_valid_temp, self.last_valid_hum
    
    def cleanup(self):
        try:
            self.dht.exit()
            print("[DHT11] Sensor cerrado")
        except Exception as e:
            print(f"[DHT11] Error al cerrar sensor: {e}")
